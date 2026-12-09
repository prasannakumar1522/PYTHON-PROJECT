import json
import re
from datetime import date
from pathlib import Path

from customer import Customer
from invoice import Invoice
from service_job import ServiceJob
from spare_part import SparePart
from vehicle import Vehicle


class ServiceCenter:
    FILES = {
        "customers": "customers.json",
        "vehicles": "vehicles.json",
        "jobs": "jobs.json",
        "spare_parts": "spare_parts.json",
        "invoices": "invoices.json",
        "mechanics": "mechanics.json",
    }
    MODELS = {
        "customers": Customer,
        "vehicles": Vehicle,
        "jobs": ServiceJob,
        "spare_parts": SparePart,
        "invoices": Invoice,
    }

    def __init__(self, data_dir="data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.customers = {}
        self.vehicles = {}
        self.jobs = {}
        self.spare_parts = {}
        self.invoices = {}
        self.mechanics = set()
        self._load()

    def _load(self):
        for name, filename in self.FILES.items():
            path = self.data_dir / filename
            if not path.exists():
                path.write_text("[]", encoding="utf-8")
            try:
                records = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(records, list):
                    raise ValueError(f"{filename} must contain a JSON list")
            except (json.JSONDecodeError, OSError) as error:
                raise ValueError(f"Cannot load {filename}: {error}") from error
            if name == "mechanics":
                self.mechanics = set(str(item) for item in records)
            else:
                model = self.MODELS[name]
                setattr(self, name, {str(item["id"] if "id" in item else
                                          item[next(key for key in item if key.endswith("_id"))]): model.from_dict(item)
                                     for item in records})

    def _save(self, name):
        if name == "mechanics":
            records = sorted(self.mechanics)
        else:
            records = [item.to_dict() for item in getattr(self, name).values()]
        path = self.data_dir / self.FILES[name]
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(records, indent=2), encoding="utf-8")
        temporary.replace(path)

    @staticmethod
    def _next_id(records, prefix):
        numbers = [int(key[len(prefix):]) for key in records
                   if key.startswith(prefix) and key[len(prefix):].isdigit()]
        return f"{prefix}{max(numbers, default=0) + 1:03d}"

    @staticmethod
    def _require_text(value, label):
        if not str(value).strip():
            raise ValueError(f"{label} is required")
        return str(value).strip()

    @staticmethod
    def _require_nonnegative(value, label):
        try:
            number = float(value)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{label} must be a number") from error
        if number < 0:
            raise ValueError(f"{label} cannot be negative")
        return number

    def add_customer(self, name, phone):
        name = self._require_text(name, "Name")
        phone = str(phone).strip()
        if not re.fullmatch(r"\+?[0-9][0-9 -]{6,14}", phone):
            raise ValueError("Phone must contain 7 to 15 digits, with optional +, spaces or hyphens")
        if any(customer.phone == phone for customer in self.customers.values()):
            raise ValueError("That phone number is already registered")
        customer_id = self._next_id(self.customers, "C")
        customer = Customer(customer_id, name, phone)
        self.customers[customer_id] = customer
        self._save("customers")
        return customer

    def add_vehicle(self, customer_id, registration_number, model, kilometres):
        customer_id = str(customer_id).strip()
        if customer_id not in self.customers:
            raise ValueError("Customer not found")
        registration_number = self._require_text(registration_number, "Registration number").upper()
        if any(vehicle.registration_number == registration_number for vehicle in self.vehicles.values()):
            raise ValueError("Registration number must be unique")
        model = self._require_text(model, "Model")
        try:
            kilometres = int(kilometres)
        except (TypeError, ValueError) as error:
            raise ValueError("Kilometres must be a whole number") from error
        if kilometres < 0:
            raise ValueError("Kilometres cannot be negative")
        vehicle_id = self._next_id(self.vehicles, "V")
        vehicle = Vehicle(vehicle_id, customer_id, registration_number, model, kilometres)
        self.vehicles[vehicle_id] = vehicle
        self._save("vehicles")
        return vehicle

    def book_job(self, vehicle_id, complaint, service_date=None):
        vehicle_id = str(vehicle_id).strip()
        if vehicle_id not in self.vehicles:
            raise ValueError("Vehicle not found")
        complaint = self._require_text(complaint, "Complaint")
        service_date = service_date or date.today().isoformat()
        try:
            date.fromisoformat(service_date)
        except ValueError as error:
            raise ValueError("Service date must use YYYY-MM-DD") from error
        job_id = self._next_id(self.jobs, "J")
        job = ServiceJob(job_id, vehicle_id, service_date, complaint)
        self.jobs[job_id] = job
        self._save("jobs")
        return job

    def add_mechanic(self, name):
        name = self._require_text(name, "Mechanic name")
        if name.casefold() in {item.casefold() for item in self.mechanics}:
            raise ValueError("Mechanic already exists")
        self.mechanics.add(name)
        self._save("mechanics")
        return name

    def assign_mechanic(self, job_id, mechanic_name, labour_charge):
        job = self._get(self.jobs, job_id, "Job")
        if job.status == "Completed":
            raise ValueError("Completed jobs cannot be changed")
        mechanic_name = self._require_text(mechanic_name, "Mechanic name")
        if self.mechanics and mechanic_name.casefold() not in {item.casefold() for item in self.mechanics}:
            raise ValueError("Mechanic is not registered")
        labour_charge = self._require_nonnegative(labour_charge, "Labour charge")
        job.assigned_mechanic = mechanic_name
        job.labour_charge = labour_charge
        job.status = "In Progress"
        self._save("jobs")
        return job

    def add_spare_part(self, name, price, quantity):
        name = self._require_text(name, "Part name")
        price = self._require_nonnegative(price, "Price")
        try:
            quantity = int(quantity)
        except (TypeError, ValueError) as error:
            raise ValueError("Quantity must be a whole number") from error
        if quantity < 0:
            raise ValueError("Quantity cannot be negative")
        part_id = self._next_id(self.spare_parts, "P")
        part = SparePart(part_id, name, price, quantity)
        self.spare_parts[part_id] = part
        self._save("spare_parts")
        return part

    def restock_part(self, part_id, quantity):
        part = self._get(self.spare_parts, part_id, "Part")
        try:
            quantity = int(quantity)
        except (TypeError, ValueError) as error:
            raise ValueError("Quantity must be a whole number") from error
        if quantity <= 0:
            raise ValueError("Restock quantity must be greater than zero")
        part.quantity += quantity
        self._save("spare_parts")
        return part

    def use_part(self, job_id, part_id, quantity):
        job = self._get(self.jobs, job_id, "Job")
        part = self._get(self.spare_parts, part_id, "Part")
        if job.status == "Completed":
            raise ValueError("Parts cannot be added to a completed job")
        try:
            quantity = int(quantity)
        except (TypeError, ValueError) as error:
            raise ValueError("Quantity must be a whole number") from error
        if quantity <= 0:
            raise ValueError("Quantity must be greater than zero")
        if quantity > part.quantity:
            raise ValueError("Not enough stock available")
        part.quantity -= quantity
        job.parts_used.append({"part_id": part.part_id, "name": part.name,
                               "unit_price": part.price, "quantity": quantity})
        self._save("spare_parts")
        self._save("jobs")
        return part

    def update_job_status(self, job_id, status):
        job = self._get(self.jobs, job_id, "Job")
        status = self._require_text(status, "Status").title()
        if status not in ServiceJob.STATUSES:
            raise ValueError("Status must be Pending, In Progress or Completed")
        if status == "Completed" and (not job.complaint or not job.assigned_mechanic):
            raise ValueError("A complaint and assigned mechanic are required before completion")
        job.status = status
        self._save("jobs")
        return job

    def cancel_job(self, job_id):
        job = self._get(self.jobs, job_id, "Job")
        if job.status != "Pending":
            raise ValueError("Only pending appointments can be cancelled")
        del self.jobs[job.job_id]
        self._save("jobs")

    def generate_invoice(self, job_id):
        job = self._get(self.jobs, job_id, "Job")
        if job.status != "Completed":
            raise ValueError("Only completed jobs can be invoiced")
        if any(invoice.job_id == job.job_id for invoice in self.invoices.values()):
            raise ValueError("This job already has an invoice")
        vehicle = self.vehicles[job.vehicle_id]
        customer = self.customers[vehicle.customer_id]
        parts_total = sum(item["unit_price"] * item["quantity"] for item in job.parts_used)
        invoice_id = self._next_id(self.invoices, "I")
        invoice = Invoice(invoice_id, job.job_id, customer.name, vehicle.registration_number,
                          job.service_date, job.labour_charge, job.parts_used,
                          parts_total, job.labour_charge + parts_total)
        self.invoices[invoice_id] = invoice
        self._save("invoices")
        return invoice

    def search_customer(self, query):
        query = str(query).strip().casefold()
        return [customer for customer in self.customers.values()
                if customer.customer_id.casefold() == query or customer.phone.casefold() == query]

    def search_vehicle(self, registration_number):
        query = str(registration_number).strip().upper()
        return [vehicle for vehicle in self.vehicles.values()
                if vehicle.registration_number == query]

    @staticmethod
    def _get(records, record_id, label):
        record = records.get(str(record_id).strip())
        if record is None:
            raise ValueError(f"{label} not found")
        return record
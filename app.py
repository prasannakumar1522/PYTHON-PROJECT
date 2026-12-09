from datetime import date
import json
import re
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from reports import Reports
from service_center import ServiceCenter


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
APPOINTMENTS_FILE = DATA_DIR / "appointments.json"
center = ServiceCenter(DATA_DIR)
app = Flask(__name__)


def _read_appointments():
    try:
        records = json.loads(APPOINTMENTS_FILE.read_text(encoding="utf-8"))
        return {str(item["appointment_id"]): item for item in records}
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        return {}


appointments = _read_appointments()


def _save_appointments():
    APPOINTMENTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = APPOINTMENTS_FILE.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(list(appointments.values()), indent=2), encoding="utf-8")
    temporary.replace(APPOINTMENTS_FILE)


def _sync_appointment(job):
    vehicle = center.vehicles[job.vehicle_id]
    customer = center.customers[vehicle.customer_id]
    appointments[job.job_id] = {
        "appointment_id": job.job_id,
        "job_id": job.job_id,
        "customer_id": customer.customer_id,
        "customer_name": customer.name,
        "vehicle_id": vehicle.vehicle_id,
        "vehicle_registration": vehicle.registration_number,
        "service_date": job.service_date,
        "complaint": job.complaint,
        "status": job.status,
    }
    _save_appointments()


for _job in center.jobs.values():
    if _job.job_id not in appointments:
        _sync_appointment(_job)


def _record(record):
    return record.to_dict()


def _error(message, status=400):
    return jsonify({"error": str(message)}), status


@app.errorhandler(ValueError)
def handle_value_error(error):
    return _error(error)


@app.errorhandler(404)
def handle_not_found(error):
    return _error(error.description or "The requested record was not found", 404)


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/dashboard")
def dashboard_data():
    current_month = date.today().strftime("%Y-%m")
    reports = Reports(center)
    status_counts = {status: sum(job.status == status for job in center.jobs.values())
                     for status in ("Pending", "In Progress", "Completed")}
    monthly_revenue = {}
    for invoice in center.invoices.values():
        month = invoice.service_date[:7]
        monthly_revenue[month] = round(monthly_revenue.get(month, 0) + invoice.grand_total, 2)
    months = sorted(monthly_revenue)[-6:]
    return jsonify({
        "totals": {
            "customers": len(center.customers),
            "vehicles": len(center.vehicles),
            "jobs": len(center.jobs),
            "pending": status_counts["Pending"],
            "completed": status_counts["Completed"],
            "revenue": round(sum(item.grand_total for item in center.invoices.values()), 2),
            "parts": sum(part.quantity for part in center.spare_parts.values()),
        },
        "status": status_counts,
        "revenue": {"labels": months or [current_month],
                    "values": [monthly_revenue.get(month, 0) for month in months]},
        "recent_jobs": [_sync_view(job) for job in sorted(
            center.jobs.values(), key=lambda item: (item.service_date, item.job_id), reverse=True
        )[:6]],
        "recent_invoices": [_record(invoice) for invoice in sorted(
            center.invoices.values(), key=lambda item: item.service_date, reverse=True
        )[:5]],
        "popular_parts": reports.parts_usage()[:5],
    })


def _sync_view(job):
    vehicle = center.vehicles[job.vehicle_id]
    customer = center.customers[vehicle.customer_id]
    result = job.to_dict()
    result.update({"customer_name": customer.name,
                   "customer_id": customer.customer_id,
                   "vehicle_registration": vehicle.registration_number})
    return result


@app.route("/api/customers", methods=["GET", "POST"])
def customers_api():
    if request.method == "GET":
        query = request.args.get("q", "").casefold()
        items = [_record(item) for item in center.customers.values()]
        return jsonify([item for item in items if query in " ".join(item.values()).casefold()])
    data = request.get_json(force=True)
    item = center.add_customer(data.get("name", ""), data.get("phone", ""))
    return jsonify(_record(item)), 201


@app.route("/api/customers/<customer_id>", methods=["PUT", "DELETE"])
def customer_api(customer_id):
    customer = center._get(center.customers, customer_id, "Customer")
    if request.method == "DELETE":
        if any(vehicle.customer_id == customer_id for vehicle in center.vehicles.values()):
            return _error("Delete this customer's vehicles before deleting the customer")
        del center.customers[customer_id]
        center._save("customers")
        return jsonify({"ok": True})
    data = request.get_json(force=True)
    name = center._require_text(data.get("name", ""), "Name")
    phone = str(data.get("phone", "")).strip()
    if not re.fullmatch(r"\+?[0-9][0-9 -]{6,14}", phone):
        return _error("Phone must contain 7 to 15 digits, with optional +, spaces or hyphens")
    if any(item.customer_id != customer_id and item.phone == phone
           for item in center.customers.values()):
        return _error("That phone number is already registered")
    customer.name, customer.phone = name, phone
    center._save("customers")
    return jsonify(_record(customer))


@app.route("/api/vehicles", methods=["GET", "POST"])
def vehicles_api():
    if request.method == "GET":
        query = request.args.get("q", "").casefold()
        items = []
        for vehicle in center.vehicles.values():
            item = _record(vehicle)
            item["customer_name"] = center.customers[vehicle.customer_id].name
            if query in " ".join(str(value) for value in item.values()).casefold():
                items.append(item)
        return jsonify(items)
    data = request.get_json(force=True)
    item = center.add_vehicle(data.get("customer_id", ""), data.get("registration_number", ""),
                              data.get("model", ""), data.get("kilometres", 0))
    return jsonify(_record(item)), 201


@app.route("/api/vehicles/<vehicle_id>", methods=["PUT", "DELETE"])
def vehicle_api(vehicle_id):
    vehicle = center._get(center.vehicles, vehicle_id, "Vehicle")
    if request.method == "DELETE":
        if any(job.vehicle_id == vehicle_id for job in center.jobs.values()):
            return _error("Vehicles with service history cannot be deleted")
        del center.vehicles[vehicle_id]
        center._save("vehicles")
        return jsonify({"ok": True})
    data = request.get_json(force=True)
    customer_id = str(data.get("customer_id", vehicle.customer_id)).strip()
    if customer_id not in center.customers:
        return _error("Customer not found")
    registration = center._require_text(data.get("registration_number", ""), "Registration number").upper()
    if any(item.vehicle_id != vehicle_id and item.registration_number == registration
           for item in center.vehicles.values()):
        return _error("Registration number must be unique")
    model = center._require_text(data.get("model", ""), "Model")
    try:
        kilometres = int(data.get("kilometres", 0))
    except (TypeError, ValueError):
        return _error("Kilometres must be a whole number")
    if kilometres < 0:
        return _error("Kilometres cannot be negative")
    vehicle.customer_id, vehicle.registration_number = customer_id, registration
    vehicle.model, vehicle.kilometres = model, kilometres
    center._save("vehicles")
    return jsonify(_record(vehicle))


@app.route("/api/appointments", methods=["GET", "POST"])
def appointments_api():
    if request.method == "GET":
        query = request.args.get("q", "").casefold()
        items = list(appointments.values())
        return jsonify([item for item in items if query in " ".join(
            str(value) for value in item.values()).casefold()])
    data = request.get_json(force=True)
    job = center.book_job(data.get("vehicle_id", ""), data.get("complaint", ""),
                          data.get("service_date") or date.today().isoformat())
    _sync_appointment(job)
    return jsonify(appointments[job.job_id]), 201


@app.route("/api/appointments/<appointment_id>", methods=["PUT", "DELETE"])
def appointment_api(appointment_id):
    job = center._get(center.jobs, appointment_id, "Appointment")
    if request.method == "DELETE":
        center.cancel_job(appointment_id)
        appointments.pop(appointment_id, None)
        _save_appointments()
        return jsonify({"ok": True})
    if job.status != "Pending":
        return _error("Only pending appointments can be edited")
    data = request.get_json(force=True)
    vehicle_id = str(data.get("vehicle_id", job.vehicle_id)).strip()
    if vehicle_id not in center.vehicles:
        return _error("Vehicle not found")
    service_date = data.get("service_date", job.service_date)
    try:
        date.fromisoformat(service_date)
    except (TypeError, ValueError):
        return _error("Service date must use YYYY-MM-DD")
    job.vehicle_id = vehicle_id
    job.service_date = service_date
    job.complaint = center._require_text(data.get("complaint", ""), "Complaint")
    center._save("jobs")
    _sync_appointment(job)
    return jsonify(appointments[job.job_id])


@app.route("/api/jobs", methods=["GET", "POST"])
def jobs_api():
    if request.method == "GET":
        query = request.args.get("q", "").casefold()
        items = [_sync_view(job) for job in center.jobs.values()]
        return jsonify([item for item in items if query in " ".join(
            str(value) for value in item.values()).casefold()])
    data = request.get_json(force=True)
    job = center.book_job(data.get("vehicle_id", ""), data.get("complaint", ""),
                          data.get("service_date") or date.today().isoformat())
    _sync_appointment(job)
    return jsonify(_sync_view(job)), 201


@app.put("/api/jobs/<job_id>")
def update_job_api(job_id):
    data = request.get_json(force=True)
    job = center._get(center.jobs, job_id, "Job")
    if data.get("mechanic") is not None or data.get("labour_charge") is not None:
        job = center.assign_mechanic(job_id, data.get("mechanic", job.assigned_mechanic),
                                     data.get("labour_charge", job.labour_charge))
    if data.get("status"):
        job = center.update_job_status(job_id, data["status"])
    _sync_appointment(job)
    return jsonify(_sync_view(job))


@app.post("/api/jobs/<job_id>/parts")
def use_part_api(job_id):
    data = request.get_json(force=True)
    part = center.use_part(job_id, data.get("part_id", ""), data.get("quantity", 0))
    return jsonify({"part": _record(part), "job": _sync_view(center.jobs[job_id])})


@app.route("/api/mechanics", methods=["GET", "POST"])
def mechanics_api():
    if request.method == "GET":
        return jsonify([{"name": name, "assigned_jobs": sum(
            job.assigned_mechanic == name for job in center.jobs.values())}
            for name in sorted(center.mechanics)])
    data = request.get_json(force=True)
    return jsonify({"name": center.add_mechanic(data.get("name", "")), "assigned_jobs": 0}), 201


@app.route("/api/mechanics/<path:name>", methods=["PUT", "DELETE"])
def mechanic_api(name):
    if name not in center.mechanics:
        return _error("Mechanic not found", 404)
    if request.method == "DELETE":
        if any(job.assigned_mechanic == name for job in center.jobs.values()):
            return _error("Mechanics with assigned job history cannot be deleted")
        center.mechanics.remove(name)
        center._save("mechanics")
        return jsonify({"ok": True})
    data = request.get_json(force=True)
    new_name = center._require_text(data.get("name", ""), "Mechanic name")
    if new_name.casefold() != name.casefold() and new_name.casefold() in {
        item.casefold() for item in center.mechanics
    }:
        return _error("Mechanic already exists")
    center.mechanics.remove(name)
    center.mechanics.add(new_name)
    for job in center.jobs.values():
        if job.assigned_mechanic == name:
            job.assigned_mechanic = new_name
    center._save("mechanics")
    center._save("jobs")
    return jsonify({"name": new_name})


@app.route("/api/parts", methods=["GET", "POST"])
def parts_api():
    if request.method == "GET":
        query = request.args.get("q", "").casefold()
        items = [_record(part) for part in center.spare_parts.values()]
        return jsonify([item for item in items if query in " ".join(
            str(value) for value in item.values()).casefold()])
    data = request.get_json(force=True)
    item = center.add_spare_part(data.get("name", ""), data.get("price", 0),
                                 data.get("quantity", 0))
    return jsonify(_record(item)), 201


@app.route("/api/parts/<part_id>", methods=["PUT", "DELETE"])
def part_api(part_id):
    part = center._get(center.spare_parts, part_id, "Part")
    if request.method == "DELETE":
        if any(any(used["part_id"] == part_id for used in job.parts_used)
               for job in center.jobs.values()):
            return _error("Parts in service history cannot be deleted")
        del center.spare_parts[part_id]
        center._save("spare_parts")
        return jsonify({"ok": True})
    data = request.get_json(force=True)
    part.name = center._require_text(data.get("name", ""), "Part name")
    part.price = center._require_nonnegative(data.get("price", part.price), "Price")
    try:
        quantity = int(data.get("quantity", part.quantity))
    except (TypeError, ValueError):
        return _error("Quantity must be a whole number")
    if quantity < 0:
        return _error("Quantity cannot be negative")
    part.quantity = quantity
    center._save("spare_parts")
    return jsonify(_record(part))


@app.post("/api/parts/<part_id>/restock")
def restock_part_api(part_id):
    data = request.get_json(force=True)
    return jsonify(_record(center.restock_part(part_id, data.get("quantity", 0))))


@app.route("/api/invoices", methods=["GET", "POST"])
def invoices_api():
    if request.method == "GET":
        query = request.args.get("q", "").casefold()
        items = [_record(item) for item in center.invoices.values()]
        return jsonify([item for item in items if query in " ".join(
            str(value) for value in item.values()).casefold()])
    data = request.get_json(force=True)
    return jsonify(_record(center.generate_invoice(data.get("job_id", "")))), 201


@app.get("/api/reports")
def reports_api():
    reports = Reports(center)
    months = sorted({invoice.service_date[:7] for invoice in center.invoices.values()})
    revenue = {month: reports.monthly_revenue(month) for month in months}
    customer_history = []
    for customer in center.customers.values():
        customer_jobs = []
        for job in center.jobs.values():
            vehicle = center.vehicles[job.vehicle_id]
            if vehicle.customer_id == customer.customer_id:
                customer_jobs.append(_sync_view(job))
        if customer_jobs:
            customer_history.append({"customer": customer.name, "customer_id": customer.customer_id,
                                     "jobs": len(customer_jobs), "history": customer_jobs})
    return jsonify({
        "monthly_revenue": revenue,
        "completed_jobs": sum(job.status == "Completed" for job in center.jobs.values()),
        "pending_jobs": sum(job.status == "Pending" for job in center.jobs.values()),
        "parts_usage": [{"name": name, "quantity": quantity}
                        for name, quantity in reports.parts_usage()],
        "stock": [_record(part) for part in center.spare_parts.values()],
        "customer_history": customer_history,
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
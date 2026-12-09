import tempfile
import unittest
from pathlib import Path

import app as web
from service_center import ServiceCenter


class WebApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temporary_directory.name)
        self.previous_center = web.center
        self.previous_file = web.APPOINTMENTS_FILE
        self.previous_appointments = web.appointments
        web.center = ServiceCenter(self.data_dir)
        web.APPOINTMENTS_FILE = self.data_dir / "appointments.json"
        web.appointments = {}
        web.app.config.update(TESTING=True)
        self.client = web.app.test_client()

    def tearDown(self):
        web.center = self.previous_center
        web.APPOINTMENTS_FILE = self.previous_file
        web.appointments = self.previous_appointments
        self.temporary_directory.cleanup()

    def customer_and_vehicle(self):
        response = self.client.post("/api/customers", json={"name": "Jordan Sample", "phone": "555-0101"})
        self.assertEqual(response.status_code, 201)
        customer = response.get_json()
        response = self.client.post("/api/vehicles", json={
            "customer_id": customer["customer_id"],
            "registration_number": "NL-204",
            "model": "Touring",
            "kilometres": 42000,
        })
        self.assertEqual(response.status_code, 201)
        return customer, response.get_json()

    def test_dashboard_and_homepage_are_available(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertIn("NORTHLINE", self.client.get("/").get_data(as_text=True))
        self.assertIn("totals", self.client.get("/api/dashboard").get_json())

    def test_customer_registration_and_search(self):
        self.customer_and_vehicle()
        response = self.client.get("/api/customers?q=jordan")
        self.assertEqual(len(response.get_json()), 1)

    def test_invalid_customer_is_rejected(self):
        response = self.client.post("/api/customers", json={"name": "", "phone": "bad"})
        self.assertEqual(response.status_code, 400)

    def test_duplicate_vehicle_registration_is_rejected(self):
        customer, _vehicle = self.customer_and_vehicle()
        response = self.client.post("/api/vehicles", json={
            "customer_id": customer["customer_id"], "registration_number": "nl-204",
            "model": "Other", "kilometres": 100,
        })
        self.assertEqual(response.status_code, 400)

    def test_vehicle_requires_existing_customer(self):
        response = self.client.post("/api/vehicles", json={
            "customer_id": "C999", "registration_number": "NL-999", "model": "Other", "kilometres": 0,
        })
        self.assertEqual(response.status_code, 400)

    def test_appointment_booking_is_persisted(self):
        _customer, vehicle = self.customer_and_vehicle()
        response = self.client.post("/api/appointments", json={
            "vehicle_id": vehicle["vehicle_id"], "service_date": "2026-12-10", "complaint": "Brake inspection",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(self.client.get("/api/appointments").get_json()), 1)
        self.assertTrue(web.APPOINTMENTS_FILE.exists())

    def test_job_assignment_and_completion(self):
        _customer, vehicle = self.customer_and_vehicle()
        mechanic = self.client.post("/api/mechanics", json={"name": "Taylor Tech"}).get_json()
        job = self.client.post("/api/jobs", json={
            "vehicle_id": vehicle["vehicle_id"], "complaint": "Annual service", "service_date": "2026-12-10",
        }).get_json()
        response = self.client.put(f"/api/jobs/{job['job_id']}", json={
            "mechanic": mechanic["name"], "labour_charge": 75,
        })
        self.assertEqual(response.status_code, 200)
        response = self.client.put(f"/api/jobs/{job['job_id']}", json={"status": "Completed"})
        self.assertEqual(response.get_json()["status"], "Completed")

    def test_parts_usage_updates_stock_and_rejects_overuse(self):
        _customer, vehicle = self.customer_and_vehicle()
        job = self.client.post("/api/jobs", json={"vehicle_id": vehicle["vehicle_id"], "complaint": "Replace filter"}).get_json()
        part = self.client.post("/api/parts", json={"name": "Air filter", "price": 18, "quantity": 1}).get_json()
        self.assertEqual(self.client.post(f"/api/jobs/{job['job_id']}/parts", json={
            "part_id": part["part_id"], "quantity": 2,
        }).status_code, 400)
        self.assertEqual(web.center.spare_parts[part["part_id"]].quantity, 1)

    def test_invoice_generation_requires_completed_job(self):
        _customer, vehicle = self.customer_and_vehicle()
        job = self.client.post("/api/jobs", json={"vehicle_id": vehicle["vehicle_id"], "complaint": "Inspection"}).get_json()
        self.assertEqual(self.client.post("/api/invoices", json={"job_id": job["job_id"]}).status_code, 400)

    def test_reports_use_live_records(self):
        self.customer_and_vehicle()
        report = self.client.get("/api/reports").get_json()
        self.assertEqual(report["completed_jobs"], 0)
        self.assertEqual(len(report["stock"]), 0)

    def test_customer_and_vehicle_updates_persist(self):
        customer, vehicle = self.customer_and_vehicle()
        response = self.client.put(f"/api/customers/{customer['customer_id']}", json={
            "name": "Jordan Updated", "phone": "555-0102",
        })
        self.assertEqual(response.get_json()["name"], "Jordan Updated")
        response = self.client.put(f"/api/vehicles/{vehicle['vehicle_id']}", json={
            "customer_id": customer["customer_id"], "registration_number": "NL-205",
            "model": "Touring SE", "kilometres": 43000,
        })
        self.assertEqual(response.get_json()["registration_number"], "NL-205")
        restarted = ServiceCenter(self.data_dir)
        self.assertEqual(restarted.vehicles[vehicle["vehicle_id"]].registration_number, "NL-205")


if __name__ == "__main__":
    unittest.main()
import tempfile
import unittest
from pathlib import Path

from reports import Reports
from service_center import ServiceCenter


class ServiceCenterTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temporary_directory.name)
        self.center = ServiceCenter(self.data_dir)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_valid_customer_registration(self):
        customer = self.center.add_customer("Alex Sample", "555-0101")
        self.assertEqual(customer.name, "Alex Sample")

    def test_invalid_customer_details_are_rejected(self):
        with self.assertRaises(ValueError):
            self.center.add_customer("", "abc")

    def test_duplicate_vehicle_registration_is_rejected(self):
        customer = self.center.add_customer("Alex", "5550101")
        self.center.add_vehicle(customer.customer_id, "AB-123", "Hatchback", 100)
        with self.assertRaises(ValueError):
            self.center.add_vehicle(customer.customer_id, "ab-123", "Sedan", 0)

    def test_vehicle_requires_existing_customer(self):
        with self.assertRaisesRegex(ValueError, "Customer not found"):
            self.center.add_vehicle("C999", "AB-123", "Hatchback", 0)

    def test_job_can_be_created_for_registered_vehicle(self):
        vehicle = self._vehicle()
        job = self.center.book_job(vehicle.vehicle_id, "Annual service", "2026-04-12")
        self.assertEqual(job.status, "Pending")

    def test_mechanic_assignment_updates_job(self):
        job = self._job()
        self.center.add_mechanic("Jamie Mechanic")
        updated = self.center.assign_mechanic(job.job_id, "Jamie Mechanic", 80)
        self.assertEqual(updated.status, "In Progress")

    def test_insufficient_stock_does_not_change_stock(self):
        job = self._job()
        part = self.center.add_spare_part("Oil filter", 12.5, 1)
        with self.assertRaisesRegex(ValueError, "Not enough stock"):
            self.center.use_part(job.job_id, part.part_id, 2)
        self.assertEqual(part.quantity, 1)

    def test_job_requires_mechanic_before_completion(self):
        job = self._job()
        with self.assertRaisesRegex(ValueError, "assigned mechanic"):
            self.center.update_job_status(job.job_id, "Completed")

    def test_only_pending_jobs_can_be_cancelled(self):
        job = self._job()
        self.center.cancel_job(job.job_id)
        self.assertNotIn(job.job_id, self.center.jobs)
        active_job = self.center.book_job(job.vehicle_id, "Follow-up service", "2026-04-12")
        self.center.assign_mechanic(active_job.job_id, "Jamie", 10)
        with self.assertRaisesRegex(ValueError, "Only pending"):
            self.center.cancel_job(active_job.job_id)

    def test_completed_job_invoice_includes_labour_and_parts(self):
        job = self._job()
        self.center.assign_mechanic(job.job_id, "Jamie", 100)
        part = self.center.add_spare_part("Oil filter", 12.5, 3)
        self.center.use_part(job.job_id, part.part_id, 2)
        self.center.update_job_status(job.job_id, "Completed")
        invoice = self.center.generate_invoice(job.job_id)
        self.assertEqual(invoice.grand_total, 125.0)
        with self.assertRaisesRegex(ValueError, "already has an invoice"):
            self.center.generate_invoice(job.job_id)

    def test_records_and_stock_survive_restart(self):
        customer = self.center.add_customer("Alex", "5550101")
        vehicle = self.center.add_vehicle(customer.customer_id, "AB-123", "Hatchback", 100)
        job = self.center.book_job(vehicle.vehicle_id, "Inspection")
        part = self.center.add_spare_part("Filter", 5, 2)
        self.center.use_part(job.job_id, part.part_id, 1)
        restarted = ServiceCenter(self.data_dir)
        self.assertIn(job.job_id, restarted.jobs)
        self.assertEqual(restarted.spare_parts[part.part_id].quantity, 1)

    def test_monthly_revenue_and_parts_usage_reports(self):
        job = self._job()
        self.center.assign_mechanic(job.job_id, "Jamie", 20)
        part = self.center.add_spare_part("Filter", 5, 2)
        self.center.use_part(job.job_id, part.part_id, 1)
        self.center.update_job_status(job.job_id, "Completed")
        self.center.generate_invoice(job.job_id)
        report = Reports(self.center)
        self.assertEqual(report.monthly_revenue("2026-04"), 25.0)
        self.assertEqual(report.parts_usage(), [("Filter", 1)])

    def _vehicle(self):
        customer = self.center.add_customer("Alex", "5550101")
        return self.center.add_vehicle(customer.customer_id, "AB-123", "Hatchback", 100)

    def _job(self):
        return self.center.book_job(self._vehicle().vehicle_id, "Annual service", "2026-04-12")


if __name__ == "__main__":
    unittest.main()
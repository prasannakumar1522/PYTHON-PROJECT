from collections import Counter


class Reports:
    def __init__(self, service_center):
        self.center = service_center

    def monthly_revenue(self, year_month):
        return round(sum(
            invoice.grand_total
            for invoice in self.center.invoices.values()
            if invoice.service_date.startswith(year_month)
        ), 2)

    def parts_usage(self):
        counts = Counter()
        for job in self.center.jobs.values():
            for used in job.parts_used:
                counts[used["name"]] += used["quantity"]
        return counts.most_common()

    def jobs_by_status(self, status=None):
        return [job for job in self.center.jobs.values()
                if status is None or job.status == status]
class Invoice:
    def __init__(self, invoice_id, job_id, customer_name, registration_number,
                 service_date, labour_charge, parts, parts_total, grand_total):
        self.invoice_id = str(invoice_id)
        self.job_id = str(job_id)
        self.customer_name = customer_name
        self.registration_number = registration_number
        self.service_date = service_date
        self.labour_charge = float(labour_charge)
        self.parts = list(parts)
        self.parts_total = float(parts_total)
        self.grand_total = float(grand_total)

    def to_dict(self):
        return {
            "invoice_id": self.invoice_id,
            "job_id": self.job_id,
            "customer_name": self.customer_name,
            "registration_number": self.registration_number,
            "service_date": self.service_date,
            "labour_charge": self.labour_charge,
            "parts": self.parts,
            "parts_total": self.parts_total,
            "grand_total": self.grand_total,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(**data)
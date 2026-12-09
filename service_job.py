class ServiceJob:
    STATUSES = ("Pending", "In Progress", "Completed")

    def __init__(self, job_id, vehicle_id, service_date, complaint,
                 assigned_mechanic="", status="Pending", labour_charge=0.0,
                 parts_used=None):
        self.job_id = str(job_id)
        self.vehicle_id = str(vehicle_id)
        self.service_date = service_date
        self.complaint = complaint.strip()
        self.assigned_mechanic = assigned_mechanic.strip()
        self.status = status
        self.labour_charge = float(labour_charge)
        self.parts_used = list(parts_used or [])

    def to_dict(self):
        return {
            "job_id": self.job_id,
            "vehicle_id": self.vehicle_id,
            "service_date": self.service_date,
            "complaint": self.complaint,
            "assigned_mechanic": self.assigned_mechanic,
            "status": self.status,
            "labour_charge": self.labour_charge,
            "parts_used": self.parts_used,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(**data)
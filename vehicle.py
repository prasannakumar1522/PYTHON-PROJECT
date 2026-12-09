class Vehicle:
    def __init__(self, vehicle_id, customer_id, registration_number, model, kilometres):
        self.vehicle_id = str(vehicle_id)
        self.customer_id = str(customer_id)
        self.registration_number = registration_number.strip().upper()
        self.model = model.strip()
        self.kilometres = int(kilometres)

    def to_dict(self):
        return {
            "vehicle_id": self.vehicle_id,
            "customer_id": self.customer_id,
            "registration_number": self.registration_number,
            "model": self.model,
            "kilometres": self.kilometres,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(**data)
class Customer:
    def __init__(self, customer_id, name, phone):
        self.customer_id = str(customer_id)
        self.name = name.strip()
        self.phone = phone.strip()

    def to_dict(self):
        return {"customer_id": self.customer_id, "name": self.name, "phone": self.phone}

    @classmethod
    def from_dict(cls, data):
        return cls(data["customer_id"], data["name"], data["phone"])
class SparePart:
    def __init__(self, part_id, name, price, quantity):
        self.part_id = str(part_id)
        self.name = name.strip()
        self.price = float(price)
        self.quantity = int(quantity)

    def to_dict(self):
        return {
            "part_id": self.part_id,
            "name": self.name,
            "price": self.price,
            "quantity": self.quantity,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(**data)
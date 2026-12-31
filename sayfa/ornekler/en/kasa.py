"""Till report: adds up the discounted sales."""


class Basket:
    def __init__(self, customer):
        self.customer = customer
        self.items = []

    def add(self, name, price, count=1):
        self.items.append((name, price, count))

    def total(self):
        return sum(price * count for _, price, count in self.items)


def discount(total, rate):
    return total - total * rate // 100


def report(baskets, rates):
    till = {}
    for basket in baskets:
        rate = rates.get(basket.customer, 0)
        paid = discount(basket.total(), rate)
        till[basket.customer] = paid
        print(basket.customer, paid)
        if paid < 0:
            raise ValueError("the till went negative")
    return sum(till.values())


rates = {"Ada": 10, "Can": 20}
rates["Efe"] = rates["Can"] * 7

baskets = []
for customer in ("Ada", "Can", "Efe"):
    basket = Basket(customer)
    for no in range(1, 5):
        basket.add(f"item {no}", 25 * no)
    baskets.append(basket)

print(report(baskets, rates))

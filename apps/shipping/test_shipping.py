import unittest
from decimal import Decimal

from shipping import shipping_cost


class ShippingTests(unittest.TestCase):
    def test_charges_for_each_started_kilogram(self):
        self.assertEqual(shipping_cost(Decimal("1.00")), Decimal("5.25"))
        self.assertEqual(shipping_cost(Decimal("1.01")), Decimal("6.50"))

    def test_rejects_zero_weight(self):
        with self.assertRaises(ValueError):
            shipping_cost(Decimal("0"))

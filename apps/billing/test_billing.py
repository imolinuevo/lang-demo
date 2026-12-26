import unittest
from decimal import Decimal

from billing import line_total


class BillingTests(unittest.TestCase):
    def test_rounds_the_extended_price(self):
        self.assertEqual(line_total(Decimal("2.005"), 2), Decimal("4.01"))
        self.assertEqual(line_total(Decimal("2.005"), 1), Decimal("2.01"))

    def test_rejects_negative_quantity(self):
        with self.assertRaises(ValueError):
            line_total(Decimal("2.00"), -1)

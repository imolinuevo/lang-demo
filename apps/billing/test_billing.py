import unittest
from decimal import Decimal

from billing import water_bill_total


class WaterBillTests(unittest.TestCase):
    def test_adds_service_usage_wastewater_and_other_charges(self):
        total = water_bill_total(
            Decimal("15.00"), Decimal("10.5"), Decimal("2.40"), Decimal("8.00"), Decimal("3.00")
        )
        self.assertEqual(total, Decimal("51.20"))

    def test_zero_usage_still_includes_service_charge(self):
        self.assertEqual(water_bill_total(Decimal("15"), Decimal("0"), Decimal("2.40")), Decimal("15.00"))

    def test_rounds_the_total_once_after_adding_all_charges(self):
        total = water_bill_total(Decimal("15.00"), Decimal("0.005"), Decimal("1"), Decimal("0.005"))
        self.assertEqual(total, Decimal("15.01"))

    def test_rejects_negative_usage(self):
        with self.assertRaises(ValueError):
            water_bill_total(Decimal("15.00"), Decimal("-1"), Decimal("2.40"))

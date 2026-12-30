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

    def test_extra_fee_applied_for_C003_over_4m3(self):
        # Service charge 0, usage 5 m³, rate $1/m³ => base $5.00 + extra $0.10 = $5.10
        total = water_bill_total(
            Decimal("0"), Decimal("5"), Decimal("1"), client_id="C003"
        )
        self.assertEqual(total, Decimal("5.10"))

    def test_no_extra_fee_for_C003_at_or_below_4m3(self):
        total = water_bill_total(
            Decimal("0"), Decimal("4"), Decimal("1"), client_id="C003"
        )
        self.assertEqual(total, Decimal("4.00"))

    def test_no_extra_fee_for_other_clients(self):
        total = water_bill_total(
            Decimal("0"), Decimal("6"), Decimal("1"), client_id="XYZ"
        )
        self.assertEqual(total, Decimal("6.00"))

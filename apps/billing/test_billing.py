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

    # New tests for client‑specific extra fee
    def test_extra_fee_applied_for_c001_when_usage_exceeds_threshold(self):
        total = water_bill_total(
            Decimal("10.00"),  # service charge
            Decimal("12.5"),   # water used (2.5 m³ over 10)
            Decimal("2.00"),  # rate per m³
            Decimal("0"),
            Decimal("0"),
            client_id="C001",
        )
        # Expected: 10 + 12.5*2 + (2.5*0.5) = 10 + 25 + 1.25 = 36.25
        self.assertEqual(total, Decimal("36.25"))

    def test_no_extra_fee_for_c001_when_usage_is_at_or_below_threshold(self):
        total = water_bill_total(
            Decimal("10.00"),
            Decimal("9.75"),
            Decimal("2.00"),
            client_id="C001",
        )
        # Expected: 10 + 9.75*2 = 10 + 19.5 = 29.50
        self.assertEqual(total, Decimal("29.50"))

    def test_no_extra_fee_for_other_clients_even_if_usage_exceeds_threshold(self):
        total = water_bill_total(
            Decimal("10.00"),
            Decimal("15.00"),
            Decimal("2.00"),
            client_id="C002",
        )
        # Expected: 10 + 15*2 = 10 + 30 = 40.00 (no extra fee)
        self.assertEqual(total, Decimal("40.00"))

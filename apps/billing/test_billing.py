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


class WaterBillC002ExtraFeeTests(unittest.TestCase):
    def test_extra_fee_applied_for_whole_excess(self):
        # 13.7 m³ usage => 1 m³ excess (floor), extra $0.20 added.
        total = water_bill_total(
            Decimal("0"),  # service charge
            Decimal("13.7"),
            Decimal("1"),   # rate per m³
            Decimal("0"),   # wastewater fee
            Decimal("0"),   # other fees
            client_id="C002",
        )
        # Base charge: 13.7 * 1 = 13.70, extra fee: 0.20, total = 13.90
        self.assertEqual(total, Decimal("13.90"))

    def test_no_extra_fee_when_excess_is_less_than_one_cubic_meter(self):
        # 12.4 m³ usage => excess 0.4, floor to 0, no extra fee.
        total = water_bill_total(
            Decimal("0"),
            Decimal("12.4"),
            Decimal("1"),
            client_id="C002",
        )
        self.assertEqual(total, Decimal("12.40"))

    def test_no_extra_fee_for_other_clients(self):
        total = water_bill_total(
            Decimal("0"),
            Decimal("20"),
            Decimal("1"),
            client_id="C001",
        )
        # No extra fee should be applied; just base charge.
        self.assertEqual(total, Decimal("20.00"))


if __name__ == "__main__":
    unittest.main()

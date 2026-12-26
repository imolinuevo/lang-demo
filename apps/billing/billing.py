import argparse
import csv
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path


def water_bill_total(
    service_charge: Decimal,
    water_used_m3: Decimal,
    rate_per_m3: Decimal,
    wastewater_fee: Decimal = Decimal("0"),
    other_fees: Decimal = Decimal("0"),
) -> Decimal:
    """Return the charge for one billing period, rounded to cents."""
    amounts = (service_charge, water_used_m3, rate_per_m3, wastewater_fee, other_fees)
    if any(not amount.is_finite() or amount < 0 for amount in amounts):
        raise ValueError("Usage, rates, and charges must be finite and non-negative")

    total = service_charge + water_used_m3 * rate_per_m3 + wastewater_fee + other_fees
    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def main() -> None:
    parser = argparse.ArgumentParser(description="Calculate water bills from a billing-period CSV.")
    parser.add_argument("input_csv", type=Path)
    args = parser.parse_args()

    with args.input_csv.open(encoding="utf-8", newline="") as source:
        writer = csv.writer(sys.stdout)
        writer.writerow(["client_id", "period_start", "period_end", "total_usd"])
        for row in csv.DictReader(source):
            total = water_bill_total(
                service_charge=Decimal(row["service_charge_usd"]),
                water_used_m3=Decimal(row["water_used_m3"]),
                rate_per_m3=Decimal(row["rate_usd_per_m3"]),
                wastewater_fee=Decimal(row["wastewater_fee_usd"]),
                other_fees=Decimal(row["other_fees_usd"]),
            )
            writer.writerow([row["client_id"], row["period_start"], row["period_end"], total])


if __name__ == "__main__":
    main()

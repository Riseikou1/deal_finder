import csv
from pathlib import Path
from statistics import median

from .models import CONDITIONS, Estimate, Offer, cents, clean_text, money, product_key


def median_cents(prices: list[int]) -> int:
    return int(median(prices) + 0.5)


class Catalog:
    def __init__(self, path: Path | None = None):
        self.prices: dict[tuple[str, str], dict[str, int]] = {}
        if path is None:
            return

        required = {"product", "price_usd", "source"}
        with path.open(encoding="utf-8-sig", newline="") as file:
            rows = csv.DictReader(file)
            if not required.issubset(rows.fieldnames or ()):
                raise ValueError(f"{path} requires the columns product, price_usd and source")
            for row in rows:
                try:
                    key = product_key(row["product"] or "")
                    price = cents(row["price_usd"] or "")
                    source = clean_text(row["source"] or "")
                    condition = (row.get("condition") or "new").strip().casefold()
                    if not key or not price or not source or condition not in CONDITIONS:
                        raise ValueError("expected a product, positive price, source and valid condition")
                except (ValueError, ArithmeticError) as error:
                    raise ValueError(f"{path.name}, line {rows.line_num}: {error}") from error
                quotes = self.prices.setdefault((key, condition), {})
                if source in quotes and quotes[source] != price:
                    raise ValueError(f"{path.name}, line {rows.line_num}: conflicting prices from {source}")
                quotes[source] = price

    def estimate(self, offer: Offer) -> Estimate | None:
        quotes = self.prices.get((offer.product_key, offer.condition))
        if not quotes:
            return None
        return Estimate(
            "reference_catalog",
            median_cents(list(quotes.values())),
            tuple(f"{source} ({money(price)})" for source, price in quotes.items()),
        )

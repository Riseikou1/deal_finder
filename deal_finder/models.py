from dataclasses import dataclass
from decimal import Decimal
import re
import unicodedata


CONDITIONS = ("new", "refurbished", "open_box", "used")
AMOUNT = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?"
CONDITION_TEXT = {
    "refurbished": r"\b(?:certified\s+)?(?:refurb(?:ished)?|renewed|reconditioned)\b",
    "open_box": r"\b(?:open[ -]box|like[ -]new)\b",
    "used": r"\b(?:used|pre[ -]owned|second[ -]hand)\b",
}


def cents(value: str) -> int:
    value = value.strip().removeprefix("$")
    if not re.fullmatch(AMOUNT, value):
        raise ValueError("expected a USD amount such as 149.99")
    amount = int(Decimal(value.replace(",", "")) * 100)
    if not 0 <= amount <= 100_000_000:
        raise ValueError("amount must be between $0 and $1,000,000")
    return amount


def money(amount: int) -> str:
    return f"${amount / 100:,.2f}"


def clean_text(value: str) -> str:
    return " ".join("".join(
        " " if unicodedata.category(char).startswith("C") else char for char in value
    ).split())


def product_key(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    value = value.replace("+", " plus ").replace("&", " and ")
    value = re.sub(r"['’]", "", value)
    return " ".join(re.findall(r"[^\W_]+", value))


@dataclass(frozen=True)
class Offer:
    product: str
    condition: str
    price_cents: int
    url: str
    url_key: str
    retailer: str = ""
    published_on: str = ""
    advertised_reference_cents: int | None = None

    @property
    def product_key(self) -> str:
        return product_key(self.product)


@dataclass(frozen=True)
class Estimate:
    basis: str
    value_cents: int
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class Opportunity:
    product: str
    condition: str
    url: str
    retailer: str
    price_cents: int
    reference_cents: int
    savings_cents: int
    savings_percent: float
    basis: str
    evidence: tuple[str, ...]

    @classmethod
    def from_estimate(cls, offer: Offer, estimate: Estimate) -> "Opportunity":
        savings = estimate.value_cents - offer.price_cents
        return cls(
            offer.product, offer.condition, offer.url, offer.retailer,
            offer.price_cents, estimate.value_cents, savings,
            round(100 * savings / estimate.value_cents, 2),
            estimate.basis, estimate.evidence,
        )

from decimal import Decimal
import re
import unicodedata


AMOUNT = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?"
MAX_PRICE_CENTS = 100_000_000


def cents(value: str) -> int:
    return int(Decimal(value.replace(",", "")) * 100)


def clean_text(value: str) -> str:
    return " ".join("".join(
        " " if unicodedata.category(char).startswith("C") else char for char in value
    ).split())

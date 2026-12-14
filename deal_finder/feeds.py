from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from .models import AMOUNT, CONDITION_TEXT, Offer, cents, clean_text


DEFAULT_FEED = "https://www.dealnews.com/?rss=1&sort=time"
MAX_FEED_BYTES = 3_000_000
TRACKING_KEYS = {"fbclid", "gclid", "iref", "msclkid"}
OFFER_PRICE = re.compile(
    rf"(?:\s+(?:for|now|only|at)\s+|\s*[:–—]\s*|\s+-\s+)\$(?P<price>{AMOUNT})"
    r"(?![.,]\d)(?=\s|[),+]|$)",
    re.IGNORECASE,
)
INVALID_TITLE = re.compile(
    r"\b(?:up to|under|starting at|as low as|buy one|get one|pre[ -]?order)\b"
    r"|\$[\d,.]+\s*(?:off\b|savings\b|/|[-–]\s*\$)"
    r"|(?:\$[\d,.]+)\s*(?:and up|or more|each|per\b|a month|to\s*\$)"
    r"|\b(?:from|save)\s+(?:USD\s*)?\$|\b\d+\s*%\s*(?:off|less)\b",
    re.IGNORECASE,
)
REFERENCE_PRICE = re.compile(
    rf"(?:\b(?:down from|regularly|normally|originally|was|versus|compared to)"
    rf"\s+|\b(?:list price|msrp)\s*(?:of\s+|is\s+|[:=]\s*)?)\$(?P<price>{AMOUNT})"
    r"(?![\d,.]\d|\d|\s*(?:off\b|savings\b|/))",
    re.IGNORECASE,
)


class FeedText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in {"br", "div", "li", "p"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in {"div", "li", "p"}:
            self.parts.append(" ")

    def handle_data(self, data):
        self.parts.append(data)


def plain_text(value: str) -> str:
    parser = FeedText()
    parser.feed(value)
    parser.close()
    return clean_text(unescape("".join(parser.parts)))


def field(item: ElementTree.Element, name: str) -> str:
    child = item.find(f"{{*}}{name}")
    return "".join(child.itertext()).strip() if child is not None else ""


def url_key(url: str) -> str:
    if any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in url):
        raise ValueError("invalid link")
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None:
        raise ValueError("expected an HTTP(S) link")
    host = parts.netloc.lower()
    query = urlencode(sorted(
        (key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.lower() not in TRACKING_KEYS and not key.lower().startswith("utm_")
    ))
    return host + (parts.path.rstrip("/") or "/") + ("?" + query if query else "")


def published_date(item: ElementTree.Element, today: date) -> str:
    value = field(item, "pubDate") or field(item, "published") or field(item, "updated")
    if value:
        try:
            try:
                timestamp = datetime.fromisoformat(value)
            except ValueError:
                timestamp = parsedate_to_datetime(value)
            if timestamp.tzinfo is not None:
                timestamp = timestamp.astimezone(timezone.utc)
            return min(timestamp.date(), today).isoformat()
        except (OverflowError, ValueError):
            pass
    return today.isoformat()


def advertised_reference(summary: str, paid: int) -> int | None:
    try:
        values = {cents(match["price"]) for match in REFERENCE_PRICE.finditer(summary)}
    except ValueError:
        return None
    if len(values) == 1:
        value = values.pop()
        if value > paid:
            return value
    return None


def parse_offer(item: ElementTree.Element, base_url: str, now: datetime) -> Offer | None:
    title = plain_text(field(item, "title"))
    deal_type = field(item, "dealType").casefold()
    expiry = field(item, "expires")
    if expiry:
        expires = datetime.fromisoformat(expiry)
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires <= now:
            return None

    if deal_type not in {"", "deal", "product"}:
        return None
    if field(item, "currency").upper() not in {"", "USD"}:
        return None
    if re.search(r"\b(?:CAD|AUD|NZD|SGD|HKD|EUR|GBP|KRW)\b|[AC]\$|[€£₩]", title, re.I):
        return None
    title = re.sub(r"\bUS\$", "$", title, flags=re.I)

    # DealNews rounds some headline prices. Its structured price carries the exact cents.
    # Requiring a unit-price headline also rejects thresholds carried in a price field.
    match = OFFER_PRICE.search(title)
    if not match:
        return None
    suffix = re.split(r"\s+\+\s+", title[match.end():], maxsplit=1)[0]
    if INVALID_TITLE.search(title[:match.end()] + suffix):
        return None
    amount = cents(field(item, "price") or match["price"])
    if amount == 0 or abs(amount - cents(match["price"])) > 50:
        return None
    if re.search(r"\b(?:to|or)\s+\$|^\+|\b(?:mail[ -]in )?rebate\b", suffix, re.I):
        return None

    product = title[:match.start()].strip(" :-–—")
    summary = plain_text(field(item, "description") or field(item, "summary") or field(item, "content"))
    condition = "new"
    for label, pattern in CONDITION_TEXT.items():
        if re.search(pattern, product, re.I) or re.search(
            rf"\b(?:in|is|are|comes in|listed as)\s+(?:an?\s+)?{pattern}", summary, re.I
        ):
            condition = label
            product = re.sub(pattern, "", product, flags=re.I)
            break
    product = clean_text(product).strip(" :-–—()[]")
    if not product or re.search(r"\b(?:shipping|delivery|orders?)$", product, re.I):
        return None

    link = field(item, "link")
    if not link:
        link = next(
            (element.get("href", "") for element in item.findall("{*}link")
             if element.get("rel", "alternate") == "alternate"),
            "",
        )
    if not link:
        return None
    url = urljoin(base_url, link)
    return Offer(
        product=product,
        condition=condition,
        price_cents=amount,
        url=url,
        url_key=url_key(url),
        retailer=plain_text(field(item, "retailer")),
        published_on=published_date(item, now.date()),
        advertised_reference_cents=advertised_reference(summary, amount),
    )


def parse_feed(data: bytes, base_url: str = "", now: datetime | None = None) -> tuple[list[Offer], int]:
    if len(data) > MAX_FEED_BYTES or re.search(br"<!\s*(?:DOCTYPE|ENTITY)", data.replace(b"\0", b""), re.I):
        raise ValueError("unsupported XML declarations or feed size")
    root = ElementTree.fromstring(data)
    kind = root.tag.rsplit("}", 1)[-1]
    if kind == "rss" and root.find("{*}channel") is not None:
        entries = root.findall("{*}channel/{*}item")
    elif kind == "feed":
        entries = root.findall("{*}entry")
    elif kind == "RDF":
        entries = root.findall("{*}item")
    else:
        raise ValueError("expected an RSS or Atom feed")
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    offers = []
    for entry in entries:
        try:
            offer = parse_offer(entry, base_url, now)
        except (ArithmeticError, ValueError):
            continue
        if offer:
            offers.append(offer)
    return offers, len(entries)


def read_feed(source: str) -> tuple[list[Offer], int]:
    if source.startswith(("https://", "http://")):
        url_key(source)
        request = Request(
            source,
            headers={"User-Agent": "DealFinder/1.0 (personal RSS reader)",
                     "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"},
        )
        with urlopen(request, timeout=12) as response:
            return parse_feed(response.read(MAX_FEED_BYTES + 1), response.url)
    with Path(source).expanduser().open("rb") as feed:
        return parse_feed(feed.read(MAX_FEED_BYTES + 1))

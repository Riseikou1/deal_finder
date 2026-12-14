from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
import sqlite3

from .models import Estimate, Offer, Opportunity
from .pricing import Catalog, median_cents


SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    url_key TEXT NOT NULL,
    price_cents INTEGER NOT NULL,
    product_key TEXT NOT NULL,
    condition TEXT NOT NULL,
    published_on TEXT NOT NULL,
    seen_at TEXT NOT NULL,
    url TEXT NOT NULL,
    PRIMARY KEY (url_key, price_cents)
);
CREATE INDEX IF NOT EXISTS observations_product ON observations
    (product_key, condition, published_on);
CREATE TABLE IF NOT EXISTS alerts (
    url_key TEXT NOT NULL,
    price_cents INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (url_key, price_cents)
);
"""


@dataclass
class Report:
    entries: int
    offers: int
    reference_matches: int = 0
    already_alerted: int = 0
    alerts: list[Opportunity] = field(default_factory=list)
    advertised_comparisons: list[Opportunity] = field(default_factory=list)
    feed_errors: list[str] = field(default_factory=list)


def open_store(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=30)
    db.executescript(SCHEMA)
    return db


def history_estimate(db: sqlite3.Connection, offer: Offer, today: date) -> Estimate | None:
    rows = db.execute(
        """SELECT url_key, url, price_cents, published_on
           FROM observations
           WHERE product_key = ? AND condition = ? AND url_key != ?
                 AND published_on >= ? AND published_on < ?
           ORDER BY seen_at DESC, published_on DESC, price_cents ASC, url_key ASC""",
        (offer.product_key, offer.condition, offer.url_key,
         (today - timedelta(days=90)).isoformat(), min(offer.published_on, today.isoformat())),
    )
    comparable = {}
    for key, url, price, published in rows:
        comparable.setdefault(key, (url, price, published))

    if len(comparable) < 3 or len({row[2] for row in comparable.values()}) < 2:
        return None
    return Estimate(
        "past_listings",
        median_cents([row[1] for row in comparable.values()]),
        tuple(row[0] for row in comparable.values()),
    )


def qualifies(opportunity: Opportunity, minimum_cents: int, minimum_percent: Decimal) -> bool:
    return (
        opportunity.savings_cents > 0
        and opportunity.savings_cents >= minimum_cents
        and 100 * opportunity.savings_cents >= minimum_percent * opportunity.reference_cents
    )


def evaluate(
    db: sqlite3.Connection, offers: list[Offer], entries: int, catalog: Catalog,
    minimum_cents: int, minimum_percent: Decimal, now: datetime | None = None,
) -> Report:
    now = now or datetime.now(timezone.utc)
    unique: dict[str, Offer] = {}
    for offer in offers:
        previous = unique.get(offer.url_key)
        if previous is None or offer.published_on > previous.published_on:
            unique[offer.url_key] = offer
        elif offer.published_on == previous.published_on:
            if (offer.price_cents, offer.advertised_reference_cents is None) < (
                previous.price_cents, previous.advertised_reference_cents is None
            ):
                unique[offer.url_key] = offer

    report = Report(entries=entries, offers=len(unique))
    timestamp = now.isoformat(timespec="microseconds")
    with db:
        db.execute("BEGIN IMMEDIATE")
        for offer in unique.values():
            estimate = catalog.estimate(offer) or history_estimate(db, offer, now.date())
            if estimate is None:
                if offer.advertised_reference_cents is not None:
                    estimate = Estimate(
                        "advertised_comparison", offer.advertised_reference_cents, (offer.url,)
                    )
                    opportunity = Opportunity.from_estimate(offer, estimate)
                    if qualifies(opportunity, minimum_cents, minimum_percent):
                        report.advertised_comparisons.append(opportunity)
                continue

            report.reference_matches += 1
            opportunity = Opportunity.from_estimate(offer, estimate)
            if qualifies(opportunity, minimum_cents, minimum_percent):
                result = db.execute(
                    "INSERT OR IGNORE INTO alerts VALUES (?, ?, ?, ?)",
                    (offer.url_key, offer.price_cents, timestamp, json.dumps(asdict(opportunity))),
                )
                if result.rowcount:
                    report.alerts.append(opportunity)
                else:
                    report.already_alerted += 1

        db.executemany(
            "INSERT OR IGNORE INTO observations VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                (offer.url_key, offer.price_cents, offer.product_key, offer.condition,
                 offer.published_on, timestamp, offer.url)
                for offer in unique.values()
            ),
        )

    for results in (report.alerts, report.advertised_comparisons):
        results.sort(key=lambda deal: (-deal.savings_cents, -deal.savings_percent, deal.product.casefold()))
    return report


def recent_alerts(db: sqlite3.Connection, limit: int) -> list[dict]:
    return [
        {"recorded_at": timestamp, **json.loads(payload)}
        for timestamp, payload in db.execute(
            "SELECT created_at, payload FROM alerts ORDER BY created_at DESC, rowid LIMIT ?", (limit,),
        )
    ]

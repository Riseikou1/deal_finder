import argparse
from contextlib import closing
from dataclasses import asdict
from decimal import Decimal, InvalidOperation
import http.client
import json
from pathlib import Path
import sqlite3
import sys
import time
from xml.etree import ElementTree

from .feeds import DEFAULT_FEED, read_feed
from .models import Offer, cents, money
from .pricing import Catalog
from .store import Report, evaluate, open_store, recent_alerts


ROOT = Path(__file__).resolve().parent.parent
BASIS = {
    "reference_catalog": "reference catalog",
    "past_listings": "prior listings",
    "advertised_comparison": "advertised comparison",
}


def dollars(value: str) -> int:
    try:
        return cents(value)
    except (ArithmeticError, ValueError) as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def percentage(value: str) -> Decimal:
    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise argparse.ArgumentTypeError("enter a percentage between 0 and 100") from error
    if not number.is_finite() or not 0 <= number <= 100:
        raise argparse.ArgumentTypeError("enter a percentage between 0 and 100")
    return number


def positive_integer(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("enter a positive integer")
    return number


def add_thresholds(command: argparse.ArgumentParser) -> None:
    command.add_argument("--min-savings", type=dollars, default=5_000, metavar="USD",
                         help="minimum savings in dollars (default: 50)")
    command.add_argument("--min-percent", type=percentage, default=Decimal(10), metavar="PERCENT",
                         help="minimum savings percentage (default: 10)")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Find and track worthwhile USD deals from RSS or Atom feeds.")
    parser.add_argument("--db", type=Path, default=ROOT / ".deal-finder.sqlite3",
                        help="SQLite database path")
    parser.add_argument("--json", action="store_true", help="print machine-readable results")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (("scan", "check feeds once"), ("watch", "check feeds on a timer")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--feed", action="append", help="feed URL or local XML file. Repeat to add feeds.")
        command.add_argument("--catalog", type=Path, help="CSV with USD reference prices")
        add_thresholds(command)
        if name == "watch":
            command.add_argument("--interval", type=positive_integer, default=900, metavar="SECONDS",
                                 help="seconds between completed scans (default: 900)")
    add_thresholds(commands.add_parser("demo", help="run the bundled example with an in-memory database"))
    history = commands.add_parser("history", help="show previously recorded alerts")
    history.add_argument("--limit", type=positive_integer, default=20, help="number of alerts to display")
    return parser.parse_args()


def collect(sources: list[str]) -> tuple[list[Offer], int, int, list[str]]:
    offers = []
    entries = loaded = 0
    errors = []
    for source in sources:
        try:
            found, total = read_feed(source)
        except (OSError, ValueError, ElementTree.ParseError, http.client.HTTPException) as error:
            errors.append(f"{source} ({error})")
        else:
            entries += total
            loaded += 1
            offers.extend(found)
    return offers, entries, loaded, errors


def print_deal(deal: dict, *, show_evidence: bool = True) -> None:
    notes = " · ".join(value for value in (
        deal["retailer"], deal["condition"].replace("_", " ").title(), deal.get("recorded_at")
    ) if value)
    print(f"  {deal['product']} ({notes})")
    print(f"    {money(deal['price_cents'])} offered · {money(deal['reference_cents'])} "
          f"{BASIS[deal['basis']]} · {money(deal['savings_cents'])} less ({deal['savings_percent']:g}%)")
    print(f"    {deal['url']}")
    if show_evidence:
        print(f"    Sources  {', '.join(deal['evidence'])}")


def output_report(report: Report, as_json: bool) -> None:
    if as_json:
        print(json.dumps(asdict(report), ensure_ascii=False), flush=True)
        return
    for error in report.feed_errors:
        print(f"Feed error — {error}", file=sys.stderr)
    print(f"{report.entries} feed entries · {report.offers} priced offers · "
          f"{report.reference_matches} matched to reference prices · {len(report.alerts)} new alerts")
    if report.already_alerted:
        print(f"{report.already_alerted} previously alerted at the same price.")
    for deal in report.alerts:
        print_deal(asdict(deal))
    if report.advertised_comparisons:
        print("\nAdvertised comparisons (unverified)")
        for deal in report.advertised_comparisons:
            print_deal(asdict(deal), show_evidence=False)
    sys.stdout.flush()


def run(args: argparse.Namespace) -> int:
    if args.command == "history":
        if not args.db.expanduser().exists():
            rows = []
        else:
            with closing(open_store(str(args.db.expanduser()))) as db:
                rows = recent_alerts(db, args.limit)
        if args.json:
            print(json.dumps(rows, ensure_ascii=False))
        elif rows:
            for row in rows:
                print_deal(row)
        else:
            print("No alerts recorded yet.")
        return 0

    if args.command == "demo":
        sources = [str(ROOT / "demo" / "offers.xml")]
        catalog_path = ROOT / "demo" / "catalog.csv"
        db_path = ":memory:"
    else:
        sources = args.feed or [DEFAULT_FEED]
        default_catalog = ROOT / "catalog.csv"
        catalog_path = args.catalog.expanduser() if args.catalog else None
        if catalog_path is None and default_catalog.is_file():
            catalog_path = default_catalog
        db_path = str(args.db.expanduser())

    catalog = Catalog(catalog_path)
    with closing(open_store(db_path)) as db:
        while True:
            offers, entries, loaded, errors = collect(sources)
            report = evaluate(db, offers, entries, catalog, args.min_savings, args.min_percent)
            report.feed_errors = errors
            output_report(report, args.json)
            if args.command != "watch":
                return 0 if loaded else 1
            time.sleep(args.interval)


def main() -> None:
    try:
        status = run(parse_args())
    except KeyboardInterrupt:
        status = 130
    except (OSError, ValueError, sqlite3.Error) as error:
        print(f"Deal Finder error — {error}", file=sys.stderr)
        status = 1
    raise SystemExit(status)


if __name__ == "__main__":
    main()

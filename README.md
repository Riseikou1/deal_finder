# Deal Finder

Deal Finder scans RSS or Atom feeds, identifies offers with a clear USD price, and ranks new opportunities by estimated savings. It records alerts and price observations in SQLite. The project runs on Python 3.10 or newer with the standard library.

## Run it

From this folder:

```bash
python3 -m deal_finder demo
python3 -m deal_finder scan
python3 -m deal_finder history
```

The offline demo uses fictional products and prices. It returns two alerts and one advertised comparison, and it can be rerun with the same results. The live scan defaults to the public [DealNews Most Recent Deals feed](https://www.dealnews.com/pages/rss.html).

Use your own feeds or leave a scan running in your terminal:

```bash
python3 -m deal_finder scan --feed /path/to/offers.xml --catalog /path/to/prices.csv
python3 -m deal_finder watch --interval 900 --min-savings 40 --min-percent 15
python3 -m deal_finder --json scan
```

Repeat `--feed` to supply several feed URLs or XML files in the same scan. Both thresholds apply. Defaults are $50 and 10%. Alerts appear in the terminal and are saved once per listing URL and price. A lower offer at the same URL can alert again. The default database is `.deal-finder.sqlite3` in this project. Pass `--db /path/to/file.sqlite3` before the subcommand to use another file. Press Ctrl+C to stop a watch. Global `--json` prints one JSON record per scan, with money represented as integer cents.

## How it estimates value

The live scanner prefers structured offer prices when present and checks them against the listing title. It skips expired listings when the feed supplies an expiry, and skips ambiguous prices such as “$50 off” or “from $50.” Links go back to the source listing for availability, shipping, and coupon terms.

1. **Reference catalog.** Add `catalog.csv` beside this README or pass `--catalog`. Each row has `product,price_usd,source,condition`. Enter the product title without the offer price and use one row per comparable seller. The median of matching prices is the estimate. `condition` defaults to `new` and also supports `refurbished`, `open_box`, and `used`.

   ```csv
   product,price_usd,source,condition
   Example 27-inch QHD Monitor X27,249.99,Retailer A,new
   Example 27-inch QHD Monitor X27,259.99,Retailer B,new
   ```

2. **Past listings.** When there is no catalog match, Deal Finder looks for the same normalized product name and condition. It uses the median of at least three distinct earlier listings across at least two dates in the past 90 days. A new installation starts with no price history, so a catalog is the quickest way to get reference-backed alerts for products you follow.
3. **Advertised comparisons.** Claims such as “down from $299” appear separately if they meet the savings thresholds. They are unverified and do not trigger alerts or count as historical reference prices.

Matching is intentionally exact after punctuation and capitalization are normalized. Different capacities, bundles, and model variants need their own references. The app estimates against the prices it can retrieve for a product, so its coverage depends on the catalog and the feeds you scan.

## Course design

Weeks 6 and 7 use product prices to train and evaluate price predictors. Week 8 adds a feed scanner, retrieval of comparable products for pricing, savings-based ranking, alerts, and persistent memory. This version keeps that workflow with a local comparable-price lookup and a median baseline. It runs without API keys, model weights, a cloud GPU, or a vector database.
# deal_finder

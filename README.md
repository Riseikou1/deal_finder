# Deal Finder

Deal Finder helps you compare products from U.S. retailers. Describe what you need in plain language and get a shortlist with prices, direct store links, and a reason each pick fits.

![Olive green headphones on a stone display stand](deal_finder/static/media/headphones.webp)

## What you can do

- **Find my picks** returns up to six products ranked by how well they fit your request. Include a budget or a must-have feature for a more useful shortlist.
- **I’m feeling lucky** finds the lowest-priced qualifying listing the search returns. With an empty search box, it looks for a low-priced everyday item.
- **Compare and save** lets you sort by price, open the original store listing, and bookmark products in your browser. Product photos appear when they can be matched to the same listing.

## Quick start

You’ll need Python 3.10 or newer and an OpenAI API key. The app uses Python’s standard library, so there are no packages to install.

1. Set `OPENAI_API_KEY` in your shell environment or in a `.env` file at the repository root.

   ```dotenv
   OPENAI_API_KEY=your_openai_api_key
   ```

2. Start the app from the repository root.

   ```bash
   python3 -m deal_finder
   ```

3. Open [http://127.0.0.1:8000](http://127.0.0.1:8000) and try *“Wireless headphones under $150 that are comfortable on long flights.”*

Use `--port 8080` to change the local port. Optionally set `OPENAI_MODEL` to a Responses API model that supports web search and structured outputs. The default is `gpt-5.4-mini`.

## Where the listings come from

Deal Finder uses OpenAI web search to check Amazon US and other relevant stores or manufacturers. Depending on the product, results may also come from Walmart, Target, Best Buy, or a brand’s own store. The server checks each listing URL against its search sources and filters results that exceed an explicit dollar limit. [OpenAI web search documentation](https://developers.openai.com/api/docs/guides/tools-web-search)

Prices are in USD before tax and shipping. Open the store link to confirm the current price, stock, and exact model before buying. Search uses live listings without a local catalog or database. Bookmarks are stored in the browser.

## Deploy to Vercel

Import the Git repository using these project settings.

| Setting | Value |
| --- | --- |
| Framework Preset | Python |
| Root Directory | `./` |
| Install Command, Build Command, and Output Directory | Defaults |
| Environment Variables | `OPENAI_API_KEY` for Production and optionally for Preview |

[pyproject.toml](pyproject.toml) declares the Python entry point, and [vercel.json](vercel.json) includes the site’s static files in the deployment. Keep `.env` local and set the same key in Vercel’s project environment. [Vercel Python runtime documentation](https://vercel.com/docs/functions/runtimes/python)

For other hosts, serve `deal_finder.web:application` over HTTPS with a production WSGI server. The server needs `OPENAI_API_KEY` in its environment and outbound HTTPS access to `api.openai.com`.

## Project structure

| Path | Purpose |
| --- | --- |
| [deal_finder/static/](deal_finder/static/) | Shopping interface, About page, and site assets |
| [deal_finder/web.py](deal_finder/web.py) | WSGI application and request routing |
| [deal_finder/recommendations.py](deal_finder/recommendations.py) | Web search, source checks, and product selection |

The frontend sends JSON to `POST /api/recommend` with a `query` and an optional `mode` of `recommended` or `cheapest`. The response contains a `recommendations` array with listing URLs, prices in integer cents, and image URLs when available.

## License

[MIT](LICENSE)

# Deal Finder

Deal Finder is a shopping website. Describe a product, budget, or use case and get a shortlist of products from U.S. stores. Each pick includes a price in USD, a reason it fits, and a link to the listing. You can sort by price and save picks in your browser.

## Run locally

Use Python 3.10 or newer. From the project directory, run:

```bash
python3 -m deal_finder
```

Open [Deal Finder](http://127.0.0.1:8000). Use `--port 8080` to choose a different port.

The server reads `OPENAI_API_KEY` from the environment or the project's existing `.env`. The key stays on the server. You can optionally set `OPENAI_MODEL` to another Responses API model that supports web search and structured outputs. The default is `gpt-5.4-mini`. [OpenAI web search documentation](https://developers.openai.com/api/docs/guides/tools-web-search)

## How search works

The server sends the shopping query to OpenAI's web search tool and returns up to six items. It drops duplicate products, links absent from the tool's sources, and prices outside explicit dollar limits such as “under $150.” Listing prices and availability can change between search and checkout.

Search uses live listings. The application uses no catalog files or database. The browser stores only the products you bookmark.

## Deployment

On Vercel, import the repository with the **Python** framework preset and the repository root (`./`). Leave the install command, build command, and output directory at their defaults. The checked-in configuration points Vercel at the WSGI app and includes its static assets. Add `OPENAI_API_KEY` under **Environment Variables** for Production and for Preview if you want search to work on preview deployments. [Vercel Python runtime](https://vercel.com/docs/functions/runtimes/python)

For other hosts, serve the WSGI entry point `deal_finder.web:application` over HTTPS with a production WSGI server. The server needs `OPENAI_API_KEY` in its environment and outbound HTTPS access to `api.openai.com`.

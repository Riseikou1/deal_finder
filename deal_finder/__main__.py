import argparse
import os
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server

from .web import application


class DevelopmentServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Deal Finder website locally.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=os.environ.get("PORT", "8000"))
    args = parser.parse_args()

    try:
        with make_server(args.host, args.port, application, server_class=DevelopmentServer) as server:
            print(f"Deal Finder is running at http://{args.host}:{server.server_port}", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except OSError as error:
        parser.exit(1, f"Could not start Deal Finder on {args.host}:{args.port}: {error}\n")


if __name__ == "__main__":
    main()

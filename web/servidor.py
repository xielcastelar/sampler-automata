import functools
import http.server
import os
import sys

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class NoCache(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class Server(http.server.ThreadingHTTPServer):
    allow_reuse_address = False


if __name__ == "__main__":
    handler = functools.partial(NoCache, directory=ROOT)
    with Server(("127.0.0.1", PORT), handler) as server:
        print(f"Sampler Autómata web: http://127.0.0.1:{PORT}/web/app/  (Ctrl+C para cerrar)", flush=True)
        server.serve_forever()

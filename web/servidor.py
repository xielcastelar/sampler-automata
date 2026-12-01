"""Servidor local para probar la versión web: sirve la carpeta del proyecto en
http://127.0.0.1:8765/web/app/ y le pide al navegador que no guarde copias, así
cada recarga trae los archivos recién cambiados.

    python web/servidor.py          (puerto 8765)
    python web/servidor.py 8766     (otro puerto, si ese está ocupado)
"""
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
    allow_reuse_address = False      # en Windows, con True dos servidores comparten el puerto sin avisar


if __name__ == "__main__":
    handler = functools.partial(NoCache, directory=ROOT)
    with Server(("127.0.0.1", PORT), handler) as server:
        print(f"Sampler Autómata web: http://127.0.0.1:{PORT}/web/app/  (Ctrl+C para cerrar)", flush=True)
        server.serve_forever()

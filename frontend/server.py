"""
Servidor estático para el Frontend desacoplado de BuildCorp Rental (Puerto 5500).
Soporta rutas limpias sin extensión .html (ej: /catalogo, /dashboard, /detalle?id=1)
tanto en desarrollo local como en AWS EC2.
"""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, urlunparse
import os

FRONTEND_DIR = Path(__file__).resolve().parent


class CleanURLHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND_DIR), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        req_path = parsed.path

        if req_path == '/':
            self.send_response(302)
            self.send_header('Location', '/catalogo')
            self.end_headers()
            return
        elif '.' not in os.path.basename(req_path.rstrip('/')):
            clean = req_path.rstrip('/')
            if clean == '/contratos':
                candidate = FRONTEND_DIR / 'contratos_admin.html'
                target_name = '/contratos_admin.html'
            else:
                candidate = FRONTEND_DIR / f"{clean.lstrip('/')}.html"
                target_name = f"{clean}.html"

            if candidate.is_file():
                new_path = target_name
            else:
                new_path = req_path
        else:
            new_path = req_path

        self.path = urlunparse(('', '', new_path, '', parsed.query, ''))
        super().do_GET()


def run_server(port: int = 5500):
    server_address = ('0.0.0.0', port)
    httpd = ThreadingHTTPServer(server_address, CleanURLHandler)
    print(f"Frontend BuildCorp sirviendo en http://0.0.0.0:{port} (rutas limpias activas)")
    httpd.serve_forever()


if __name__ == '__main__':
    run_server(5500)

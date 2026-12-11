#!/usr/bin/env python3
"""Previsualización local de Just Relax and Write.

Construye la web con `build_site.py`, cuenta los errores y avisos con los
mismos mensajes que la Pull Request y sirve `docs/` en http://localhost:8000/
(o en el siguiente puerto libre). Cada vez que la web pide `data.json` se
reconstruye, así que basta con recargar la página para ver los cambios.
"""

from __future__ import annotations

import argparse
import errno
import functools
import io
import socket
import sys
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TextIO

import messages
from build_site import BuildResult, build_site

DEFAULT_PORT = 8000
PORT_TRIES = 20


def build_and_report(root: Path, out: TextIO) -> BuildResult:
    """Construye la web e imprime sus problemas en tuteo."""
    result = build_site(root)
    for issue in result.errors:
        print(messages.linea(issue, "error"), file=out)
    for issue in result.warnings:
        print(messages.linea(issue, "warning"), file=out)
    print(messages.recuento(len(result.errors), len(result.warnings)), file=out)
    return result


class _PreviewServer(ThreadingHTTPServer):
    # Sin SO_REUSEADDR: en macOS dejaría escuchar en un puerto ya ocupado por
    # otro servidor, y así un puerto ocupado se detecta y se prueba el siguiente.
    allow_reuse_address = False
    daemon_threads = True


def _handler(root: Path, out: TextIO):
    lock = threading.Lock()
    last: list[tuple] = []

    class Handler(SimpleHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 (nombre impuesto por http.server)
            if self.path.split("?")[0].endswith("/data.json"):
                with lock:
                    result = build_site(root)
                    current = [(i.path, i.code, i.line, i.message) for i in result.errors + result.warnings]
                    if last and current != last[0]:
                        print("\nCambios detectados:", file=out)
                        build_and_report(root, out)
                    last[:] = [current]
            super().do_GET()

        def end_headers(self) -> None:
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, format: str, *args: object) -> None:
            pass

    return functools.partial(Handler, directory=str(root / "docs"))


def create_server(
    root: Path,
    *,
    host: str = "127.0.0.1",
    port: int = DEFAULT_PORT,
    out: TextIO = sys.stdout,
) -> ThreadingHTTPServer:
    """Servidor de `docs/` en el primer puerto libre desde `port`."""
    handler = _handler(root, out)
    last_error: OSError | None = None
    for candidate in [port] if port == 0 else range(port, port + PORT_TRIES):
        try:
            return _PreviewServer((host, candidate), handler)
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
            last_error = exc
    raise SystemExit(f"No hay ningún puerto libre entre {port} y {port + PORT_TRIES - 1}.") from last_error


def lan_address() -> str | None:
    """IP del equipo en la red local (no envía ningún paquete)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))
            return probe.getsockname()[0]
        except OSError:
            return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Construye la web y la sirve en local para previsualizarla."
    )
    parser.add_argument(
        "--sin-navegador",
        action="store_true",
        help="No abre el navegador al arrancar.",
    )
    parser.add_argument(
        "--movil",
        action="store_true",
        help="Escucha en la red local para abrir la web desde el móvil.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Directorio raíz del repositorio.",
    )
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(line_buffering=True)

    build_and_report(args.root, sys.stdout)
    server = create_server(args.root, host="0.0.0.0" if args.movil else "127.0.0.1")
    port = server.server_address[1]
    url = f"http://localhost:{port}/"
    print(f"\nPrevisualización en {url}")
    if args.movil:
        ip = lan_address()
        if ip:
            print(f"Desde el móvil (misma red wifi): http://{ip}:{port}/")
        else:
            print("No he encontrado la IP de este equipo en la red local.")
    print("Recarga la página para ver tus cambios. Pulsa Ctrl+C para parar.")
    if not args.sin_navegador:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nHasta la próxima.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

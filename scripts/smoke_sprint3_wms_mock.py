from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.parse import parse_qs, urlparse

import cv2
import numpy as np
from app.core.reference.types import ReferenceRenderError
from app.core.reference.wms import WMSGetMapRenderer
from app.domain.geometry import Bounds


class MockWMSHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        layers = query.get("LAYERS", [""])[0]

        if layers == "missing":
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"not found")
            return

        if layers == "invalid-content":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"not an image")
            return

        width = int(query.get("WIDTH", ["64"])[0])
        height = int(query.get("HEIGHT", ["64"])[0])

        image = np.zeros((height, width, 3), dtype=np.uint8)
        image[:, :, 0] = 30
        image[:, :, 1] = np.linspace(0, 255, width, dtype=np.uint8)
        image[:, :, 2] = np.linspace(0, 255, height, dtype=np.uint8).reshape(height, 1)

        success, encoded = cv2.imencode(".png", image)
        if not success:
            self.send_response(500)
            self.end_headers()
            return

        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.end_headers()
        self.wfile.write(encoded.tobytes())

    def log_message(self, format: str, *args: object) -> None:
        return


def start_server() -> tuple[HTTPServer, Thread]:
    server = HTTPServer(("127.0.0.1", 0), MockWMSHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def main() -> None:
    server, thread = start_server()
    del thread

    try:
        port = server.server_address[1]
        base_url = f"http://127.0.0.1:{port}/wms"

        bounds = Bounds(
            minx=-44.0,
            miny=-23.0,
            maxx=-43.0,
            maxy=-22.0,
            crs="EPSG:4326",
        )

        renderer = WMSGetMapRenderer(
            base_url=base_url,
            layers="ok",
            timeout_seconds=2.0,
            retries=1,
            max_pixels=20_000,
        )
        rendered = renderer.render(bounds, width=96, height=96)

        print("valid shape:", rendered.image.shape)
        print("source type:", rendered.source_type)
        print("crs:", rendered.crs)
        print("pixel size:", rendered.pixel_size_x, rendered.pixel_size_y)

        try:
            WMSGetMapRenderer(base_url=base_url, layers="missing").render(
                bounds,
                width=64,
                height=64,
            )
        except ReferenceRenderError as exc:
            print("404 handled:", str(exc))

        try:
            WMSGetMapRenderer(base_url=base_url, layers="invalid-content").render(
                bounds,
                width=64,
                height=64,
            )
        except ReferenceRenderError as exc:
            print("invalid content-type handled:", str(exc))

        try:
            WMSGetMapRenderer(
                base_url=base_url,
                layers="ok",
                max_pixels=100,
            ).render(bounds, width=64, height=64)
        except ReferenceRenderError as exc:
            print("pixel limit handled:", str(exc))

    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
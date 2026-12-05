"""HTTP server exposing the elevator over a small JSON API.

It also serves the JavaScript visualization from the ``web`` directory and
runs a background loop that advances the simulation every ``tick_seconds``.

Run with::

    python -m elevator.server [--host 127.0.0.1] [--port 8000] [--tick 1.0]
"""

from __future__ import annotations

import argparse
import json
import os
import threading
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .controller import DEFAULT_DOOR_OPEN_TICKS
from .group import ElevatorGroup

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
MAX_BODY_BYTES = 4096


class ElevatorService:
    """Thread-safe wrapper around :class:`Elevator` with a tick loop."""

    def __init__(
        self,
        tick_seconds: float = 1.0,
        door_open_ticks: int = DEFAULT_DOOR_OPEN_TICKS,
    ) -> None:
        self.tick_seconds = tick_seconds
        self.door_open_ticks = door_open_ticks
        self.group = ElevatorGroup(door_open_ticks)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # -- lifecycle ------------------------------------------------------ #
    def start(self) -> None:
        if self.tick_seconds <= 0 or self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
            self._thread = None

    def _run(self) -> None:
        while not self._stop.wait(self.tick_seconds):
            self.tick()

    # -- operations ----------------------------------------------------- #
    def state(self) -> dict:
        with self._lock:
            data = self.group.state()
        data["tick_seconds"] = self.tick_seconds
        return data

    def tick(self) -> None:
        with self._lock:
            self.group.tick()

    def reset(self) -> None:
        with self._lock:
            self.group = ElevatorGroup(self.door_open_ticks)

    def call(self, method: str, *args, car: int = 0) -> bool:
        with self._lock:
            if type(car) is not int or car not in (0, 1):
                raise ValueError("car must be 0 or 1")
            if method == "hall_call":
                result = self.group.hall_call(*args)
            elif method in ("emergency_stop", "reset_emergency"):
                result = getattr(self.group, method)(car)
            else:
                result = getattr(self.group.cars[car], method)(*args)
        return True if result is None else bool(result)


class ElevatorRequestHandler(SimpleHTTPRequestHandler):
    service: ElevatorService

    def __init__(self, *args, service: ElevatorService, **kwargs) -> None:
        self.service = service
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        if os.environ.get("ELEVATOR_VERBOSE"):
            super().log_message(format, *args)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    # -- helpers -------------------------------------------------------- #
    def _send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("Invalid Content-Length") from None
        if length < 0 or length > MAX_BODY_BYTES:
            raise ValueError("Request body too large")
        if length == 0:
            return {}
        try:
            data = json.loads(self.rfile.read(length))
        except json.JSONDecodeError:
            raise ValueError("Request body must be valid JSON") from None
        if not isinstance(data, dict):
            raise ValueError("Request body must be a JSON object")
        return data

    # -- routes --------------------------------------------------------- #
    def do_GET(self) -> None:  # noqa: N802
        if self.path.split("?", 1)[0] == "/api/state":
            self._send_json(self.service.state())
            return
        if self.path.startswith("/api/"):
            self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
            return
        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        service = self.service
        try:
            body = self._read_json()
            car = body.get("car", 0)
            if path == "/api/car-call":
                accepted = service.call("car_call", body.get("floor"), car=car)
            elif path == "/api/hall-call":
                accepted = service.call(
                    "hall_call", body.get("floor"), body.get("direction")
                )
            elif path == "/api/door/open":
                accepted = service.call("open_door", car=car)
            elif path == "/api/door/close":
                accepted = service.call("close_door", car=car)
            elif path == "/api/emergency-stop":
                accepted = service.call("emergency_stop", car=car)
            elif path == "/api/emergency-reset":
                accepted = service.call("reset_emergency", car=car)
            elif path == "/api/tick":
                service.tick()
                accepted = True
            elif path == "/api/reset":
                service.reset()
                accepted = True
            else:
                self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
                return
        except ValueError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        self._send_json({"accepted": accepted, "state": service.state()})


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    tick_seconds: float = 1.0,
    door_open_ticks: int = DEFAULT_DOOR_OPEN_TICKS,
) -> tuple[ThreadingHTTPServer, ElevatorService]:
    service = ElevatorService(tick_seconds, door_open_ticks)
    handler = partial(ElevatorRequestHandler, service=service)
    server = ThreadingHTTPServer((host, port), handler)
    return server, service


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Mock elevator server")
    parser.add_argument(
        "--host", default=os.environ.get("ELEVATOR_HOST", "127.0.0.1")
    )
    parser.add_argument(
        "--port", type=int, default=int(os.environ.get("ELEVATOR_PORT", 8000))
    )
    parser.add_argument(
        "--tick",
        type=float,
        default=float(os.environ.get("ELEVATOR_TICK_SECONDS", 1.0)),
        help="Seconds per simulation step (0 disables the automatic loop)",
    )
    parser.add_argument(
        "--door-ticks",
        type=int,
        default=int(
            os.environ.get("ELEVATOR_DOOR_TICKS", DEFAULT_DOOR_OPEN_TICKS)
        ),
        help="Number of steps the doors stay open",
    )
    args = parser.parse_args(argv)

    server, service = create_server(
        args.host, args.port, args.tick, args.door_ticks
    )
    service.start()
    print(f"Elevator running on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        service.stop()
        server.server_close()


if __name__ == "__main__":
    main()

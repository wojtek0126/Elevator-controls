import json
import threading
import urllib.error
import urllib.request

import pytest

from elevator.server import ElevatorService, create_server


@pytest.fixture
def server():
    # tick_seconds=0 disables the background loop so tests are deterministic.
    httpd, service = create_server(port=0, tick_seconds=0, door_open_ticks=2)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address[:2]
    yield f"http://{host}:{port}", service
    httpd.shutdown()
    httpd.server_close()


def request(url, method="GET", body=None, raw=None):
    data = raw if raw is not None else (
        json.dumps(body).encode() if body is not None else None
    )
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as err:
        return err.code, err.read(), err.headers


def post(base, path, body=None):
    status, payload, _ = request(base + path, "POST", body or {})
    return status, json.loads(payload)


def test_get_state(server):
    base, _ = server
    status, payload, headers = request(base + "/api/state")
    assert status == 200
    assert headers["Content-Type"] == "application/json"
    state = json.loads(payload)
    assert state["current_floor"] == 1
    assert state["tick_seconds"] == 0
    assert [f["label"] for f in state["floors"]][0] == "B"


def test_serves_visualization(server):
    base, _ = server
    status, payload, _ = request(base + "/")
    assert status == 200
    assert b"Mock Elevator" in payload
    status, payload, _ = request(base + "/app.js")
    assert status == 200


def test_car_call_and_tick(server):
    base, _ = server
    status, data = post(base, "/api/car-call", {"floor": 3})
    assert status == 200
    assert data["accepted"] is True
    assert data["state"]["car_calls"] == [3]
    post(base, "/api/tick")
    status, data = post(base, "/api/tick")
    assert data["state"]["current_floor"] == 3
    status, data = post(base, "/api/tick")
    assert data["state"]["door"] == "open"
    assert data["state"]["car_calls"] == []


def test_hall_call(server):
    base, _ = server
    status, data = post(
        base, "/api/hall-call", {"floor": 0, "direction": "up"}
    )
    assert status == 200
    assert data["state"]["hall_calls"] == {"up": [0], "down": []}


@pytest.mark.parametrize(
    "path,body",
    [
        ("/api/car-call", {"floor": 42}),
        ("/api/car-call", {}),
        ("/api/car-call", {"floor": "3"}),
        ("/api/hall-call", {"floor": 10, "direction": "up"}),
        ("/api/hall-call", {"floor": 3}),
    ],
)
def test_invalid_requests_return_400(server, path, body):
    base, _ = server
    status, data = post(base, path, body)
    assert status == 400
    assert "error" in data


@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]"])
def test_malformed_body_returns_400(server, raw):
    base, _ = server
    status, payload, _ = request(base + "/api/car-call", "POST", raw=raw)
    assert status == 400


def test_body_too_large_returns_400(server):
    base, _ = server
    raw = json.dumps({"floor": 1, "pad": "x" * 5000}).encode()
    status, _, _ = request(base + "/api/car-call", "POST", raw=raw)
    assert status == 400


def test_unknown_routes_return_404(server):
    base, _ = server
    status, _ = post(base, "/api/unknown")
    assert status == 404
    status, _, _ = request(base + "/api/unknown")
    assert status == 404


def test_door_buttons(server):
    base, _ = server
    status, data = post(base, "/api/door/open")
    assert data["accepted"] is True
    assert data["state"]["door"] == "open"
    status, data = post(base, "/api/door/close")
    assert data["accepted"] is True
    assert data["state"]["door"] == "closed"
    status, data = post(base, "/api/door/close")
    assert data["accepted"] is False


def test_emergency_stop_and_reset(server):
    base, _ = server
    post(base, "/api/car-call", {"floor": 5})
    status, data = post(base, "/api/emergency-stop")
    assert data["state"]["emergency"] is True
    assert data["state"]["car_calls"] == []
    assert data["state"]["door"] == "closed"
    status, data = post(base, "/api/tick")
    assert data["state"]["door"] == "closed"
    status, data = post(base, "/api/car-call", {"floor": 5})
    assert data["accepted"] is False
    status, data = post(base, "/api/door/open")
    assert data["accepted"] is True
    assert data["state"]["door"] == "open"
    status, data = post(base, "/api/door/close")
    assert data["accepted"] is False
    assert data["state"]["door"] == "open"
    status, data = post(base, "/api/emergency-reset")
    assert data["state"]["emergency"] is False


def test_reset(server):
    base, _ = server
    post(base, "/api/car-call", {"floor": 5})
    post(base, "/api/tick")
    status, data = post(base, "/api/reset")
    assert data["state"]["current_floor"] == 1
    assert data["state"]["car_calls"] == []


def test_second_car_and_hall_call_reassignment(server):
    base, _ = server
    _, data = post(base, "/api/car-call", {"floor": 10, "car": 0})
    assert data["state"]["elevators"][1]["car_calls"] == []
    _, data = post(base, "/api/hall-call", {"floor": 3, "direction": "up"})
    assert data["state"]["elevators"][1]["hall_calls"]["up"] == [3]
    _, data = post(base, "/api/emergency-stop", {"car": 1})
    assert data["state"]["elevators"][0]["hall_calls"]["up"] == [3]
    assert data["state"]["elevators"][1]["emergency"] is True
    assert post(base, "/api/car-call", {"floor": 2, "car": 2})[0] == 400


def test_service_background_loop_moves_car():
    service = ElevatorService(tick_seconds=0.01, door_open_ticks=1)
    service.start()
    try:
        service.call("car_call", 4)
        for _ in range(200):
            if service.state()["current_floor"] == 4:
                break
            threading.Event().wait(0.01)
        assert service.state()["current_floor"] == 4
    finally:
        service.stop()

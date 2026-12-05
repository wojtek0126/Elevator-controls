# Elevator-controls
Elevator controls with engine in Python

Two mock elevators with a browser-based simulation and a Python control engine.
Pressing buttons on the control panel moves the car in the shaft.
The [GitHub Pages demo](https://wojtek0126.github.io/Elevator-controls/)
runs independently in each browser tab; refreshing resets its state.

## Building

* One basement level **B** and ten floors **1 – 10** (11 stops in total).
* Both cars start parked at floor **1** (lobby) with doors closed.
* Every floor has landing (hall) buttons ▲ and ▼ (no ▲ on floor 10 and no
  ▼ in the basement).
* Each car panel has destination buttons for every floor, door open ◀|▶,
  door close ▶|◀ and an emergency **STOP** button.

## Control principles

Both controllers (`elevator/controller.py` and `web/controller.js`) use the standard *directional
collective* (SCAN, "elevator algorithm") strategy:

Hall buttons are shared. The dispatcher prefers nearby cars travelling towards
the call in its requested direction, accounting for existing requests. A call
assigned to a stopped car is reassigned; if both cars are stopped it remains
pending until one is released. Each car's destination and door controls and
emergency stop operate independently.

1. The car keeps travelling in its current direction while there are calls
   ahead of it, then reverses.
2. On the way it stops for car (destination) calls and for hall calls in the
   same direction; hall calls in the opposite direction are answered on the
   way back (or at the reversal point).
3. When nothing is pending the car stays idle with doors closed.
4. The car never moves with open doors. Doors dwell open for a fixed time;
   the door-open button (or pressing the current floor) extends it and the
   door-close button closes them immediately.
5. Emergency stop halts the car, cancels all calls and ignores new ones.
   The door does not open automatically; the door-open button remains available.
   Once opened, doors stay open until the stop is released. Door-close and call
   buttons remain inactive. Press
   **RELEASE STOP** to restore normal operation; cancelled calls must be entered
   again.

The simulation is discrete: each tick the car travels one floor, opens its
doors, counts down the dwell time, or closes the doors.

## Running

Requires Python 3.10+ (standard library only).

```bash
python -m elevator.server            # http://127.0.0.1:8000
python -m elevator.server --tick 0.5 --door-ticks 4 --port 8080
```

The default page runs the browser simulation. To use the Python server's shared
simulation and its tick and door settings instead, open
`http://127.0.0.1:8000/?backend=python`. The Python HTTP API remains available
regardless of which page mode is selected.

GitHub Pages deploys a copy of `web` with content-versioned asset URLs using
`.github/workflows/pages.yml`; it does not run the Python API.

### HTTP API

| Method | Path                   | Body / notes                      |
| ------ | ---------------------- | --------------------------------- |
| GET    | `/api/state`           |                                   |
| POST   | `/api/car-call`        | `{"floor": 5}`                    |
| POST   | `/api/hall-call`       | `{"floor": 0, "direction": "up"}` |
| POST   | `/api/door/open`       |                                   |
| POST   | `/api/door/close`      |                                   |
| POST   | `/api/emergency-stop`  |                                   |
| POST   | `/api/emergency-reset` |                                   |
| POST   | `/api/tick`            | advance one step manually         |
| POST   | `/api/reset`           | restore the initial state         |

Floors are numbered `0` (basement, label `B`) to `10`.
Car-specific POST requests accept `"car": 0` (A, the default) or `"car": 1`
(B). The state contains an `elevators` array and shared `hall_calls`; the
original top-level car fields continue to describe elevator A.

## Tests

Unit / API tests (pytest):

```bash
pip install -r requirements-dev.txt
python -m pytest
node --test tests/browser-controller.test.cjs
```

End-to-end tests (Cypress):

```bash
npm install
npm run test:e2e   # starts the server on :8000 and runs Cypress headless
# or, with the server already running (npm run start:e2e):
npm run cy:open
```

Both suites run in GitHub Actions (`.github/workflows/tests.yml`).

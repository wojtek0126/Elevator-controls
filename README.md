# Elevator-controls
Elevator controls with engine in Python

Mock elevator with the control engine written in Python and a JavaScript
visualization in the browser. Pressing buttons on the control panel moves
the car in the shaft.

## Building

* One basement level **B** and ten floors **1 – 10** (11 stops in total).
* The car starts parked at floor **1** (lobby) with doors closed.
* Every floor has landing (hall) buttons ▲ and ▼ (no ▲ on floor 10 and no
  ▼ in the basement).
* The car panel has destination buttons for every floor, door open ◀|▶,
  door close ▶|◀, an emergency **STOP** and a **Reset** button.

## Control principles

The controller (`elevator/controller.py`) uses the standard *directional
collective* (SCAN, "elevator algorithm") strategy:

1. The car keeps travelling in its current direction while there are calls
   ahead of it, then reverses.
2. On the way it stops for car (destination) calls and for hall calls in the
   same direction; hall calls in the opposite direction are answered on the
   way back (or at the reversal point).
3. When nothing is pending the car stays idle with doors closed.
4. The car never moves with open doors. Doors dwell open for a fixed time;
   the door-open button (or pressing the current floor) extends it and the
   door-close button closes them immediately.
5. Emergency stop halts the car, cancels all calls and ignores new ones
   until reset.

The simulation is discrete: each tick the car travels one floor, opens its
doors, counts down the dwell time, or closes the doors.

## Running

Requires Python 3.10+ (standard library only).

```bash
python -m elevator.server            # http://127.0.0.1:8000
python -m elevator.server --tick 0.5 --door-ticks 4 --port 8080
```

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

## Tests

Unit / API tests (pytest):

```bash
pip install -r requirements-dev.txt
python -m pytest
```

End-to-end tests (Cypress):

```bash
npm install
npm run test:e2e   # starts the server on :8000 and runs Cypress headless
# or, with the server already running (npm run start:e2e):
npm run cy:open
```

Both suites run in GitHub Actions (`.github/workflows/tests.yml`).

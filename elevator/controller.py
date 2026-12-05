"""Elevator control logic.

The building has one basement level (``B``, internal number ``0``) and ten
regular floors (``1`` .. ``10``).

The controller implements the classic *directional collective* control
strategy (also known as the "elevator algorithm" / SCAN):

* The car keeps travelling in its current direction as long as there are
  requests (car calls or hall calls) ahead of it.
* While travelling it stops at floors with a car call and at floors with a
  hall call in the *same* direction of travel.
* Hall calls in the opposite direction are only answered when the car
  reverses, i.e. at the furthest request in the current direction.
* When no requests remain the car becomes idle and parks with doors closed.
* The car never moves while the doors are open; doors stay open for a dwell
  time, which can be extended with the "door open" button or cut short with
  the "door close" button.
* The emergency stop halts the car immediately, cancels every pending call
  and ignores new calls until the emergency is reset.

Time is discrete: every call to :meth:`Elevator.tick` advances the
simulation by one step. In one step the car either travels one floor,
opens its doors, counts down the door dwell time, or closes its doors.
"""

from __future__ import annotations

from enum import Enum

BASEMENT = 0
MIN_FLOOR = BASEMENT
MAX_FLOOR = 10
LOBBY = 1
DEFAULT_DOOR_OPEN_TICKS = 3


class Direction(str, Enum):
    UP = "up"
    DOWN = "down"
    IDLE = "idle"


class DoorState(str, Enum):
    OPEN = "open"
    CLOSED = "closed"


def floor_label(floor: int) -> str:
    """Return the label shown on the panel for ``floor``."""
    return "B" if floor == BASEMENT else str(floor)


class Elevator:
    def __init__(
        self,
        min_floor: int = MIN_FLOOR,
        max_floor: int = MAX_FLOOR,
        start_floor: int = LOBBY,
        door_open_ticks: int = DEFAULT_DOOR_OPEN_TICKS,
    ) -> None:
        if min_floor >= max_floor:
            raise ValueError("min_floor must be lower than max_floor")
        if not min_floor <= start_floor <= max_floor:
            raise ValueError("start_floor out of range")
        if door_open_ticks < 1:
            raise ValueError("door_open_ticks must be at least 1")
        self.min_floor = min_floor
        self.max_floor = max_floor
        self.door_open_ticks = door_open_ticks
        self.current_floor = start_floor
        self.direction = Direction.IDLE
        self.door = DoorState.CLOSED
        self.moving = False
        self.emergency = False
        self.car_calls: set[int] = set()
        self.hall_calls: dict[Direction, set[int]] = {
            Direction.UP: set(),
            Direction.DOWN: set(),
        }
        self._door_timer = 0

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    @property
    def floors(self) -> list[int]:
        return list(range(self.min_floor, self.max_floor + 1))

    def _validate_floor(self, floor: int) -> None:
        if isinstance(floor, bool) or not isinstance(floor, int):
            raise ValueError(f"Floor must be an integer, got {floor!r}")
        if not self.min_floor <= floor <= self.max_floor:
            raise ValueError(
                f"Floor {floor} out of range "
                f"[{self.min_floor}, {self.max_floor}]"
            )

    def _all_requests(self) -> set[int]:
        return (
            self.car_calls
            | self.hall_calls[Direction.UP]
            | self.hall_calls[Direction.DOWN]
        )

    def has_requests(self) -> bool:
        return bool(self._all_requests())

    def _has_requests_above(self) -> bool:
        return any(f > self.current_floor for f in self._all_requests())

    def _has_requests_below(self) -> bool:
        return any(f < self.current_floor for f in self._all_requests())

    def _open_door(self) -> None:
        self.door = DoorState.OPEN
        self.moving = False
        self._door_timer = self.door_open_ticks

    def _close_door(self) -> None:
        self.door = DoorState.CLOSED
        self._door_timer = 0
        if not self.has_requests():
            self.direction = Direction.IDLE

    @property
    def is_stopped_with_door_open(self) -> bool:
        return self.door == DoorState.OPEN and not self.moving

    # ------------------------------------------------------------------ #
    # Panel inputs
    # ------------------------------------------------------------------ #
    def car_call(self, floor: int) -> bool:
        """Press a destination button inside the car.

        Returns ``True`` when the call was accepted.
        """
        self._validate_floor(floor)
        if self.emergency:
            return False
        if floor == self.current_floor and self.is_stopped_with_door_open:
            # Pressing the button of the current floor re-opens the doors.
            self._door_timer = self.door_open_ticks
            return True
        self.car_calls.add(floor)
        return True

    def hall_call(self, floor: int, direction: Direction | str) -> bool:
        """Press an up/down landing button on ``floor``.

        Returns ``True`` when the call was accepted.
        """
        self._validate_floor(floor)
        try:
            direction = Direction(direction)
        except ValueError:
            raise ValueError(f"Invalid direction {direction!r}") from None
        if direction == Direction.IDLE:
            raise ValueError("Hall call direction must be 'up' or 'down'")
        if direction == Direction.UP and floor == self.max_floor:
            raise ValueError("No 'up' button on the top floor")
        if direction == Direction.DOWN and floor == self.min_floor:
            raise ValueError("No 'down' button on the bottom floor")
        if self.emergency:
            return False
        if (
            floor == self.current_floor
            and self.is_stopped_with_door_open
            and self.direction in (Direction.IDLE, direction)
        ):
            self.direction = direction
            self._door_timer = self.door_open_ticks
            return True
        self.hall_calls[direction].add(floor)
        return True

    def open_door(self) -> bool:
        """Door-open button. Only works while the car is stopped."""
        if self.emergency or self.moving:
            return False
        self._open_door()
        return True

    def close_door(self) -> bool:
        """Door-close button. Closes the doors immediately."""
        if self.emergency or self.door != DoorState.OPEN:
            return False
        self._close_door()
        return True

    def emergency_stop(self) -> None:
        """Halt the car and cancel every pending call."""
        self.emergency = True
        self.moving = False
        self.direction = Direction.IDLE
        self.car_calls.clear()
        for calls in self.hall_calls.values():
            calls.clear()

    def reset_emergency(self) -> None:
        self.emergency = False

    # ------------------------------------------------------------------ #
    # Simulation
    # ------------------------------------------------------------------ #
    def _serve_current_floor(self) -> bool:
        """Clear the calls answered at the current floor.

        Returns ``True`` when the car has to stop here.
        """
        floor = self.current_floor
        up_calls = self.hall_calls[Direction.UP]
        down_calls = self.hall_calls[Direction.DOWN]
        stop = False

        if floor in self.car_calls:
            self.car_calls.discard(floor)
            stop = True

        if self.direction == Direction.UP:
            if floor in up_calls:
                up_calls.discard(floor)
                stop = True
            elif floor in down_calls and not self._has_requests_above():
                down_calls.discard(floor)
                self.direction = Direction.DOWN
                stop = True
        elif self.direction == Direction.DOWN:
            if floor in down_calls:
                down_calls.discard(floor)
                stop = True
            elif floor in up_calls and not self._has_requests_below():
                up_calls.discard(floor)
                self.direction = Direction.UP
                stop = True
        else:
            if floor in up_calls:
                up_calls.discard(floor)
                self.direction = Direction.UP
                stop = True
            elif floor in down_calls:
                down_calls.discard(floor)
                self.direction = Direction.DOWN
                stop = True
        return stop

    def _choose_direction(self) -> Direction:
        above = self._has_requests_above()
        below = self._has_requests_below()
        if self.direction == Direction.UP and above:
            return Direction.UP
        if self.direction == Direction.DOWN and below:
            return Direction.DOWN
        if above:
            return Direction.UP
        if below:
            return Direction.DOWN
        return Direction.IDLE

    def tick(self) -> None:
        """Advance the simulation by one step."""
        if self.emergency:
            return

        if self.door == DoorState.OPEN:
            self._door_timer -= 1
            if self._door_timer <= 0:
                self._close_door()
            return

        if self._serve_current_floor():
            self._open_door()
            return

        self.direction = self._choose_direction()
        if self.direction == Direction.IDLE:
            self.moving = False
            return

        self.current_floor += 1 if self.direction == Direction.UP else -1
        self.moving = True

    def is_idle(self) -> bool:
        return (
            not self.has_requests()
            and self.door == DoorState.CLOSED
            and not self.moving
        )

    def run_until_idle(self, max_ticks: int = 1000) -> int:
        """Tick until there is nothing left to do. Returns ticks used."""
        for ticks in range(1, max_ticks + 1):
            self.tick()
            if self.is_idle():
                return ticks
        raise RuntimeError("Elevator did not become idle")

    def state(self) -> dict:
        return {
            "current_floor": self.current_floor,
            "current_label": floor_label(self.current_floor),
            "direction": self.direction.value,
            "door": self.door.value,
            "moving": self.moving,
            "emergency": self.emergency,
            "car_calls": sorted(self.car_calls),
            "hall_calls": {
                "up": sorted(self.hall_calls[Direction.UP]),
                "down": sorted(self.hall_calls[Direction.DOWN]),
            },
            "floors": [
                {"number": f, "label": floor_label(f)} for f in self.floors
            ],
        }

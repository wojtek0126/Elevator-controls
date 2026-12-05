import pytest

from elevator import Direction, DoorState, Elevator, floor_label
from elevator.controller import MAX_FLOOR, MIN_FLOOR


def make(**kwargs):
    kwargs.setdefault("door_open_ticks", 2)
    return Elevator(**kwargs)


def run_and_record_stops(elevator, max_ticks=500):
    """Tick until idle, returning floors where the doors opened."""
    stops = []
    for _ in range(max_ticks):
        was_open = elevator.door == DoorState.OPEN
        elevator.tick()
        if elevator.door == DoorState.OPEN and not was_open:
            stops.append(elevator.current_floor)
        if elevator.is_idle():
            return stops
    raise AssertionError("elevator did not become idle")


# --------------------------------------------------------------------- #
# Building layout
# --------------------------------------------------------------------- #
def test_building_has_basement_and_ten_floors():
    elevator = Elevator()
    assert elevator.floors == list(range(0, 11))
    assert len(elevator.floors) == 11
    labels = [f["label"] for f in elevator.state()["floors"]]
    assert labels == ["B"] + [str(n) for n in range(1, 11)]


def test_floor_label():
    assert floor_label(0) == "B"
    assert floor_label(1) == "1"
    assert floor_label(10) == "10"


def test_initial_state():
    elevator = Elevator()
    assert elevator.current_floor == 1
    assert elevator.direction == Direction.IDLE
    assert elevator.door == DoorState.CLOSED
    assert not elevator.moving
    assert not elevator.emergency
    assert not elevator.has_requests()


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_floor": 5, "max_floor": 5},
        {"start_floor": 11},
        {"start_floor": -1},
        {"door_open_ticks": 0},
    ],
)
def test_invalid_construction(kwargs):
    with pytest.raises(ValueError):
        Elevator(**kwargs)


# --------------------------------------------------------------------- #
# Input validation
# --------------------------------------------------------------------- #
@pytest.mark.parametrize("floor", [-1, 11, 100, "3", None, 2.0, True])
def test_car_call_rejects_invalid_floor(floor):
    with pytest.raises(ValueError):
        Elevator().car_call(floor)


@pytest.mark.parametrize(
    "floor,direction",
    [
        (MAX_FLOOR, "up"),
        (MIN_FLOOR, "down"),
        (5, "idle"),
        (5, "sideways"),
        (5, None),
        (12, "up"),
    ],
)
def test_hall_call_rejects_invalid_input(floor, direction):
    with pytest.raises(ValueError):
        Elevator().hall_call(floor, direction)


def test_hall_call_accepts_string_direction():
    elevator = Elevator()
    assert elevator.hall_call(5, "down")
    assert elevator.hall_calls[Direction.DOWN] == {5}


# --------------------------------------------------------------------- #
# Movement
# --------------------------------------------------------------------- #
def test_moves_one_floor_per_tick_up():
    elevator = make()
    elevator.car_call(4)
    floors = []
    for _ in range(3):
        elevator.tick()
        floors.append(elevator.current_floor)
    assert floors == [2, 3, 4]
    assert elevator.direction == Direction.UP
    assert elevator.moving


def test_arrival_opens_door_and_clears_call():
    elevator = make()
    elevator.car_call(3)
    elevator.tick()
    elevator.tick()
    assert elevator.current_floor == 3
    assert elevator.door == DoorState.CLOSED
    elevator.tick()
    assert elevator.door == DoorState.OPEN
    assert not elevator.moving
    assert 3 not in elevator.car_calls


def test_door_closes_after_dwell_time():
    elevator = make(door_open_ticks=3)
    elevator.car_call(2)
    elevator.tick()  # move to 2
    elevator.tick()  # open
    assert elevator.door == DoorState.OPEN
    elevator.tick()
    elevator.tick()
    assert elevator.door == DoorState.OPEN
    elevator.tick()
    assert elevator.door == DoorState.CLOSED
    assert elevator.direction == Direction.IDLE


def test_travel_to_basement():
    elevator = make(start_floor=10)
    elevator.car_call(0)
    assert run_and_record_stops(elevator) == [0]
    assert elevator.current_floor == 0
    assert elevator.state()["current_label"] == "B"


def test_never_moves_with_door_open():
    elevator = make(door_open_ticks=3)
    elevator.car_call(2)
    elevator.tick()
    elevator.tick()  # door opens at 2
    elevator.car_call(8)
    for _ in range(2):
        elevator.tick()
        assert elevator.door == DoorState.OPEN
        assert elevator.current_floor == 2
    elevator.tick()  # door closes
    assert elevator.current_floor == 2
    assert elevator.door == DoorState.CLOSED
    elevator.tick()
    assert elevator.current_floor == 3


def test_idle_without_requests():
    elevator = make()
    for _ in range(5):
        elevator.tick()
    assert elevator.current_floor == 1
    assert elevator.direction == Direction.IDLE
    assert not elevator.moving


def test_call_at_current_floor_opens_door():
    elevator = make(start_floor=5)
    elevator.car_call(5)
    elevator.tick()
    assert elevator.door == DoorState.OPEN
    assert elevator.current_floor == 5


def test_hall_call_at_current_floor_when_idle_opens_door():
    elevator = make(start_floor=5)
    elevator.hall_call(5, Direction.DOWN)
    elevator.tick()
    assert elevator.door == DoorState.OPEN
    assert elevator.direction == Direction.DOWN
    assert not elevator.hall_calls[Direction.DOWN]


# --------------------------------------------------------------------- #
# Directional collective (SCAN) behaviour
# --------------------------------------------------------------------- #
def test_car_calls_served_in_order_of_travel():
    elevator = make()
    for floor in (7, 3, 5):
        elevator.car_call(floor)
    assert run_and_record_stops(elevator) == [3, 5, 7]


def test_continues_in_direction_before_reversing():
    elevator = make(start_floor=5)
    elevator.car_call(8)
    elevator.tick()  # now at 6 travelling up
    elevator.car_call(2)
    elevator.car_call(9)
    assert run_and_record_stops(elevator) == [8, 9, 2]


def test_stops_for_hall_call_in_same_direction():
    elevator = make()
    elevator.car_call(9)
    elevator.hall_call(5, Direction.UP)
    assert run_and_record_stops(elevator) == [5, 9]


def test_skips_hall_call_in_opposite_direction():
    elevator = make()
    elevator.car_call(9)
    elevator.hall_call(5, Direction.DOWN)
    assert run_and_record_stops(elevator) == [9, 5]


def test_reverses_at_highest_opposite_hall_call():
    elevator = make()
    elevator.hall_call(4, Direction.DOWN)
    elevator.hall_call(8, Direction.DOWN)
    # Car goes up past 4 to the highest down call, then serves 4 on the way
    # down.
    assert run_and_record_stops(elevator) == [8, 4]


def test_reversal_sets_direction_for_waiting_passenger():
    elevator = make()
    elevator.hall_call(6, Direction.DOWN)
    while elevator.door != DoorState.OPEN:
        elevator.tick()
    assert elevator.current_floor == 6
    assert elevator.direction == Direction.DOWN


def test_down_travel_stops_for_down_calls_and_skips_up_calls():
    elevator = make(start_floor=10)
    elevator.car_call(0)
    elevator.hall_call(6, Direction.DOWN)
    elevator.hall_call(4, Direction.UP)
    assert run_and_record_stops(elevator) == [6, 0, 4]


def test_both_hall_calls_on_same_floor_served_separately():
    elevator = make(start_floor=1)
    elevator.hall_call(5, Direction.UP)
    elevator.hall_call(5, Direction.DOWN)
    elevator.car_call(9)
    assert run_and_record_stops(elevator) == [5, 9, 5]


def test_idle_picks_nearest_direction_with_requests():
    elevator = make(start_floor=5)
    elevator.hall_call(2, Direction.UP)
    elevator.tick()
    assert elevator.direction == Direction.DOWN
    assert elevator.current_floor == 4


# --------------------------------------------------------------------- #
# Door buttons
# --------------------------------------------------------------------- #
def test_door_open_button_when_idle():
    elevator = make()
    assert elevator.open_door()
    assert elevator.door == DoorState.OPEN
    elevator.tick()
    elevator.tick()
    assert elevator.door == DoorState.CLOSED


def test_door_open_button_extends_dwell():
    elevator = make(door_open_ticks=2)
    elevator.open_door()
    elevator.tick()
    assert elevator.open_door()
    elevator.tick()
    assert elevator.door == DoorState.OPEN
    elevator.tick()
    assert elevator.door == DoorState.CLOSED


def test_door_open_button_ignored_while_moving():
    elevator = make()
    elevator.car_call(5)
    elevator.tick()
    assert elevator.moving
    assert not elevator.open_door()
    assert elevator.door == DoorState.CLOSED


def test_door_close_button_closes_immediately():
    elevator = make(door_open_ticks=5)
    elevator.open_door()
    assert elevator.close_door()
    assert elevator.door == DoorState.CLOSED


def test_door_close_button_when_closed_is_noop():
    elevator = make()
    assert not elevator.close_door()


def test_door_close_lets_car_depart_sooner():
    elevator = make(door_open_ticks=5)
    elevator.car_call(2)
    elevator.tick()
    elevator.tick()  # doors open at 2
    elevator.car_call(4)
    elevator.close_door()
    elevator.tick()
    assert elevator.current_floor == 3


def test_car_call_for_current_floor_reopens_dwell():
    elevator = make(door_open_ticks=2)
    elevator.open_door()
    elevator.tick()
    assert elevator.car_call(1)
    assert not elevator.car_calls
    elevator.tick()
    assert elevator.door == DoorState.OPEN


def test_hall_call_at_current_floor_with_open_door_extends_dwell():
    elevator = make(door_open_ticks=2)
    elevator.open_door()
    elevator.tick()
    assert elevator.hall_call(1, Direction.UP)
    assert not elevator.hall_calls[Direction.UP]
    assert elevator.direction == Direction.UP
    elevator.tick()
    assert elevator.door == DoorState.OPEN


# --------------------------------------------------------------------- #
# Emergency stop
# --------------------------------------------------------------------- #
def test_emergency_stop_halts_and_clears_calls():
    elevator = make()
    elevator.car_call(8)
    elevator.hall_call(3, Direction.DOWN)
    elevator.tick()
    elevator.tick()
    floor = elevator.current_floor
    elevator.emergency_stop()
    assert elevator.emergency
    assert not elevator.moving
    assert not elevator.has_requests()
    for _ in range(5):
        elevator.tick()
    assert elevator.current_floor == floor


def test_emergency_allows_opening_door_but_rejects_other_controls():
    elevator = make()
    elevator.car_call(5)
    elevator.tick()
    elevator.emergency_stop()
    assert elevator.door == DoorState.CLOSED
    for _ in range(5):
        elevator.tick()
    assert elevator.door == DoorState.CLOSED
    assert not elevator.car_call(5)
    assert not elevator.hall_call(5, Direction.UP)
    assert elevator.open_door()
    assert elevator.door == DoorState.OPEN
    assert not elevator.close_door()
    assert not elevator.has_requests()
    for _ in range(5):
        elevator.tick()
    assert elevator.door == DoorState.OPEN
    elevator.reset_emergency()
    assert elevator.close_door()


def test_emergency_reset_resumes_operation():
    elevator = make()
    elevator.emergency_stop()
    elevator.reset_emergency()
    assert not elevator.emergency
    elevator.car_call(3)
    assert run_and_record_stops(elevator) == [3]


# --------------------------------------------------------------------- #
# Misc
# --------------------------------------------------------------------- #
def test_state_serialisation():
    elevator = make()
    elevator.car_call(4)
    elevator.hall_call(6, "down")
    state = elevator.state()
    assert state["current_floor"] == 1
    assert state["current_label"] == "1"
    assert state["direction"] == "idle"
    assert state["door"] == "closed"
    assert state["car_calls"] == [4]
    assert state["hall_calls"] == {"up": [], "down": [6]}
    assert len(state["floors"]) == 11


def test_run_until_idle_returns_tick_count():
    elevator = make(door_open_ticks=2)
    elevator.car_call(3)
    # 2 moves + door open + 2 dwell ticks
    assert elevator.run_until_idle() == 5


def test_run_until_idle_raises_when_stuck():
    elevator = make()
    elevator.car_call(10)
    with pytest.raises(RuntimeError):
        elevator.run_until_idle(max_ticks=3)

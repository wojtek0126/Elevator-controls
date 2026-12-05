"""Dispatch shared landing calls between independent elevators."""

from .controller import Direction, Elevator


class ElevatorGroup:
    def __init__(self, door_open_ticks):
        self.cars = [Elevator(door_open_ticks=door_open_ticks) for _ in range(2)]
        self.pending = {Direction.UP: set(), Direction.DOWN: set()}
        self.assignments = {}

    def dispatch(self):
        for direction in (Direction.UP, Direction.DOWN):
            for floor in sorted(self.pending[direction]):
                key = (floor, direction)
                if key in self.assignments:
                    continue
                candidates = []
                for index, car in enumerate(self.cars):
                    if car.emergency:
                        continue
                    on_way = car.direction == Direction.IDLE or (
                        car.direction == direction
                        and (floor >= car.current_floor if direction == Direction.UP
                             else floor <= car.current_floor)
                    )
                    score = (abs(car.current_floor - floor) +
                             (0 if on_way else 22) + len(car._all_requests()) * 2)
                    candidates.append((score, index))
                if not candidates:
                    continue
                _, index = min(candidates)
                car = self.cars[index]
                car.hall_call(floor, direction)
                if floor in car.hall_calls[direction]:
                    self.assignments[key] = index
                else:
                    self.pending[direction].discard(floor)

    def hall_call(self, floor, direction):
        self.cars[0]._validate_floor(floor)
        try:
            direction = Direction(direction)
        except ValueError:
            raise ValueError(f"Invalid direction {direction!r}") from None
        if (direction == Direction.IDLE or
            (direction == Direction.UP and floor == 10) or
            (direction == Direction.DOWN and floor == 0)):
            raise ValueError("Invalid hall call")
        self.pending[direction].add(floor)
        self.dispatch()
        return True

    def emergency_stop(self, index):
        self.cars[index].emergency_stop()
        self.assignments = {
            key: owner for key, owner in self.assignments.items() if owner != index
        }
        self.dispatch()

    def reset_emergency(self, index):
        self.cars[index].reset_emergency()
        self.dispatch()

    def tick(self):
        for car in self.cars:
            car.tick()
        for (floor, direction), index in list(self.assignments.items()):
            if floor not in self.cars[index].hall_calls[direction]:
                self.pending[direction].discard(floor)
                del self.assignments[(floor, direction)]
        self.dispatch()

    def state(self):
        cars = [car.state() for car in self.cars]
        return {
            **cars[0],
            "elevators": cars,
            "hall_calls": {
                direction.value: sorted(self.pending[direction])
                for direction in (Direction.UP, Direction.DOWN)
            },
        }

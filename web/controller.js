(function (root) {
  "use strict";

  class Elevator {
    constructor(doorOpenTicks = 3) {
      this.doorOpenTicks = doorOpenTicks;
      this.currentFloor = 1;
      this.direction = "idle";
      this.door = "closed";
      this.moving = false;
      this.emergency = false;
      this.carCalls = new Set();
      this.hallCalls = { up: new Set(), down: new Set() };
      this.doorTimer = 0;
    }

    validateFloor(floor) {
      if (!Number.isInteger(floor) || floor < 0 || floor > 10) {
        throw new RangeError("Floor must be an integer between 0 and 10");
      }
    }

    requests() {
      return new Set([...this.carCalls, ...this.hallCalls.up, ...this.hallCalls.down]);
    }

    hasAbove() {
      return [...this.requests()].some((floor) => floor > this.currentFloor);
    }

    hasBelow() {
      return [...this.requests()].some((floor) => floor < this.currentFloor);
    }

    openDoorInternal() {
      this.door = "open";
      this.moving = false;
      this.doorTimer = this.doorOpenTicks;
    }

    closeDoorInternal() {
      this.door = "closed";
      this.doorTimer = 0;
      if (this.requests().size === 0) this.direction = "idle";
    }

    carCall(floor) {
      this.validateFloor(floor);
      if (this.emergency) return false;
      if (floor === this.currentFloor && this.door === "open" && !this.moving) {
        this.doorTimer = this.doorOpenTicks;
      } else {
        this.carCalls.add(floor);
      }
      return true;
    }

    hallCall(floor, direction) {
      this.validateFloor(floor);
      if (!["up", "down"].includes(direction) ||
          (direction === "up" && floor === 10) ||
          (direction === "down" && floor === 0)) {
        throw new RangeError("Invalid hall call");
      }
      if (this.emergency) return false;
      if (floor === this.currentFloor && this.door === "open" && !this.moving &&
          (this.direction === "idle" || this.direction === direction)) {
        this.direction = direction;
        this.doorTimer = this.doorOpenTicks;
      } else {
        this.hallCalls[direction].add(floor);
      }
      return true;
    }

    openDoor() {
      if (this.moving) return false;
      this.openDoorInternal();
      return true;
    }

    closeDoor() {
      if (this.emergency || this.door !== "open") return false;
      this.closeDoorInternal();
      return true;
    }

    emergencyStop() {
      this.emergency = true;
      this.moving = false;
      this.direction = "idle";
      this.carCalls.clear();
      this.hallCalls.up.clear();
      this.hallCalls.down.clear();
    }

    resetEmergency() {
      this.emergency = false;
    }

    serveCurrentFloor() {
      const floor = this.currentFloor;
      let stop = this.carCalls.delete(floor);
      if (this.direction === "up") {
        if (this.hallCalls.up.delete(floor)) {
          stop = true;
        } else if (this.hallCalls.down.has(floor) && !this.hasAbove()) {
          this.hallCalls.down.delete(floor);
          this.direction = "down";
          stop = true;
        }
      } else if (this.direction === "down") {
        if (this.hallCalls.down.delete(floor)) {
          stop = true;
        } else if (this.hallCalls.up.has(floor) && !this.hasBelow()) {
          this.hallCalls.up.delete(floor);
          this.direction = "up";
          stop = true;
        }
      } else if (this.hallCalls.up.delete(floor)) {
        this.direction = "up";
        stop = true;
      } else if (this.hallCalls.down.delete(floor)) {
        this.direction = "down";
        stop = true;
      }
      return stop;
    }

    tick() {
      if (this.emergency) return;
      if (this.door === "open") {
        this.doorTimer -= 1;
        if (this.doorTimer <= 0) this.closeDoorInternal();
        return;
      }
      if (this.serveCurrentFloor()) {
        this.openDoorInternal();
        return;
      }
      const above = this.hasAbove();
      const below = this.hasBelow();
      if (this.direction === "up" && above) {
        this.direction = "up";
      } else if (this.direction === "down" && below) {
        this.direction = "down";
      } else {
        this.direction = above ? "up" : below ? "down" : "idle";
      }
      if (this.direction === "idle") {
        this.moving = false;
        return;
      }
      this.currentFloor += this.direction === "up" ? 1 : -1;
      this.moving = true;
    }

    state() {
      const sorted = (calls) => [...calls].sort((a, b) => a - b);
      return {
        current_floor: this.currentFloor,
        current_label: this.currentFloor === 0 ? "B" : String(this.currentFloor),
        direction: this.direction,
        door: this.door,
        moving: this.moving,
        emergency: this.emergency,
        car_calls: sorted(this.carCalls),
        hall_calls: { up: sorted(this.hallCalls.up), down: sorted(this.hallCalls.down) },
        floors: Array.from({ length: 11 }, (_, number) => ({
          number,
          label: number === 0 ? "B" : String(number),
        })),
      };
    }
  }

  class ElevatorGroup {
    constructor(doorOpenTicks = 3) {
      this.cars = [new Elevator(doorOpenTicks), new Elevator(doorOpenTicks)];
      this.pending = { up: new Set(), down: new Set() };
      this.assignments = new Map();
    }

    key(floor, direction) {
      return `${direction}:${floor}`;
    }

    dispatch() {
      for (const direction of ["up", "down"]) {
        for (const floor of this.pending[direction]) {
          const key = this.key(floor, direction);
          if (this.assignments.has(key)) continue;
          const candidates = this.cars
            .map((car, index) => {
              const distance = Math.abs(car.currentFloor - floor);
              const onWay = car.direction === "idle" ||
                (car.direction === direction &&
                 (direction === "up" ? floor >= car.currentFloor : floor <= car.currentFloor));
              return { car, index, score: distance + (onWay ? 0 : 22) + car.requests().size * 2 };
            })
            .filter(({ car }) => !car.emergency)
            .sort((a, b) => a.score - b.score || a.index - b.index);
          if (!candidates.length) continue;
          const { car, index } = candidates[0];
          car.hallCall(floor, direction);
          if (car.hallCalls[direction].has(floor)) {
            this.assignments.set(key, index);
          } else {
            this.pending[direction].delete(floor);
          }
        }
      }
    }

    hallCall(floor, direction) {
      this.cars[0].validateFloor(floor);
      if (!["up", "down"].includes(direction) ||
          (direction === "up" && floor === 10) ||
          (direction === "down" && floor === 0)) {
        throw new RangeError("Invalid hall call");
      }
      this.pending[direction].add(floor);
      this.dispatch();
      return true;
    }

    emergencyStop(index) {
      const car = this.cars[index];
      car.emergencyStop();
      for (const [key, owner] of this.assignments) {
        if (owner === index) this.assignments.delete(key);
      }
      this.dispatch();
    }

    resetEmergency(index) {
      this.cars[index].resetEmergency();
      this.dispatch();
    }

    tick() {
      this.cars.forEach((car) => car.tick());
      for (const [key, index] of this.assignments) {
        const [direction, number] = key.split(":");
        const floor = Number(number);
        if (!this.cars[index].hallCalls[direction].has(floor)) {
          this.pending[direction].delete(floor);
          this.assignments.delete(key);
        }
      }
      this.dispatch();
    }

    state() {
      return {
        elevators: this.cars.map((car) => car.state()),
        hall_calls: {
          up: [...this.pending.up].sort((a, b) => a - b),
          down: [...this.pending.down].sort((a, b) => a - b),
        },
        floors: this.cars[0].state().floors,
      };
    }
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = Elevator;
    module.exports.ElevatorGroup = ElevatorGroup;
  } else {
    root.Elevator = Elevator;
    root.ElevatorGroup = ElevatorGroup;
  }
})(globalThis);

const test = require("node:test");
const assert = require("node:assert/strict");
const Elevator = require("../web/controller.js");
const { ElevatorGroup } = require("../web/controller.js");

function tickUntil(elevator, predicate) {
  for (let i = 0; i < 100; i++) {
    elevator.tick();
    if (predicate(elevator.state())) return;
  }
  assert.fail("Elevator did not reach the expected state");
}

test("serves car calls in order and opposite hall calls on the return", () => {
  const elevator = new Elevator();
  elevator.carCall(7);
  elevator.carCall(3);
  elevator.hallCall(4, "down");
  tickUntil(elevator, (s) => s.current_floor === 3 && s.door === "open");
  assert.deepEqual(elevator.state().car_calls, [7]);
  tickUntil(elevator, (s) => s.current_floor === 7 && s.door === "open");
  assert.deepEqual(elevator.state().hall_calls.down, [4]);
  tickUntil(elevator, (s) => s.current_floor === 4 && s.door === "open");
  assert.deepEqual(elevator.state().hall_calls.down, []);
});

test("door dwell can be extended and closed, and movement prevents opening", () => {
  const elevator = new Elevator(2);
  assert.equal(elevator.openDoor(), true);
  elevator.tick();
  elevator.carCall(1);
  elevator.tick();
  assert.equal(elevator.state().door, "open");
  assert.equal(elevator.closeDoor(), true);
  elevator.carCall(3);
  elevator.tick();
  assert.equal(elevator.openDoor(), false);
});

test("emergency stop cancels calls and blocks movement until reset", () => {
  const elevator = new Elevator();
  elevator.carCall(5);
  elevator.tick();
  elevator.emergencyStop();
  const stopped = elevator.state();
  assert.deepEqual(stopped.car_calls, []);
  assert.equal(stopped.door, "closed");
  assert.equal(elevator.carCall(3), false);
  elevator.tick();
  assert.deepEqual(elevator.state(), stopped);
  assert.equal(elevator.hallCall(3, "up"), false);
  assert.equal(elevator.openDoor(), true);
  assert.equal(elevator.closeDoor(), false);
  for (let i = 0; i < 5; i++) elevator.tick();
  assert.equal(elevator.state().door, "open");
  elevator.resetEmergency();
  assert.equal(elevator.closeDoor(), true);
  elevator.carCall(3);
  tickUntil(elevator, (s) => s.current_floor === 3 && s.door === "open");
});

test("rejects invalid floors and impossible hall calls", () => {
  const elevator = new Elevator();
  assert.throws(() => elevator.carCall(true), RangeError);
  assert.throws(() => elevator.hallCall(10, "up"), RangeError);
  assert.throws(() => elevator.hallCall(0, "down"), RangeError);
});

test("dispatches landing calls to an available car and reassigns stopped cars", () => {
  const group = new ElevatorGroup();
  group.cars[0].carCall(10);
  group.hallCall(3, "up");
  assert.equal(group.cars[1].hallCalls.up.has(3), true);
  group.emergencyStop(1);
  assert.equal(group.cars[0].hallCalls.up.has(3), true);
  for (let i = 0; i < 10 && group.pending.up.has(3); i++) group.tick();
  assert.equal(group.pending.up.has(3), false);
  assert.equal(group.cars[1].emergency, true);
});

test("keeps hall calls pending when both cars are stopped", () => {
  const group = new ElevatorGroup();
  group.emergencyStop(0);
  group.emergencyStop(1);
  group.hallCall(4, "down");
  group.tick();
  assert.deepEqual(group.state().hall_calls.down, [4]);
  group.resetEmergency(1);
  assert.equal(group.cars[1].hallCalls.down.has(4), true);
  for (let i = 0; i < 10 && group.pending.down.has(4); i++) group.tick();
  assert.deepEqual(group.state().hall_calls.down, []);
});

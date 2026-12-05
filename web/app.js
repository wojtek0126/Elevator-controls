(function () {
  "use strict";

  const POLL_MS = 150;
  const ARROWS = { up: "\u25B2", down: "\u25BC", idle: "" };
  const usePython = new URLSearchParams(location.search).get("backend") === "python";
  const group = usePython ? null : new ElevatorGroup();
  const tickSeconds = 1;
  const floorsEl = document.getElementById("floors");
  const firstShaft = document.getElementById("shaft");
  const firstPanel = document.querySelector(".panel");
  const secondShaft = firstShaft.cloneNode(true);
  const secondPanel = firstPanel.cloneNode(true);

  function suffixIds(element) {
    for (const node of [element, ...element.querySelectorAll("*")]) {
      if (node.id) node.id += "-2";
      if (node.dataset.cy) node.dataset.cy += "-2";
    }
  }
  suffixIds(secondShaft);
  suffixIds(secondPanel);
  secondShaft.querySelector(".car-id").textContent = "B";
  secondPanel.querySelector("h2").textContent = "Elevator B";
  secondPanel.setAttribute("aria-label", "Elevator B control panel");
  firstPanel.setAttribute("aria-label", "Elevator A control panel");
  firstShaft.after(secondShaft);
  firstPanel.after(secondPanel);

  const cars = [firstPanel, secondPanel].map((panel, index) => {
    const suffix = index ? "-2" : "";
    const find = (name) => panel.querySelector(`[data-cy="${name}${suffix}"]`);
    const shaft = index ? secondShaft : firstShaft;
    return {
      index, panel, shaft,
      car: shaft.querySelector(".car"),
      label: shaft.querySelector(".car-label"),
      buttons: find("car-buttons"),
      display: find("display-floor"),
      direction: find("display-direction"),
      door: find("door-status"),
      banner: find("emergency-banner"),
      stop: find("emergency-stop"),
      error: panel.querySelector('[role="alert"]'),
      emergency: false,
      pending: false,
    };
  });
  let built = false;
  let minFloor = 0;
  let actionVersion = 0;

  async function post(path, body = {}) {
    actionVersion += 1;
    if (group) {
      const car = group.cars[body.car ?? 0];
      const actions = {
        "/api/car-call": () => car.carCall(body.floor),
        "/api/hall-call": () => group.hallCall(body.floor, body.direction),
        "/api/door/open": () => car.openDoor(),
        "/api/door/close": () => car.closeDoor(),
        "/api/emergency-stop": () => group.emergencyStop(body.car),
        "/api/emergency-reset": () => group.resetEmergency(body.car),
      };
      const accepted = actions[path]();
      render({ ...group.state(), tick_seconds: tickSeconds });
      return { accepted };
    }
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `Request failed: ${response.status}`);
    if (data.state) render(data.state);
    return data;
  }

  function hallButton(floor, direction, show) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "hall-button";
    if (!show) {
      button.classList.add("placeholder");
      button.disabled = true;
      return button;
    }
    button.textContent = ARROWS[direction];
    button.title = `Call ${direction}`;
    button.dataset.cy = `hall-${direction}-${floor.label}`;
    button.addEventListener("click", () =>
      post("/api/hall-call", { floor: floor.number, direction })
    );
    return button;
  }

  function floorHeight() {
    return parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--floor-height"));
  }

  function build(state) {
    const floors = state.floors;
    minFloor = floors[0].number;
    const last = floors[floors.length - 1].number;
    floors.forEach((floor) => {
      const row = document.createElement("div");
      row.className = "floor";
      if (floor.label === "B") row.classList.add("basement");
      row.dataset.cy = `floor-${floor.label}`;
      const label = document.createElement("span");
      label.className = "floor-label";
      label.textContent = floor.label;
      row.appendChild(label);
      const buttons = document.createElement("div");
      buttons.className = "hall-buttons";
      buttons.appendChild(hallButton(floor, "up", floor.number !== last));
      buttons.appendChild(hallButton(floor, "down", floor.number !== minFloor));
      row.appendChild(buttons);
      floorsEl.appendChild(row);
    });
    cars.forEach((car) => {
      [...floors].reverse().forEach((floor) => {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = floor.label;
        button.dataset.cy = `car-button-${floor.label}${car.index ? "-2" : ""}`;
        button.dataset.floor = floor.number;
        button.addEventListener("click", () =>
          post("/api/car-call", { floor: floor.number, car: car.index })
        );
        car.buttons.appendChild(button);
      });
      car.shaft.style.height = `${floors.length * floorHeight()}px`;
    });
    document.documentElement.style.setProperty("--travel-time", `${state.tick_seconds || 1}s`);
    built = true;
  }

  function render(state) {
    if (!built) build(state);
    cars.forEach((car, index) => {
      const elevator = state.elevators[index];
      car.car.style.bottom = `${(elevator.current_floor - minFloor) * floorHeight()}px`;
      car.car.dataset.floor = elevator.current_label;
      car.car.classList.toggle("door-open", elevator.door === "open");
      car.label.textContent = elevator.current_label;
      car.display.textContent = elevator.current_label;
      car.direction.textContent = ARROWS[elevator.direction] || "";
      car.direction.dataset.direction = elevator.direction;
      car.door.textContent = elevator.door;
      car.banner.hidden = !elevator.emergency;
      car.emergency = elevator.emergency;
      car.stop.textContent = car.emergency ? "RELEASE STOP" : "STOP";
      car.stop.disabled = car.pending;
      car.buttons.querySelectorAll("button").forEach((button) => {
        button.classList.toggle("lit", elevator.car_calls.includes(Number(button.dataset.floor)));
      });
    });
    state.floors.forEach((floor) => {
      ["up", "down"].forEach((direction) => {
        const button = floorsEl.querySelector(`[data-cy="hall-${direction}-${floor.label}"]`);
        if (button) button.classList.toggle("lit", state.hall_calls[direction].includes(floor.number));
      });
    });
  }

  async function poll() {
    const version = actionVersion;
    try {
      const response = await fetch("/api/state");
      if (!response.ok) throw new Error(`Request failed: ${response.status}`);
      const state = await response.json();
      if (version === actionVersion && !cars.some((car) => car.pending)) render(state);
    } catch (error) {
      console.error("Failed to fetch elevator state", error);
    } finally {
      setTimeout(poll, POLL_MS);
    }
  }

  cars.forEach((car) => {
    const suffix = car.index ? "-2" : "";
    const find = (name) => car.panel.querySelector(`[data-cy="${name}${suffix}"]`);
    find("door-open").addEventListener("click", () => post("/api/door/open", { car: car.index }));
    find("door-close").addEventListener("click", () => post("/api/door/close", { car: car.index }));
    car.stop.addEventListener("click", async () => {
      car.pending = true;
      car.stop.disabled = true;
      car.error.hidden = true;
      try {
        await post(car.emergency ? "/api/emergency-reset" : "/api/emergency-stop", { car: car.index });
      } catch (error) {
        console.error("Failed to change emergency state", error);
        car.error.textContent = "Could not change emergency state. Please try again.";
        car.error.hidden = false;
      } finally {
        car.pending = false;
        car.stop.disabled = false;
      }
    });
  });
  if (group) {
    render({ ...group.state(), tick_seconds: tickSeconds });
    setInterval(() => {
      group.tick();
      render({ ...group.state(), tick_seconds: tickSeconds });
    }, tickSeconds * 1000);
  } else {
    poll();
  }
})();

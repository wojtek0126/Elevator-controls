(function () {
  "use strict";

  const POLL_MS = 150;
  const ARROWS = { up: "\u25B2", down: "\u25BC", idle: "" };
  const usePython = new URLSearchParams(location.search).get("backend") === "python";
  const elevator = usePython ? null : new Elevator();
  const tickSeconds = 1;

  const floorsEl = document.getElementById("floors");
  const shaftEl = document.getElementById("shaft");
  const carEl = document.getElementById("car");
  const carLabelEl = document.getElementById("car-label");
  const carButtonsEl = document.getElementById("car-buttons");
  const displayFloorEl = document.getElementById("display-floor");
  const displayDirectionEl = document.getElementById("display-direction");
  const doorStatusEl = document.getElementById("door-status");
  const emergencyBannerEl = document.getElementById("emergency-banner");
  const emergencyButtonEl = document.getElementById("btn-stop");
  const emergencyErrorEl = document.getElementById("emergency-error");

  let built = false;
  let minFloor = 0;
  let emergency = false;
  let emergencyActionPending = false;
  let emergencyActionVersion = 0;

  async function post(path, body) {
    if (elevator) {
      const actions = {
        "/api/car-call": () => elevator.carCall(body.floor),
        "/api/hall-call": () => elevator.hallCall(body.floor, body.direction),
        "/api/door/open": () => elevator.openDoor(),
        "/api/door/close": () => elevator.closeDoor(),
        "/api/emergency-stop": () => elevator.emergencyStop(),
        "/api/emergency-reset": () => elevator.resetEmergency(),
      };
      const accepted = actions[path]();
      render({ ...elevator.state(), tick_seconds: tickSeconds });
      return { accepted };
    }
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }
    if (data.state) {
      render(data.state);
    }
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

  function build(state) {
    const floors = state.floors;
    const first = floors[0].number;
    const last = floors[floors.length - 1].number;
    minFloor = first;

    floors.forEach((floor) => {
      const row = document.createElement("div");
      row.className = "floor";
      if (floor.label === "B") {
        row.classList.add("basement");
      }
      row.dataset.cy = `floor-${floor.label}`;

      const label = document.createElement("span");
      label.className = "floor-label";
      label.textContent = floor.label;
      row.appendChild(label);

      const buttons = document.createElement("div");
      buttons.className = "hall-buttons";
      buttons.appendChild(hallButton(floor, "up", floor.number !== last));
      buttons.appendChild(hallButton(floor, "down", floor.number !== first));
      row.appendChild(buttons);
      floorsEl.appendChild(row);
    });

    // Car panel buttons: highest floor first, basement last.
    [...floors].reverse().forEach((floor) => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = floor.label;
      button.dataset.cy = `car-button-${floor.label}`;
      button.dataset.floor = floor.number;
      button.addEventListener("click", () =>
        post("/api/car-call", { floor: floor.number })
      );
      carButtonsEl.appendChild(button);
    });

    shaftEl.style.height = `${floors.length * floorHeight()}px`;
    document.documentElement.style.setProperty(
      "--travel-time",
      `${state.tick_seconds || 1}s`
    );
    built = true;
  }

  function floorHeight() {
    return parseFloat(
      getComputedStyle(document.documentElement).getPropertyValue(
        "--floor-height"
      )
    );
  }

  function render(state) {
    if (!built) {
      build(state);
    }
    const offset = (state.current_floor - minFloor) * floorHeight();
    carEl.style.bottom = `${offset}px`;
    carEl.dataset.floor = state.current_label;
    carEl.classList.toggle("door-open", state.door === "open");
    carLabelEl.textContent = state.current_label;

    displayFloorEl.textContent = state.current_label;
    displayDirectionEl.textContent = ARROWS[state.direction] || "";
    displayDirectionEl.dataset.direction = state.direction;
    doorStatusEl.textContent = state.door;
    emergencyBannerEl.hidden = !state.emergency;
    emergency = state.emergency;
    emergencyButtonEl.textContent = emergency ? "RELEASE STOP" : "STOP";
    emergencyButtonEl.disabled = emergencyActionPending;

    carButtonsEl.querySelectorAll("button").forEach((button) => {
      const floor = Number(button.dataset.floor);
      button.classList.toggle("lit", state.car_calls.includes(floor));
    });
    state.floors.forEach((floor) => {
      ["up", "down"].forEach((direction) => {
        const button = floorsEl.querySelector(
          `[data-cy="hall-${direction}-${floor.label}"]`
        );
        if (button) {
          button.classList.toggle(
            "lit",
            state.hall_calls[direction].includes(floor.number)
          );
        }
      });
    });
  }

  async function poll() {
    const version = emergencyActionVersion;
    try {
      const response = await fetch("/api/state");
      const state = await response.json();
      if (version === emergencyActionVersion && !emergencyActionPending) {
        render(state);
      }
    } catch (error) {
      console.error("Failed to fetch elevator state", error);
    } finally {
      setTimeout(poll, POLL_MS);
    }
  }

  document
    .getElementById("btn-open")
    .addEventListener("click", () => post("/api/door/open"));
  document
    .getElementById("btn-close")
    .addEventListener("click", () => post("/api/door/close"));
  emergencyButtonEl.addEventListener("click", async () => {
    emergencyActionPending = true;
    emergencyActionVersion += 1;
    emergencyButtonEl.disabled = true;
    emergencyErrorEl.hidden = true;
    try {
      await post(emergency ? "/api/emergency-reset" : "/api/emergency-stop");
    } catch (error) {
      console.error("Failed to change emergency state", error);
      emergencyErrorEl.textContent = "Could not change emergency state. Please try again.";
      emergencyErrorEl.hidden = false;
    } finally {
      emergencyActionPending = false;
      emergencyButtonEl.disabled = false;
    }
  });
  if (elevator) {
    render({ ...elevator.state(), tick_seconds: tickSeconds });
    setInterval(() => {
      elevator.tick();
      render({ ...elevator.state(), tick_seconds: tickSeconds });
    }, tickSeconds * 1000);
  } else {
    poll();
  }
})();

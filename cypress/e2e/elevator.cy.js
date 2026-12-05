const FLOOR_LABELS = ["B", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10"];

// Pixel height of one floor in the visualization (see --floor-height).
const FLOOR_HEIGHT = 48;

const carBottomFor = (label) =>
  `${FLOOR_LABELS.indexOf(label) * FLOOR_HEIGHT}px`;

const waitForDoorOpenAt = (label) => {
  cy.get('[data-cy="car"]').should("have.attr", "data-floor", label);
  cy.get('[data-cy="door-status"]').should("have.text", "open");
  cy.get('[data-cy="car"]').should("have.class", "door-open");
};

describe("Mock elevator", () => {
  beforeEach(() => {
    cy.request("POST", "/api/reset");
    cy.visit("/?backend=python");
    cy.get('[data-cy="display-floor"]').should("have.text", "1");
  });

  it("renders a basement and ten floors with the car parked at floor 1", () => {
    cy.get('[data-cy^="floor-"]').should("have.length", 11);
    FLOOR_LABELS.forEach((label) => {
      cy.get(`[data-cy="floor-${label}"]`).should("contain.text", label);
      cy.get(`[data-cy="car-button-${label}"]`).should("have.text", label);
    });
    cy.get('[data-cy="car"]').should("have.css", "bottom", carBottomFor("1"));
    cy.get('[data-cy="door-status"]').should("have.text", "closed");
    cy.get('[data-cy="emergency-banner"]').should("not.be.visible");
    cy.get('[data-cy="emergency-reset"]').should("not.exist");
  });

  it("has no up button on the top floor and no down button in the basement", () => {
    cy.get('[data-cy="hall-up-10"]').should("not.exist");
    cy.get('[data-cy="hall-down-10"]').should("exist");
    cy.get('[data-cy="hall-down-B"]').should("not.exist");
    cy.get('[data-cy="hall-up-B"]').should("exist");
  });

  it("moves the car to the selected floor when a car button is pressed", () => {
    cy.get('[data-cy="car-button-5"]').click().should("have.class", "lit");
    cy.get('[data-cy="display-direction"]').should(
      "have.attr",
      "data-direction",
      "up"
    );
    waitForDoorOpenAt("5");
    cy.get('[data-cy="display-floor"]').should("have.text", "5");
    cy.get('[data-cy="car-button-5"]').should("not.have.class", "lit");
    cy.get('[data-cy="car"]').should("have.css", "bottom", carBottomFor("5"));
    cy.get('[data-cy="door-status"]').should("have.text", "closed");
  });

  it("answers a hall call from the basement", () => {
    cy.get('[data-cy="hall-up-B"]').click().should("have.class", "lit");
    waitForDoorOpenAt("B");
    cy.get('[data-cy="hall-up-B"]').should("not.have.class", "lit");
    cy.get('[data-cy="display-direction"]').should(
      "have.attr",
      "data-direction",
      "up"
    );
    cy.get('[data-cy="car"]').should("have.css", "bottom", carBottomFor("B"));
  });

  it("serves calls in the order of travel (directional collective)", () => {
    // Hold the doors open so both calls are registered before departure.
    cy.get('[data-cy="door-open"]').click();
    cy.get('[data-cy="car-button-6"]').click();
    cy.get('[data-cy="car-button-3"]').click();
    cy.get('[data-cy="door-close"]').click();
    waitForDoorOpenAt("3");
    cy.get('[data-cy="car-button-6"]').should("have.class", "lit");
    cy.get('[data-cy="car-button-3"]').should("not.have.class", "lit");
    waitForDoorOpenAt("6");
    cy.get('[data-cy="car-button-6"]').should("not.have.class", "lit");
  });

  it("skips hall calls in the opposite direction until it reverses", () => {
    cy.get('[data-cy="emergency-stop-2"]').click().should("have.text", "RELEASE STOP");
    cy.get('[data-cy="door-open"]').click();
    cy.get('[data-cy="car-button-7"]').click();
    cy.get('[data-cy="hall-down-4"]').click();
    cy.get('[data-cy="door-close"]').click();
    waitForDoorOpenAt("7");
    cy.get('[data-cy="hall-down-4"]').should("have.class", "lit");
    waitForDoorOpenAt("4");
    cy.get('[data-cy="hall-down-4"]').should("not.have.class", "lit");
  });

  it("opens and closes the doors with the panel buttons", () => {
    cy.get('[data-cy="door-open"]').click();
    cy.get('[data-cy="door-status"]').should("have.text", "open");
    cy.get('[data-cy="car"]').should("have.class", "door-open");
    cy.get('[data-cy="door-close"]').click();
    cy.get('[data-cy="door-status"]').should("have.text", "closed");
    cy.get('[data-cy="car"]').should("not.have.class", "door-open");
  });

  it("halts the car on emergency stop and resumes using the same button", () => {
    cy.get('[data-cy="car-button-10"]').click();
    cy.get('[data-cy="display-floor"]').should("not.have.text", "1");
    cy.get('[data-cy="emergency-stop"]').should("have.text", "STOP").click()
      .should("have.text", "RELEASE STOP");
    cy.get('[data-cy="emergency-banner"]').should("be.visible");
    cy.get('[data-cy="car-button-10"]').should("not.have.class", "lit");

    cy.request("/api/state").then(({ body: stopped }) => {
      expect(stopped.emergency).to.equal(true);
      expect(stopped.current_floor).to.be.lessThan(10);
      // The car must not move while the emergency stop is active.
      cy.wait(1000);
      cy.request("/api/state")
        .its("body.current_floor")
        .should("equal", stopped.current_floor);
    });

    // Calls are ignored during the emergency.
    cy.get('[data-cy="car-button-B"]').click();
    cy.get('[data-cy="car-button-B"]').should("not.have.class", "lit");
    cy.get('[data-cy="door-open"]').click();
    cy.get('[data-cy="door-status"]').should("have.text", "open");
    cy.get('[data-cy="door-close"]').click();
    cy.get('[data-cy="door-status"]').should("have.text", "open");

    cy.get('[data-cy="emergency-stop"]').click().should("have.text", "STOP");
    cy.get('[data-cy="emergency-banner"]').should("not.be.visible");
    cy.get('[data-cy="car-button-B"]').click();
    waitForDoorOpenAt("B");
  });
});

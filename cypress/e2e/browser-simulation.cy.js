describe("Browser simulation", () => {
  beforeEach(() => {
    cy.clock();
    cy.visit("/");
  });

  it("uses both elevators and reassigns a hall call when its car stops", () => {
    cy.get('[data-cy="car-button-10"]').click();
    cy.get('[data-cy="hall-up-3"]').click().should("have.class", "lit");
    cy.tick(1000);
    cy.get('[data-cy="display-floor"]').should("have.text", "2");
    cy.get('[data-cy="display-floor-2"]').should("have.text", "2");
    cy.get('[data-cy="emergency-stop-2"]').click().should("have.text", "RELEASE STOP");
    cy.tick(2000);
    cy.get('[data-cy="hall-up-3"]').should("not.have.class", "lit");
    cy.get('[data-cy="display-floor"]').should("have.text", "3");
    cy.get('[data-cy="display-floor-2"]').should("have.text", "2");
    cy.get('[data-cy="emergency-stop-2"]').click().should("have.text", "STOP");
    cy.get('[data-cy="car-button-B-2"]').click();
    cy.tick(3000);
    cy.get('[data-cy="display-floor-2"]').should("have.text", "B");
  });

  it("runs controls without the Python API and starts fresh on reload", () => {
    cy.get('[data-cy="emergency-reset"]').should("not.exist");
    cy.intercept("/api/**", () => {
      throw new Error("Browser simulation must not call the Python API");
    });
    cy.get('[data-cy="car-button-3"]').click().should("have.class", "lit");
    cy.tick(3000);
    cy.get('[data-cy="display-floor"]').should("have.text", "3");
    cy.get('[data-cy="door-status"]').should("have.text", "open");
    cy.get('[data-cy="door-close"]').click();
    cy.get('[data-cy="emergency-stop"]').should("have.text", "STOP").click()
      .should("have.text", "RELEASE STOP");
    cy.get('[data-cy="emergency-banner"]').should("be.visible");
    cy.tick(5000);
    cy.get('[data-cy="door-status"]').should("have.text", "closed");
    cy.get('[data-cy="car-button-5"]').click().should("not.have.class", "lit");
    cy.get('[data-cy="hall-up-5"]').click().should("have.class", "lit");
    cy.get('[data-cy="door-open"]').click();
    cy.get('[data-cy="door-status"]').should("have.text", "open");
    cy.get('[data-cy="door-close"]').click();
    cy.tick(5000);
    cy.get('[data-cy="door-status"]').should("have.text", "open");
    cy.get('[data-cy="emergency-stop"]').click().should("have.text", "STOP");
    cy.get('[data-cy="emergency-banner"]').should("not.be.visible");
    cy.get('[data-cy="car-button-5"]').click().should("have.class", "lit");
    cy.tick(6000);
    cy.get('[data-cy="display-floor"]').should("have.text", "5");
    cy.reload();
    cy.get('[data-cy="display-floor"]').should("have.text", "1");
    cy.get('[data-cy="emergency-banner"]').should("not.be.visible");
  });
});

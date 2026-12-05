const { defineConfig } = require("cypress");

module.exports = defineConfig({
  e2e: {
    baseUrl: process.env.CYPRESS_BASE_URL || "http://127.0.0.1:8000",
    supportFile: false,
    defaultCommandTimeout: 15000,
    video: false,
  },
});

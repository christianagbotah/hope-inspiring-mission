/* Regression test: analytics requests must follow explicit consent. */
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");
const source = fs.readFileSync("himsite/static/js/analytics-consent.js", "utf8");

function exercise(existingChoice, doAction) {
  const callbacks = {};
  const scripts = [];
  const localChoice = { value: existingChoice };
  const button = (name) => ({
    addEventListener: (_event, fn) => { callbacks[name] = fn; },
    focus: () => {},
  });
  const accept = button("accept");
  const decline = button("decline");
  const preferences = button("preferences");
  const banner = {
    hidden: true,
    dataset: { measurementId: "G-ABC123DEF0" },
    querySelector: (selector) =>
      selector.includes("accept") ? accept : decline
  };
  const document = {
    getElementById: (id) =>
      id === "him-analytics-consent" ? banner : preferences,
    createElement: (_tag) => ({}),
    head: { appendChild: (script) => scripts.push(script) },
  };
  const window = { dataLayer: [], location: { reload: () => { callbacks.reloaded = true; } } };
  const localStorage = {
    getItem: () => localChoice.value,
    setItem: (_key, value) => { localChoice.value = value; }
  };
  vm.runInNewContext(source, { document, window, localStorage, Date, encodeURIComponent });
  if (doAction === "accept") callbacks.accept();
  if (doAction === "decline") callbacks.decline();
  return { scripts, localChoice, banner, callbacks };
}

const notDecided = exercise(null, null);
assert.strictEqual(notDecided.scripts.length, 0);
assert.strictEqual(notDecided.banner.hidden, false);
const declined = exercise(null, "decline");
assert.strictEqual(declined.scripts.length, 0);
assert.strictEqual(declined.localChoice.value, "declined");
const previouslyDeclined = exercise("declined", null);
assert.strictEqual(previouslyDeclined.scripts.length, 0);
const accepted = exercise(null, "accept");
assert.strictEqual(accepted.scripts.length, 1);
assert.ok(accepted.scripts[0].src.includes("G-ABC123DEF0"));
const previouslyAccepted = exercise("accepted", null);
assert.strictEqual(previouslyAccepted.scripts.length, 1);
console.log("PASS: no analytics without consent; accept/decline preferences verified.");

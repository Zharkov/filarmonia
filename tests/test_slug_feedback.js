const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "../filarmonia/static/js/admin.js"), "utf8");

function startForm() {
  const requests = [];
  const timers = new Map();
  let timerId = 0;
  const classes = new Set();
  const reset = Object.assign(new EventTarget(), {
    textContent: "Сформировать по названию",
    classList: classes,
  });
  reset.classList.remove = classes.delete.bind(classes);
  const hint = {
    children: [],
    set textContent(text) { this.text = text; this.children = []; },
    get textContent() { return this.text; },
    classList: { toggle() {} },
    appendChild(node) { this.children.push(node); },
  };
  hint.textContent = "Подсказка поля";
  const input = Object.assign(new EventTarget(), {
    value: "original",
    focus() {},
    getAttribute: name => name === "data-slug-url" ? "/suggest" : "#title",
    closest: () => ({ querySelector: selector => selector === "[data-slug-hint]" ? hint : reset }),
  });
  vm.runInNewContext(source, {
    Event,
    URLSearchParams,
    fetch: () => new Promise(resolve => requests.push(resolve)),
    setTimeout: callback => { timers.set(++timerId, callback); return timerId; },
    clearTimeout: id => timers.delete(id),
    document: {
      querySelectorAll: selector => selector === "input[data-slug]" ? [input] : [],
      querySelector: () => Object.assign(new EventTarget(), { value: "Название" }),
      addEventListener() {},
      createElement: () => new EventTarget(),
      createTextNode: text => text,
    },
  });
  function runTimer() {
    const [id, callback] = timers.entries().next().value;
    timers.delete(id);
    callback();
  }
  async function respond(body, ok = true) {
    requests.shift()({ ok, json: () => Promise.resolve(body) });
    await new Promise(setImmediate);
  }
  return { reset, hint, input, runTimer, respond, classes };
}

test("после успешного запроса кнопка временно подтверждает формирование адреса", async () => {
  const form = startForm();
  form.reset.dispatchEvent(new Event("click"));
  assert.equal(form.classes.has("slug-reset--done"), false);
  await form.respond({ slug: "nazvanie" });
  assert.equal(form.input.value, "nazvanie");
  assert.equal(form.reset.textContent, "✓ Адрес сформирован");
  assert.equal(form.classes.has("slug-reset--done"), true);
  form.runTimer();
  assert.equal(form.reset.textContent, "Сформировать по названию");
  assert.equal(form.classes.has("slug-reset--done"), false);
});

test("кнопка подставляет предложенный адрес и временно подтверждает действие", async () => {
  const form = startForm();
  form.input.dispatchEvent(new Event("input"));
  form.runTimer();
  await form.respond({ slug: "original-2", wanted: "original", taken: true });
  form.hint.children.at(-1).dispatchEvent(new Event("click"));
  assert.equal(form.input.value, "original-2");
  assert.equal(form.hint.textContent, "✓ Адрес подставлен");
  form.runTimer();
  assert.equal(form.hint.textContent, "Подсказка поля");
});

test("при ошибке запроса появляется сообщение и адрес сохраняется", async () => {
  const form = startForm();
  form.reset.dispatchEvent(new Event("click"));
  await form.respond(null, false);
  assert.equal(form.input.value, "original");
  assert.match(form.hint.textContent, /Не удалось сформировать адрес/);
  assert.equal(form.classes.has("slug-reset--done"), false);
});

test("устаревший ответ не меняет адрес после ручного ввода", async () => {
  const form = startForm();
  form.reset.dispatchEvent(new Event("click"));
  form.input.value = "manual";
  form.input.dispatchEvent(new Event("input"));
  await form.respond({ slug: "nazvanie" });
  assert.equal(form.input.value, "manual");
  assert.equal(form.classes.has("slug-reset--done"), false);
});

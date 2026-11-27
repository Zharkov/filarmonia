/* Проверки покупки билетов в site.js. Запуск: node --test tests/test_ticket_dealer.js. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "../filarmonia/static/js/site.js"), "utf8");
const unboundTickets = "[data-ya-session]:not([data-ya-bound])";

function element(attributes = {}) {
  return Object.assign(new EventTarget(), {
    getAttribute: name => attributes[name] ?? null,
    hasAttribute: name => Object.hasOwn(attributes, name),
    setAttribute: (name, value) => { attributes[name] = value; },
  });
}

function click(link, options = {}) {
  const event = Object.assign(new Event("click", { cancelable: true }), { button: 0 }, options);
  return link.dispatchEvent(event);
}

function startSite(links, { key = "test-key", carousel = null } = {}) {
  const scripts = [];
  const document = Object.assign(element(), {
    body: element({ "data-ya-key": key }),
    getElementById: () => null,
    createElement: name => name === "div" ? carousel.holder : element(),
    head: { appendChild: script => { scripts.push(script); } },
    querySelector: () => null,
    querySelectorAll: selector => {
      if (selector === unboundTickets) return links;
      if (selector === "[data-ecarousel]" && carousel) return [carousel.box];
      return [];
    },
  });
  const window = Object.assign(element(), {
    matchMedia: () => ({ matches: true }),
    fetch: carousel?.fetch,
  });
  vm.runInNewContext(source, { document, window, fetch: window.fetch }, { filename: "site.js" });
  const sessions = [];
  function ready(dealer = { open: session => sessions.push(session.id) }) {
    for (const [method, handler] of window.YandexTicketsDealer) {
      if (method === "getDealer") handler(dealer);
    }
  }
  return { scripts, sessions, ready };
}

test("прямая ссылка работает, пока продавец не ответил и после ошибки загрузки", () => {
  const link = element({ "data-ya-session": "external", "data-ya-direct": "" });
  const { scripts, sessions, ready } = startSite([link]);
  assert.equal(scripts.length, 1);
  assert.equal(click(link), true);
  scripts[0].dispatchEvent(new Event("error"));
  assert.equal(click(link), true);
  ready();
  assert.deepEqual(sessions, []);
});

test("готовый виджет открывается только обычным кликом и сохраняет ссылку при сбое", () => {
  const link = element({ "data-ya-session": "external", "data-ya-direct": "", target: "_blank" });
  const { sessions, ready } = startSite([link]);
  ready();
  assert.equal(click(link), false);
  for (const key of ["ctrlKey", "metaKey", "altKey", "shiftKey"]) {
    assert.equal(click(link, { [key]: true }), true);
  }
  assert.equal(click(link, { button: 1 }), true);
  assert.deepEqual(sessions, ["external"]);
  ready({ open() { throw new Error("Виджет недоступен"); } });
  assert.equal(click(link), true);
});

test("клик по билету без прямой ссылки ждёт виджет, а после ошибки доступна ссылка события", () => {
  const link = element({ "data-ya-session": "widget-only" });
  const { scripts, sessions, ready } = startSite([link]);
  assert.equal(click(link), false);
  assert.deepEqual(sessions, []);
  ready();
  assert.deepEqual(sessions, ["widget-only"]);

  const brokenLink = element({ "data-ya-session": "broken" });
  const failed = startSite([brokenLink]);
  assert.equal(scripts.length, 1);
  failed.scripts[0].dispatchEvent(new Event("error"));
  assert.equal(click(brokenLink), true);
});

test("без ключа сохраняется обычный переход, запрос продавцу не отправляется", () => {
  const link = element({ "data-ya-session": "external", "data-ya-direct": "", target: "_blank" });
  const { scripts } = startSite([link], { key: null });
  assert.equal(click(link), true);
  assert.deepEqual(scripts, []);
});

test("кнопка из догруженной карточки сохраняет прямую ссылку и открывает готовый виджет", async () => {
  const link = element({ "data-ya-session": "dynamic", "data-ya-direct": "", target: "_blank" });
  const track = Object.assign(element(), {
    children: [], clientWidth: 100, scrollLeft: 0, scrollWidth: 100,
    appendChild(card) { this.children.push(card); this.scrollWidth = 200; },
    querySelectorAll: selector => selector === unboundTickets ? [link] : [],
  });
  const box = Object.assign(element({ "data-more": "/kartochki-afishi" }), {
    classList: { add() {} },
    querySelector: selector => selector === "[data-ecarousel-track]" ? track : element(),
  });
  const holder = { querySelectorAll: () => [link] };
  const fetch = async () => ({ ok: true, text: async () => "<article class=ecard></article>" });
  const { scripts, sessions, ready } = startSite([], { carousel: { box, holder, fetch } });
  assert.equal(scripts.length, 0);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(scripts.length, 1);
  assert.equal(click(link), true);
  ready();
  assert.equal(click(link), false);
  assert.deepEqual(sessions, ["dynamic"]);
});

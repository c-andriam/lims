"use strict";
const assert = require("assert");
const fs = require("fs");
const vm = require("vm");
const path = require("path");
const script = fs.readFileSync(path.join(__dirname, "../browser/resources/dashboard.js"), "utf8");

function simulate(permitted, active) {
  const url = "https://example.invalid/senaite/@@trimeta-inventory";
  const nodes = {};
  const list = {
    children: [],
    insertBefore(item, next) {
      assert.strictEqual(next, nodes["trimeta-dashboard-link"].nextSibling);
      this.children.push(item);
      nodes[item.id] = item;
    }
  };
  nodes["trimeta-dashboard-link"] = {parentNode: list, nextSibling: {}};
  const document = {
    readyState: "complete",
    getElementById: id => nodes[id],
    querySelector: sel => sel === "#sidebar ul.nav.navbar-nav" ? list : null,
    querySelectorAll: () => [],
    createElement: tag => ({
      tag, setAttribute(key, value) { this[key] = value; },
      appendChild(child) { this.child = child; }
    })
  };
  const window = {
    TRIMETA_DASHBOARD: {url: "/senaite/trimeta-dashboard", inventory: permitted ? url : ""},
    location: new URL(active ? url + "?tab=places" : "https://example.invalid/senaite/")
  };
  for (let i = 0; i < 2; i++) vm.runInNewContext(script, {document, window, URL});
  assert.strictEqual(list.children.length, permitted ? 1 : 0);
  if (!permitted) return;
  const item = list.children[0];
  assert.strictEqual(item.tag, "li");
  assert.strictEqual(item.child.href, url);
  assert.strictEqual(item.child["aria-label"], "Stock et inventaire");
  assert.strictEqual(item.child["aria-current"], active ? "page" : undefined);
  assert(item.child.innerHTML.includes('class="node-icon"'));
  assert(item.child.innerHTML.includes('<svg width="16" height="16"'));
  assert(item.child.innerHTML.includes('class="node-title"'));
}

simulate(false, false);
simulate(true, false);
simulate(true, true);
console.log("[PASS] Inventory sidebar placement, icon, visibility, active state and no duplicate");

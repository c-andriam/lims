// Keep POST forms outside SENAITE workflow forms and React's table.
(function (root) {
  "use strict";
  function scope(form, listing) {
    if (/-analyses_(classic|transposed)_view$/.test(listing)) return "worksheet";
    if (/_lab_analyses$/.test(form)) return "lab";
    if (/_field_analyses$/.test(form)) return "field";
    if (form === "samples" || form === "trimeta_dashboard") return "selection";
    if (["batches", "list_clientsfolder", "contacts"].indexOf(form) >= 0) return form;
    return null;
  }
  if (typeof module !== "undefined") module.exports = scope;
  if (!root.document) return;
  var doc = root.document, script = doc.currentScript;
  var token = script.dataset.bulkToken;
  var kinds = script.dataset.kinds.split(" ");
  var names = {batches: "Séries", contacts: "Contacts", list_clientsfolder: "Clients",
    samples: "Échantillons", supply: "Consommables", equipment: "Matériel", places: "Emplacements"};
  function element(tag, cls, text) {
    var node = doc.createElement(tag);
    node.className = cls;
    if (text) node.textContent = text;
    return node;
  }
  function button(cls, text, fn) {
    var node = element("button", cls, text);
    node.type = "button";
    node.addEventListener("click", fn);
    return node;
  }
  function formFor(kind, table) {
    var selected = kind === "selection";
    var form = element("form", "mb-2");
    form.method = "post";
    form.enctype = "multipart/form-data";
    form.action = selected ? script.dataset.base + "/@@trimeta-selected-samples" :
      script.dataset.target + "/@@trimeta-bulk-create";
    form.dataset.kind = kind;
    function hidden(name, value) {
      var input = element("input", "");
      input.type = "hidden"; input.name = name; input.value = value;
      form.appendChild(input);
      return input;
    }
    hidden("_authenticator", token);
    hidden("kind", kind);
    var caption = selected ? "Modifier la sélection" : "Créer · " + names[kind];
    form.appendChild(element("strong", "d-block mb-1", caption));
    var exportBtn = element("button", "btn btn-outline-secondary btn-sm", "Gabarit Excel");
    exportBtn.name = "task"; exportBtn.value = "export";
    form.appendChild(exportBtn);
    var file = element("input", "my-1 mw-100");
    file.type = "file"; file.name = "workbook"; file.accept = ".xlsx";
    file.setAttribute("aria-label", caption);
    form.appendChild(file);
    var importBtn = element("button", "btn btn-primary btn-sm", "Importer");
    importBtn.name = "task"; importBtn.value = "import";
    form.appendChild(importBtn);
    if (selected) {
      var uids = hidden("selection", "");
      var error = element("div", "text-danger");
      error.setAttribute("role", "alert");
      form.appendChild(error);
      form.addEventListener("submit", function (event) {
        var ids = [];
        table.querySelectorAll('input[name="uids:list"]:checked:enabled').forEach(function (box) {
          if (box.getClientRects().length) ids.push(box.value);
        });
        error.textContent = !ids.length || ids.length > 50 ? "Cochez de 1 à 50 fiches du même client." : "";
        if (error.textContent) event.preventDefault();
        uids.value = ids.join(" ");
      });
    }
    return form;
  }
  function controls(bar, key, table, native, panel, types) {
    if (bar.querySelector(".trimeta-import")) return;
    var cls = native ? native.className : "btn btn-outline-secondary";
    var dialog = element("dialog", "trimeta-exchange border rounded shadow p-3");
    dialog.style.cssText = "width:32rem;max-width:94vw;max-height:85vh;overflow:auto";
    var title = element("h3", "h5 mb-3");
    var close = button("btn btn-sm btn-link float-right", "Fermer", function () { dialog.close(); });
    dialog.appendChild(close);
    dialog.appendChild(title);
    var original;
    if (native) {
      native.style.display = "none";
      original = button("btn btn-outline-secondary btn-sm mb-3", "Tableau actuel", function () {
        dialog.close(); native.click();
      });
      dialog.appendChild(original);
    }
    types.forEach(function (kind) { dialog.appendChild(formFor(kind, table)); });
    if (panel) {
      panel.hidden = true;
      panel.querySelector("summary").hidden = true;
      panel.open = true;
      dialog.appendChild(panel);
      panel.hidden = false;
    }
    var owner = bar.closest("#trimeta-stock") || doc.body;
    owner.appendChild(dialog);
    function open(action) {
      var importing = action === "import";
      title.textContent = importing ? "Importation" : "Exportation";
      dialog.setAttribute("aria-label", title.textContent);
      if (original) {
        original.hidden = importing;
        original.disabled = native.disabled;
      }
      dialog.querySelectorAll("form button[value]").forEach(function (btn) {
        btn.hidden = btn.value !== action;
        btn.disabled = btn.hidden;
      });
      dialog.querySelectorAll("input[type=file]").forEach(function (input) {
        input.hidden = !importing;
        input.required = importing;
        input.disabled = !importing;
        input.value = "";
      });
      dialog.showModal();
    }
    [["export", "Exportation"], ["import", "Importation"]].forEach(function (entry) {
      var btn = button(cls + " trimeta-" + entry[0], entry[1], function () { open(entry[0]); });
      btn.setAttribute("aria-haspopup", "dialog");
      btn.dataset.scope = key;
      bar.appendChild(btn);
    });
    dialog.trimetaBar = bar;
  }
  function standalone(target, key, panel, types) {
    var bar = element("div", "btn-group btn-group-sm");
    var wrap = element("div", "d-flex justify-content-end mb-2");
    wrap.appendChild(bar);
    target.parentNode.insertBefore(wrap, target);
    controls(bar, key, null, null, panel, types);
  }
  function attach() {
    doc.querySelectorAll("dialog.trimeta-exchange").forEach(function (dialog) {
      if (dialog.trimetaBar.isConnected) return;
      var panel = dialog.querySelector("details");
      if (panel) { panel.hidden = true; doc.body.appendChild(panel); }
      dialog.remove();
    });
    doc.querySelectorAll("[data-listing_identifier]").forEach(function (table) {
      var key = scope(table.dataset.form_id, table.dataset.listing_identifier);
      if (!key) return;
      var bar = table.querySelector(".pagination-controls .input-group-append");
      if (!bar || bar.querySelector(".trimeta-import")) return;
      var native = bar.querySelector("button:last-of-type");
      if (!native || !/export/i.test(native.textContent)) return;
      var types = [];
      if (key === "selection" && token) types.push("selection");
      var kind = key === "selection" ? "samples" : key;
      if (kinds.indexOf(kind) >= 0) types.push(kind);
      var panel = doc.getElementById("trimeta-import-" + key);
      if (!panel && !types.length) return;
      controls(bar, key, table, native, panel, types);
    });
  }
  function start() {
    ["stock", "samples"].forEach(function (key) {
      var panel = doc.getElementById("trimeta-import-" + key);
      if (panel) standalone(panel, key, panel, []);
    });
    doc.querySelectorAll("[data-trimeta-kind]").forEach(function (node) {
      var kind = node.dataset.trimetaKind;
      if (kinds.indexOf(kind) >= 0) standalone(node, kind, null, [kind]);
    });
    var pending = false;
    new MutationObserver(function () {
      if (pending) return;
      pending = true;
      root.requestAnimationFrame(function () { pending = false; attach(); });
    }).observe(doc.body, {childList: true, subtree: true});
    attach();
  }
  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", start);
  else start();
}(typeof window === "undefined" ? {} : window));

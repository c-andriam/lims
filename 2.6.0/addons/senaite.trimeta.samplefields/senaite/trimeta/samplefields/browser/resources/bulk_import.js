// Import controls stay outside React's form. Never submit its workflow fields.
(function (root) {
  "use strict";
  function scope(form, listing) {
    if (/-analyses_(classic|transposed)_view$/.test(listing)) return "worksheet";
    if (/_lab_analyses$/.test(form)) return "lab";
    if (/_field_analyses$/.test(form)) return "field";
    if (form === "samples") return "selection";
    return null;
  }
  if (typeof module !== "undefined") module.exports = scope;
  if (!root.document) return;
  var doc = root.document;
  var script = doc.currentScript;
  var token = script && script.getAttribute("data-bulk-token");
  function selectionPanel(table) {
    if (!token || !table.querySelector('input[name="uids:list"]')) return null;
    if (table.trimetaPanel && table.trimetaPanel.isConnected) return table.trimetaPanel;
    var anchor = table.closest("form") || table;
    var panel = doc.createElement("details");
    panel.id = "trimeta-import-selection-" + doc.querySelectorAll(".trimeta-selection").length;
    panel.className = "mb-2 trimeta-selection";
    panel.innerHTML = '<summary>Excel — Exporter / Importer la sélection</summary>' +
      '<p>Cocher les mêmes fiches visibles pour les deux opérations. Un client par lot, 50 fiches maximum. ' +
      'Modifier les cases jaunes au format texte. Une case vide conserve la valeur.</p>' +
      '<form method="post" enctype="multipart/form-data">' +
      '<input type="hidden" name="_authenticator"><input type="hidden" name="selection">' +
      '<button type="submit" class="btn btn-secondary" name="task" value="export">Exporter le modèle Excel</button> ' +
      '<input type="file" name="workbook" accept=".xlsx" aria-label="Classeur Excel">' +
      '<button type="submit" class="btn btn-primary" name="task" value="import">Importer / Import</button>' +
      '<p role="alert"></p></form>';
    var form = panel.querySelector("form");
    form.action = script.getAttribute("data-base") + "/@@trimeta-selected-samples";
    form.elements.namedItem("_authenticator").value = token;
    form.addEventListener("submit", function (event) {
      var uids = [];
      table.querySelectorAll('input[type="checkbox"][name="uids:list"]:checked:enabled').forEach(function (box) {
        if (box.getClientRects().length) uids.push(box.value);
      });
      var error = "";
      if (!uids.length || uids.length > 50) error = "Cochez de 1 à 50 fiches visibles.";
      if (event.submitter && event.submitter.value === "import" &&
          !form.elements.namedItem("workbook").files.length) error = "Sélectionnez le classeur à importer.";
      form.querySelector("[role=alert]").textContent = error;
      if (error) event.preventDefault();
      form.elements.namedItem("selection").value = uids.join(" ");
    });
    anchor.parentNode.insertBefore(panel, anchor);
    table.trimetaPanel = panel;
    return panel;
  }
  function attach() {
    doc.querySelectorAll("[data-listing_identifier]").forEach(function (table) {
      var key = scope(table.getAttribute("data-form_id"), table.getAttribute("data-listing_identifier"));
      var panel = key === "selection" ? selectionPanel(table) : key && doc.getElementById("trimeta-import-" + key);
      if (!panel) return;
      table.querySelectorAll(".pagination-controls").forEach(function (bar) {
        if (bar.querySelector(".trimeta-import")) return;
        var btn = doc.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-sm btn-outline-primary ml-2 trimeta-import";
        btn.textContent = "Importer / Import";
        btn.setAttribute("aria-controls", panel.id);
        btn.addEventListener("click", function () {
          panel.open = true;
          panel.scrollIntoView({block: "center"});
          panel.querySelector("input[type=file]").focus({preventScroll: true});
        });
        bar.appendChild(btn);
      });
    });
  }
  function start() {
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

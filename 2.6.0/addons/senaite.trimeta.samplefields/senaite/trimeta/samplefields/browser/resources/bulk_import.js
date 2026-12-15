// Import controls stay outside React's form. Never submit its workflow fields.
(function (root) {
  "use strict";
  function scope(form, listing) {
    if (/-analyses_(classic|transposed)_view$/.test(listing)) return "worksheet";
    if (/_lab_analyses$/.test(form)) return "lab";
    if (/_field_analyses$/.test(form)) return "field";
    if (form === "samples" || form === "trimeta_dashboard") return "selection";
    return null;
  }
  if (typeof module !== "undefined") module.exports = scope;
  if (!root.document) return;
  var doc = root.document;
  function attach() {
    doc.querySelectorAll("[data-listing_identifier]").forEach(function (table) {
      var key = scope(table.getAttribute("data-form_id"), table.getAttribute("data-listing_identifier"));
      var panel = key && doc.getElementById("trimeta-import-" + key);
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

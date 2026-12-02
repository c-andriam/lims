// SENAITE 2.6 retire la virgule, le signe et l'exposant des champs AT.
// Conserver la saisie: le serveur reste responsable de sa validation.
(function (root) {
  "use strict";
  function normalizeDecimal(value) {
    // Un seul separateur decimal. Une saisie ambigue doit etre refusee
    // par le serveur, jamais convertie en une valeur plausible et fausse.
    if (value.indexOf(".") === -1 && (value.match(/,/g) || []).length === 1) {
      return value.replace(",", ".");
    }
    return value;
  }
  // Fiche principale uniquement. Les autres formulaires et les resultats
  // conservent le comportement existant.
  var sampleFields = ["ReceptionWeight", "QuantityReceived", "QuantityUnderAnalysis",
    "TechSampleWeight", "MemberDiscount", "PodLength"];
  function displayDecimal(value, pad) {
    if (!/^[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)$/.test(value)) {
      return value;
    }
    value = value.replace(".", ",");
    if (!pad || /,$/.test(value)) { return value; }
    var parts = value.split(",");
    var fraction = parts[1] || "";
    while (fraction.length < 2) { fraction += "0"; }
    return parts[0] + "," + fraction;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = normalizeDecimal;
    module.exports.displayDecimal = displayDecimal;
  }
  if (!root.document) { return; }
  function isDecimal(input) {
    return input && input.tagName === "INPUT" && input.type === "text" &&
      (input.closest(".ArchetypesDecimalWidget") || /:float(?:$|\b)/.test(input.name));
  }
  function isSampleDecimal(input) {
    if (!isDecimal(input) || !input.closest("#senaite-sampleheader-form")) {
      return false;
    }
    var cell = input.closest("[data-trimeta-field]");
    return cell && sampleFields.indexOf(cell.getAttribute("data-trimeta-field")) !== -1 &&
      input.name === cell.getAttribute("data-trimeta-field");
  }
  function localize(input, pad) {
    if (isSampleDecimal(input)) {
      input.value = displayDecimal(input.value, pad);
      input.setAttribute("inputmode", "decimal");
    }
  }
  function initSampleDecimals() {
    var inputs = root.document.querySelectorAll("#senaite-sampleheader-form input");
    for (var i = 0; i < inputs.length; i++) { localize(inputs[i], true); }
  }
  if (root.document.readyState === "loading") {
    root.document.addEventListener("DOMContentLoaded", initSampleDecimals);
  } else {
    initSampleDecimals();
  }
  root.document.addEventListener("blur", function (event) {
    localize(event.target, true);
  }, true);
  root.document.addEventListener("input", function (event) {
    if (!isDecimal(event.target)) { return; }
    var input = event.target;
    var value = isSampleDecimal(input) ? displayDecimal(input.value, false) : normalizeDecimal(input.value);
    if (input.value !== value) {
      var start = input.selectionStart;
      var end = input.selectionEnd;
      input.value = value;
      input.setSelectionRange(start, end);
    }
    input.setAttribute("inputmode", "decimal");
  }, true);
  root.document.addEventListener("keyup", function (event) {
    if (isDecimal(event.target)) {
      // Bloque uniquement le filtre keyup destructeur delegue sur body.
      // Les evenements input/change/blur et la validation AT restent actifs.
      event.stopPropagation();
    }
  }, true);
})(typeof window === "undefined" ? {} : window);

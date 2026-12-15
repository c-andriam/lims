"use strict";
const assert = require("assert");
const scope = require("../browser/resources/bulk_import.js");
for (const layout of ["classic", "transposed"]) {
  assert.strictEqual(scope("", "Analysis-analyses_" + layout + "_view"), "worksheet");
}
for (const point of ["lab", "field"]) {
  assert.strictEqual(scope("SYN-01_" + point + "_analyses", ""), point);
}
assert.strictEqual(scope("samples", "AnalysisRequest-samples"), "selection");
for (const form of ["trimeta_dashboard", "SYN-01_qc_analyses", "reports", "invoice", "auditlog"]) {
  assert.strictEqual(scope(form, ""), null);
}
console.log("10 bulk import routing checks passed");

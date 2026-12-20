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
assert.strictEqual(scope("trimeta_dashboard", ""), "selection");
for (const form of ["batches", "list_clientsfolder", "contacts"]) assert.strictEqual(scope(form, ""), form);
for (const form of ["SYN-01_qc_analyses", "reports", "invoice", "auditlog"]) {
  assert.strictEqual(scope(form, ""), null);
}
console.log("13 bulk import routing checks passed");

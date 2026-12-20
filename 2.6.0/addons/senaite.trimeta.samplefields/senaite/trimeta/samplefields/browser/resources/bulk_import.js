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
  var names = {reception: "Échantillons", repetitions: "Répétitions", audit: "Audits", corrective: "Actions correctives", reference: "Fiches", batches: "Séries", contacts: "Contacts", list_clientsfolder: "Clients",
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
    if (kind === "corrective") hidden("audit_id", doc.querySelector('[data-trimeta-kind="corrective"]').dataset.parent);
    var caption = kind === "repetitions" ? "Répétitions" : selected ? "Modifier la sélection" : (kind === "samples" ? "Créer · " : "") + names[kind];
    form.appendChild(element("strong", "d-block mb-1", caption));
    var exportBtn = element("button", "btn btn-outline-secondary btn-sm", "Gabarit Excel");
    exportBtn.name = "task"; exportBtn.value = "export";
    form.appendChild(exportBtn);
    if (!selected && kind !== "samples" && kind !== "repetitions") {
      var range = element("select", "custom-select custom-select-sm mb-2");
      range.name = "excel_page";
      range.setAttribute("aria-label", "Contenu du gabarit · " + names[kind]);
      function resetOptions() {
        range.options.length = 0;
        range.add(new Option("Fiches existantes", "1"));
        range.add(new Option("Gabarit vierge", "0"));
      }
      resetOptions();
      form.insertBefore(range, exportBtn);
      exportBtn.className = "btn btn-outline-secondary btn-sm btn-block mb-2";
      form.loadRanges = function () {
        resetOptions();
        var data = new FormData();
        data.set("_authenticator", token);
        data.set("kind", kind);
        data.set("task", "ranges");
        if (kind === "corrective") data.set("audit_id", form.elements.audit_id.value);
        fetch(form.action, {method: "POST", body: data, credentials: "same-origin"})
          .then(function (response) {
            if (!response.ok) throw new Error();
            return response.json();
          }).then(function (info) {
            if (!Number.isInteger(info.count) || !Number.isInteger(info.size) || info.size < 1) return;
            var choice = range.value;
            if (info.count === 0) {
              range.value = "0";
              range.hidden = true;
              return;
            }
            if (info.count <= info.size) return;
            range.options.length = 0;
            for (var start = 0; start < info.count; start += info.size) {
              range.add(new Option("Fiches " + (start + 1) + " à " + Math.min(start + info.size, info.count),
                String(start / info.size + 1)));
            }
            range.add(new Option("Gabarit vierge", "0"));
            range.value = choice;
          }).catch(function () {
            range.options[0].text = "Premières fiches";
          });
      };
    }
    var file = element("input", "my-1 mw-100");
    file.type = "file"; file.name = "workbook"; file.accept = ".xlsx";
    file.setAttribute("aria-label", caption);
    form.appendChild(file);
    var importBtn = element("button", "btn btn-primary btn-sm", "Importer");
    importBtn.name = "task"; importBtn.value = "import";
    form.appendChild(importBtn);
    if (kind === "samples") {
      var feedback = element("div", "text-danger small mt-2");
      feedback.setAttribute("role", "alert");
      form.appendChild(feedback);
      form.addEventListener("submit", function (event) {
        if (event.submitter !== exportBtn || (form.elements.sample_mode &&
            form.elements.sample_mode.value === "existing")) return;
        event.preventDefault();
        var body = new FormData(form);
        body.set("task", "export");
        body.set("download", "inline");
        feedback.textContent = "";
        exportBtn.disabled = true;
        fetch(form.action, {method: "POST", body: body, credentials: "same-origin"})
          .then(function (response) {
            if (response.status === 422) return response.json().then(function (result) {
              feedback.textContent = result.error;
            });
            if (!response.ok || !(response.headers.get("Content-Type") || "").includes("spreadsheetml.sheet")) {
              throw new Error();
            }
            return response.blob().then(function (blob) {
              var link = element("a", "");
              link.href = URL.createObjectURL(blob);
              link.download = "Trimeta-samples.xlsx";
              form.appendChild(link);
              link.click();
              link.remove();
              root.setTimeout(function () { URL.revokeObjectURL(link.href); }, 30000);
            });
          }).catch(function () {
            feedback.textContent = "Téléchargement impossible. Vérifiez votre session et réessayez.";
          }).finally(function () {
            if (!form.elements.sample_mode || form.elements.sample_mode.value === "new") {
              exportBtn.disabled = exportBtn.hidden;
            }
          });
      });
      form.addEventListener("change", function () { feedback.textContent = ""; });
    }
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
  function sampleChoices(form) {
    var group = element("fieldset", "mb-2");
    var submit = form.querySelector("button[value=export]");
    function picker(name, label) {
      var input = element("select", "custom-select custom-select-sm mb-2");
      input.name = name;
      input.setAttribute("aria-label", label);
      group.appendChild(input);
      return input;
    }
    var mode = picker("sample_mode", "Contenu du gabarit");
    mode.add(new Option("Nouveaux échantillons", "new"));
    mode.add(new Option("Fiches existantes", "existing"));
    var client = picker("sample_client", "Client");
    var range = picker("sample_range", "Échantillons");
    var status = element("small", "text-muted d-block");
    status.setAttribute("role", "status");
    group.appendChild(status);
    form.insertBefore(group, submit);
    var revision = 0;
    function load(task, callback) {
      var id = ++revision;
      var data = new FormData();
      data.set("_authenticator", token);
      data.set("kind", "samples");
      data.set("task", task);
      data.set("sample_client", client.value);
      submit.disabled = true;
      status.textContent = "Chargement…";
      fetch(form.action, {method: "POST", body: data, credentials: "same-origin"})
        .then(function (response) {
          if (!response.ok) throw new Error();
          return response.json();
        }).then(function (result) {
          if (revision !== id) return;
          status.textContent = "";
          callback(result);
        }).catch(function () {
          if (revision === id) status.textContent = "Chargement impossible. Rouvrez la fenêtre.";
        });
    }
    function ranges() {
      revision++;
      range.hidden = true;
      range.options.length = 0;
      status.textContent = "";
      submit.disabled = true;
      if (!client.value) return;
      load("sample_ranges", function (result) {
        if (!result.count) {
          status.textContent = "Aucun échantillon modifiable pour ce client.";
          return;
        }
        for (var i = 0; i < result.count; i += result.size) {
          range.add(new Option("Fiches " + (i + 1) + " à " + Math.min(i + result.size, result.count),
            String(1 + i / result.size)));
        }
        range.hidden = result.count <= result.size;
        submit.disabled = false;
      });
    }
    function change() {
      revision++;
      var existing = mode.value === "existing";
      status.textContent = "";
      client.hidden = !existing;
      range.hidden = true;
      client.options.length = range.options.length = 0;
      submit.disabled = existing;
      if (!existing) return;
      client.add(new Option("Choisir un client", ""));
      load("clients", function (labels) {
        labels.forEach(function (label) {
          client.add(new Option(label[0], label[1]));
        });
        if (labels.length === 1) {
          client.selectedIndex = 1;
          ranges();
        } else if (!labels.length) status.textContent = "Aucun client disponible.";
      });
    }
    client.addEventListener("change", ranges);
    mode.addEventListener("change", change);
    form.resetChoices = function (importing) {
      revision++;
      group.hidden = group.disabled = importing;
      mode.value = "new";
      if (!importing) change();
    };
  }
  function receptionRows(form) {
    var rows = [["Champ"]];
    form.querySelectorAll("tr.ar-table-row[fieldname]").forEach(function (row) {
      var cells = row.querySelectorAll("td.sample-column");
      if (!cells.length || !row.getClientRects().length) return;
      var values = [row.getAttribute("fieldlabel") || row.getAttribute("fieldname")];
      cells.forEach(function (cell, index) {
        if (rows[0].length <= index + 1) rows[0].push("Échantillon " + (index + 1));
        var parts = [];
        cell.querySelectorAll("input,select,textarea").forEach(function (input) {
          if (/^(hidden|submit|button|password|file|reset)$/.test(input.type)) return;
          if (/^(radio|checkbox)$/.test(input.type) && !input.checked) return;
          var value = input.tagName === "SELECT" ?
            Array.from(input.selectedOptions).filter(function (o) { return o.value; })
              .map(function (o) { return o.text; }).join(", ") : input.value;
          if (value) parts.push(value);
        });
        values.push(parts.join(" "));
      });
      rows.push(values);
    });
    return rows;
  }
  function displayedRows(table, key) {
    if (key === "reception") return receptionRows(table);
    var grid = [];
    var source = table && table.querySelector("table");
    if (!source && key === "stock") source = doc.querySelector("#trimeta-stock .stock-items");
    if (!source && key === "places") source = doc.querySelector(".stock-locations table");
    if (!source && (key === "audit" || key === "corrective")) source = doc.querySelector("#content-core table, #content table");
    if (source) {
      Array.from(source.rows).forEach(function (row) {
        if (!row.getClientRects().length || row.querySelector(".stock-panel")) return;
        var values = Array.from(row.cells).filter(function (cell) {
          return cell.getClientRects().length && !cell.querySelector('input[name="uids:list"]') &&
            !(cell.tagName === "TH" && cell.querySelector('input[type=checkbox]') && !cell.innerText.trim());
        }).map(function (cell) {
          var input = cell.querySelector('input:not([type=hidden]):not([type=checkbox]),textarea,select');
          if (input && input.getClientRects().length) return input.tagName === "SELECT" ?
            Array.from(input.selectedOptions).map(function (o) { return o.text; }).join(", ") : input.value;
          return cell.innerText.trim();
        });
        if (values.length && values.some(Boolean)) grid.push(values);
      });
    } else {
      var form = doc.querySelector(key === "repetitions" ? "#trimeta-repetitions-form" : key === "samples" ? "#senaite-sampleheader" : "#trimeta-stock form[method=post]");
      if (form) {
        grid.push(["Champ", "Valeur"]);
        form.querySelectorAll("input,select,textarea").forEach(function (input) {
          if (!input.getClientRects().length || /^(hidden|submit|button|password|file)$/.test(input.type)) return;
          var label = input.labels && input.labels[0];
          var value = input.tagName === "SELECT" ? Array.from(input.selectedOptions).map(function (o) { return o.text; }).join(", ") : input.value;
          grid.push([label ? label.textContent.trim() : input.name, value]);
        });
      }
    }
    return grid;
  }
  function download(table, key) {
    var form = element("form", "");
    form.action = script.dataset.target + "/@@trimeta-bulk-create";
    form.method = "post";
    var data = {_authenticator: token, task: "report", grid: JSON.stringify(displayedRows(table, key))};
    Object.keys(data).forEach(function (name) {
      var input = element("input", "");
      input.type = "hidden"; input.name = name; input.value = data[name]; form.appendChild(input);
    });
    doc.body.appendChild(form);
    form.submit();
    form.remove();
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
    if (native) native.style.display = "none";
    var options = element("div", "");
    var content = element("div", "");
    options.appendChild(button("btn btn-outline-secondary btn-block mb-2", "Gabarit à remplir", function () {
      options.hidden = true;
      content.hidden = false;
      var buttons = content.querySelectorAll("button[value=export]:not([hidden])");
      if (buttons.length === 1 && !content.querySelector("textarea")) {
        buttons[0].click();
      } else if (buttons.length) buttons[0].focus();
    }));
    var report = button("btn btn-outline-secondary btn-block", "Tableau Excel", function () {
      download(table, key);
      dialog.close();
    });
    options.appendChild(report);
    dialog.appendChild(options);
    dialog.appendChild(content);
    var direct = types.length === 1 && !panel && types[0] !== "selection" &&
      types[0] !== "samples" && types[0] !== "repetitions";
    types.forEach(function (kind) { content.appendChild(formFor(kind, table)); });
    if (panel) {
      panel.querySelector("summary").hidden = true;
      panel.open = true;
      content.appendChild(panel);
      panel.hidden = false;
    }
    if (key === "reception") {
      direct = true;
      var exchange = content.querySelector("form");
      sampleChoices(exchange);
      var dirty = false;
      function changed(event) {
        if (event.isTrusted && event.target.closest("table.ar-table")) dirty = true;
      }
      table.addEventListener("input", changed);
      table.addEventListener("change", changed);
      exchange.addEventListener("submit", function (event) {
        if (dirty && !exchange.querySelector("input[type=file]").disabled &&
            !root.confirm("L’importation quittera ce formulaire. Les saisies non enregistrées seront perdues. Continuer ?")) {
          event.preventDefault();
        }
      });
    }
    if (direct) {
      content.querySelector("button[value=export]").textContent = "Gabarit à remplir";
      content.querySelector("button[value=export]").className = "btn btn-primary btn-block mb-2";
      content.querySelector("strong").remove();
      options.firstElementChild.remove();
      dialog.insertBefore(content, options);
    }
    var owner = key === "stock" ? bar.closest("#trimeta-stock") : doc.body;
    owner.appendChild(dialog);
    function open(action) {
      var importing = action === "import";
      title.textContent = (importing ? "Importation" : "Exportation") + (direct ? " · " + names[key] : "");
      dialog.setAttribute("aria-label", importing ? "Importation" : "Exportation");
      dialog.querySelectorAll('form[data-kind=samples] [role="alert"]').forEach(function (el) { el.textContent = ""; });
      options.hidden = importing;
      content.hidden = !importing && !direct;
      report.disabled = !displayedRows(table, key).length;
      if (!direct) options.firstElementChild.disabled = !content.querySelector("button[value=export]");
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
      dialog.querySelectorAll("select[name=excel_page]").forEach(function (range) {
        range.hidden = importing;
        range.disabled = importing;
        if (!importing) range.form.loadRanges();
      });
      if (key === "reception") content.querySelector("form").resetChoices(importing);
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
    var form = doc.getElementById("analysisrequest_add_form");
    if (form && token && kinds.indexOf("samples") >= 0 && !form.querySelector(".trimeta-reception")) {
      var cancel = form.querySelector("[name=cancel_button]");
      if (cancel && form.querySelector("table.ar-table")) {
        var bar = element("span", "trimeta-reception btn-group btn-group-sm float-right ml-2");
        bar.setAttribute("role", "group");
        bar.setAttribute("aria-label", "Excel · Échantillons");
        cancel.parentNode.insertBefore(bar, cancel.nextSibling);
        controls(bar, "reception", form, null, null, ["samples"]);
      }
    }
    doc.querySelectorAll("[data-listing_identifier]").forEach(function (table) {
      var key = scope(table.dataset.form_id, table.dataset.listing_identifier);
      if (!key && kinds.indexOf("reference") >= 0 && doc.querySelectorAll("[data-listing_identifier]").length === 1) key = "reference";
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
    if (kinds.indexOf("journal") >= 0 && !doc.getElementById("trimeta-operations")) {
      var nav = doc.querySelector("#portal-breadcrumbs, .breadcrumb, #content-core");
      if (nav) {
        var link = element("a", "btn btn-sm btn-outline-secondary ml-auto", "Journal des opérations");
        link.href = script.dataset.base + "/@@trimeta-excel-log";
        link.id = "trimeta-journal-link";
        if (nav.id === "content-core") nav.insertBefore(link, nav.firstChild);
        else nav.appendChild(link);
      }
    }
    ["stock", "samples"].forEach(function (key) {
      var panel = doc.getElementById("trimeta-import-" + key);
      if (!panel) return;
      if (key === "stock") {
        var creation = ["supply", "equipment"].filter(function (kind) {
          return kinds.indexOf(kind) >= 0;
        });
        if (panel.dataset.count === "0") {
          panel.hidden = true;
          if (creation.length) standalone(panel, key, null, creation);
        } else {
          standalone(panel, key, panel, creation);
        }
      } else standalone(panel, key, panel, []);
    });
    doc.querySelectorAll("[data-trimeta-kind]").forEach(function (node) {
      var kind = node.dataset.trimetaKind;
      if (kinds.indexOf(kind) >= 0) standalone(node, kind, null, [kind]);
    });
    ["lab", "field", "worksheet"].forEach(function (key) {
      var panel = doc.getElementById("trimeta-import-" + key);
      if (panel) panel.hidden = true;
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

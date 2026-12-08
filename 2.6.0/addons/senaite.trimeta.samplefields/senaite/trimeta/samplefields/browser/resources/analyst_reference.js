/* TRIMETA - bridge for the native SENAITE ReferenceWidget. */
(function () {
  "use strict";

  var pending = new Set();

  function registry() {
    return window.senaite &&
      window.senaite.core &&
      window.senaite.core.widgets;
  }

  function initializeWidgets() {
    var widgets = registry();

    if (!widgets) {
      return;
    }

    document.querySelectorAll(
      ".trimeta-inline-analyst"
    ).forEach(function (container) {
      var root = container.querySelector(
        ".senaite-uidreference-widget-input"
      );

      if (!root) {
        return;
      }

      var instance = widgets[root.id];

      if (!instance || instance.root_el !== root) {
        document.body.dispatchEvent(
          new CustomEvent("datagrid:row_added", {
            detail: { row: container }
          })
        );
      }
    });
  }

  function restore(instance, root, previous, records) {
    root.setAttribute("data-records", records);

    instance.set_values(
      previous ? [previous] : [],
      {
        silent: true,
        sync: false
      }
    );
  }

  function synchronizeRow(container, root, instance, selected) {
    var table = container.closest(".ajax-contents-table");
    var listing = table && window.listings &&
      window.listings[table.dataset.form_id];

    var uid = root.id.replace(/^trimeta-analyst-/, "");

    var records = {};

    if (selected) {
      var record = instance.state.records[selected];

      if (!record) {
        record = JSON.parse(
          root.getAttribute("data-records") || "{}"
        )[selected];
      }

      if (record) {
        records[selected] = record;
      }
    }

    root.setAttribute(
      "data-values",
      JSON.stringify(selected ? [selected] : [])
    );

    root.setAttribute("data-records", JSON.stringify(records));

    container.dataset.confirmedRecords = JSON.stringify(records);

    if (!listing) {
      return;
    }

    var clone = container.cloneNode(true);

    var nativeRoot = clone.querySelector(
      ".senaite-uidreference-widget-input"
    );

    nativeRoot.innerHTML = "";
    nativeRoot.removeAttribute("aria-busy");
    nativeRoot.style.pointerEvents = "";

    var title = selected && records[selected]
      ? records[selected].Title
      : "";

    listing.setState(function (state) {
      return {
        folderitems: state.folderitems.map(function (row) {
          if (row.uid !== uid) {
            return row;
          }

          var updated = Object.assign({}, row);

          updated.AssignedLabAnalyst = title;

          updated.replace = Object.assign({}, row.replace);

          updated.replace.AssignedLabAnalyst = clone.outerHTML;

          return updated;
        })
      };
    });
  }

  async function assign(event) {
    var target = event.target;

    if (!target || !target.closest || !event.detail) {
      return;
    }

    if (!target.matches("textarea.queryselectwidget-value")) {
      return;
    }

    var container = target.closest(".trimeta-inline-analyst");

    if (!container) {
      return;
    }

    var root = container.querySelector(
      ".senaite-uidreference-widget-input"
    );

    var widgets = registry();
    var instance = root && widgets && widgets[root.id];

    if (!instance) {
      return;
    }

    event.stopPropagation();

    var key = root.id;

    var previous = container.dataset.current || "";

    var requested = event.type === "deselect"
      ? ""
      : event.detail.value;

    if (typeof requested !== "string") {
      return;
    }

    if (requested && !/^[a-f0-9]{32}$/i.test(requested)) {
      return;
    }

    if (requested === previous || pending.has(key)) {
      return;
    }

    var status = container.querySelector(
      ".trimeta-analyst-status"
    );

    var records = container.dataset.confirmedRecords ||
      root.getAttribute("data-records") || "{}";

    pending.add(key);

    root.setAttribute("aria-busy", "true");
    root.style.pointerEvents = "none";

    if (document.activeElement &&
        root.contains(document.activeElement)) {
      document.activeElement.blur();
    }

    status.textContent = "Enregistrement...";
    status.className = "trimeta-analyst-status text-muted";

    try {
      var url = new URL(
        container.dataset.url,
        window.location.href
      );

      if (url.origin !== window.location.origin) {
        throw new Error("Invalid assignment origin");
      }

      var body = new URLSearchParams();

      body.set("trimeta_inline", "1");
      body.set("lab_analyst", requested);
      body.set("revision", container.dataset.revision);
      body.set("_authenticator", container.dataset.csrf);

      var response = await fetch(url.href, {
        method: "POST",
        credentials: "same-origin",
        redirect: "error",
        cache: "no-store",
        headers: {
          "Content-Type":
            "application/x-www-form-urlencoded;charset=UTF-8"
        },
        body: body.toString()
      });

      var result = await response.json();

      if (!response.ok ||
          result.saved !== true ||
          result.selected !== requested ||
          !result.revision) {
        throw new Error(result.error || "Assignment refused");
      }

      container.dataset.current = result.selected;
      container.dataset.revision = result.revision;

      container.dataset.confirmedRecords =
        root.getAttribute("data-records") || "{}";

      status.textContent = result.selected
        ? "Affectation enregistree"
        : "Affectation retiree";

      status.className = "trimeta-analyst-status text-success";

      synchronizeRow(
        container,
        root,
        instance,
        result.selected
      );

    } catch (error) {
      restore(instance, root, previous, records);

      status.textContent =
        "Enregistrement non confirme. Verifiez puis reessayez.";

      status.className = "trimeta-analyst-status text-danger";

      console.error("TRIMETA analyst assignment:", error);

    } finally {
      pending.delete(key);

      root.removeAttribute("aria-busy");
      root.style.pointerEvents = "";
    }
  }

  function scan() {
    document.querySelectorAll(
      ".trimeta-inline-analyst"
    ).forEach(function (container) {
      var root = container.querySelector(
        ".senaite-uidreference-widget-input"
      );

      if (root &&
          typeof container.dataset.confirmedRecords === "undefined") {
        container.dataset.confirmedRecords =
          root.getAttribute("data-records") || "{}";
      }
    });

    initializeWidgets();
  }

  function boot() {
    document.addEventListener("select", assign, true);
    document.addEventListener("deselect", assign, true);

    document.addEventListener("keydown", function (event) {
      var root = event.target.closest(
        ".senaite-uidreference-widget-input"
      );

      if (root && pending.has(root.id)) {
        event.preventDefault();
        event.stopPropagation();
      }
    }, true);

    new MutationObserver(scan).observe(document.body, {
      childList: true,
      subtree: true
    });

    window.addEventListener("load", scan);

    window.setTimeout(scan, 0);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
}());

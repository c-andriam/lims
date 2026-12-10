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

    status.textContent = "";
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

      status.textContent = "";

      status.className = "trimeta-analyst-status";

      synchronizeRow(
        container,
        root,
        instance,
        result.selected
      );

    } catch (error) {
      restore(instance, root, previous, records);

      status.textContent = "";

      if (typeof window.alert === "function") {
        window.alert("Affectation non enregistrée. Veuillez réessayer.");
      }

      status.className = "trimeta-analyst-status";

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


  function installPopupPositioning() {

    var styleId = "trimeta-analyst-popup-positioning";

    if (!document.getElementById(styleId)) {
      var popupStyle = document.createElement("style");
      popupStyle.id = styleId;

      popupStyle.textContent = `
        .trimeta-inline-analyst
        :has(> .queryselectwidget-results-table) {
          transform: none !important;
          translate: none !important;
          margin: 0 !important;
        }
      `;

      document.head.appendChild(popupStyle);
    }

    if (typeof window.requestAnimationFrame !== "function") {
      return;
    }

    var scheduled = false;
    var hidden = new WeakMap();

    function style(element, name, value) {
      if (element.style.getPropertyValue(name) !== value) {
        element.style.setProperty(name, value);
      }
    }

    function reposition() {
      scheduled = false;

      var width = document.documentElement.clientWidth;
      var height = document.documentElement.clientHeight;
      var margin = 8;
      var gap = 4;

      document.querySelectorAll(
        ".trimeta-inline-analyst .queryselectwidget-results-table"
      ).forEach(function (table) {
        var container = table.closest(".trimeta-inline-analyst");

        if (!container || !table.getClientRects().length) {
          return;
        }

        var input = container.querySelector(
          'input[type="text"], input[type="search"], input:not([type])'
        );

        if (!input) {
          return;
        }

        var popup = table;

        while (popup && popup !== container) {
          var position = getComputedStyle(popup).position;

          if (position === "absolute" || position === "fixed") {
            break;
          }

          popup = popup.parentElement;
        }

        if (!popup || popup === container) {
          return;
        }

        var anchor = input.getBoundingClientRect();
        var scroller = container.closest(".table-responsive");
        var bounds = scroller && scroller.getBoundingClientRect();

        var clipped =
          anchor.right <= 0 ||
          anchor.left >= width ||
          anchor.bottom <= 0 ||
          anchor.top >= height ||
          (bounds && (
            anchor.right <= bounds.left ||
            anchor.left >= bounds.right ||
            anchor.bottom <= bounds.top ||
            anchor.top >= bounds.bottom
          ));

        if (clipped) {
          if (!hidden.has(popup)) {
            hidden.set(popup, popup.style.visibility);
          }

          style(popup, "visibility", "hidden");
          return;
        }

        if (hidden.has(popup)) {
          style(popup, "visibility", hidden.get(popup));
          hidden.delete(popup);
        }

        var popupWidth = Math.max(
          1, Math.min(380, width - margin * 2)
        );

        style(popup, "position", "fixed");
        style(popup, "z-index", "10000");
        style(popup, "box-sizing", "border-box");
        style(popup, "width", popupWidth + "px");
        style(popup, "min-width", "0px");
        style(popup, "right", "auto");
        style(popup, "bottom", "auto");
        style(popup, "overflow-y", "auto");

        var below = Math.max(
          0, height - anchor.bottom - gap - margin
        );

        var above = Math.max(
          0, anchor.top - gap - margin
        );

        var desired = Math.min(240, popup.scrollHeight + 2);
        var openAbove = below < desired && above > below;

        var available = openAbove ? above : below;

        style(popup, "max-height",
          Math.floor(Math.min(240, available)) + "px"
        );

        var left = Math.max(
          margin,
          Math.min(anchor.right - popupWidth,
                   width - popupWidth - margin)
        );

        var top = openAbove
          ? anchor.top - popup.offsetHeight - gap
          : anchor.bottom + gap;

        style(popup, "left", Math.round(left) + "px");
        style(popup, "top",
          Math.round(Math.max(margin, top)) + "px"
        );
      });
    }

    function schedule() {
      if (!scheduled) {
        scheduled = true;
        window.requestAnimationFrame(reposition);
      }
    }

    document.addEventListener("click", schedule, true);
    document.addEventListener("input", schedule, true);
    document.addEventListener("scroll", schedule, true);
    window.addEventListener("resize", schedule);

    new MutationObserver(schedule).observe(document.body, {
      childList: true,
      subtree: true
    });

    schedule();
  }

  function boot() {
    installPopupPositioning();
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

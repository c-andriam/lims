(function () {
    "use strict";

    var records = new Map();
    var installed = new WeakSet();

    function rootOf(listing) {
        return listing.root_el;
    }

    function currentRow(listing, uid) {
        return listing.state.folderitems.find(function (row) {
            return row.uid === uid;
        });
    }

    function statusElement(listing) {
        var root = rootOf(listing);
        var status = root.parentElement.querySelector(
            ".trimeta-repetition-status"
        );

        if (!status) {
            status = document.createElement("div");
            status.className =
                "trimeta-repetition-status small my-2";

            status.setAttribute("role", "status");
            status.setAttribute("aria-live", "polite");

            root.parentElement.insertBefore(status, root);
        }

        return status;
    }

    function status(listing, message, type) {
        var element = statusElement(listing);

        element.className =
            "trimeta-repetition-status small my-2 text-" + type;

        element.textContent = message;
    }

    function outstanding(listing) {
        return Array.from(records.values()).filter(function (record) {
            return record.listing === listing;
        });
    }

    function editing(listing) {
        var element = document.activeElement;

        return element &&
            rootOf(listing).contains(element) &&
            element.matches(
                "input:not([type=checkbox]), textarea, [contenteditable=true]"
            );
    }

    function synchronize(record) {
        var listing = record.listing;
        var state = record.queue.state();

        if (state.active || state.pending.length ||
            state.blocked || !state.latest) {
            return;
        }

        // Do not replace an input while the user is typing.
        if (editing(listing)) {
            status(
                listing,
                "Enregistre. Resultat : " +
                (state.latest.folderitems[0].formatted_result || ""),
                "success"
            );

            return;
        }

        var latest = state.latest.folderitems[0];
        var current = currentRow(listing, record.uid);

        if (!current) {
            status(
                listing,
                "Valeurs enregistrees. Actualisez le tableau.",
                "warning"
            );

            return;
        }

        // Preserve unrelated native fields, including analyst assignment.
        var merged = Object.assign({}, current);

        var keys = Object.keys(state.latest.values);

        keys = keys.concat([
            "Result",
            "ResultCaptureDate",
            "DetectionLimitOperand"
        ]);

        keys.forEach(function (key) {
            merged[key] = latest[key];
        });

        merged.formatted_result =
            latest.formatted_result || "";

        merged.interimfields = latest.interimfields;
        merged.trimeta_autosave = latest.trimeta_autosave;

        [
            "before", "after", "replace",
            "class", "help", "field"
        ].forEach(function (name) {
            var target = Object.assign({}, current[name] || {});
            var source = latest[name] || {};

            keys.forEach(function (key) {
                delete target[key];

                if (Object.prototype.hasOwnProperty.call(source, key)) {
                    target[key] = source[key];
                }
            });

            merged[name] = target;
        });

        listing.update_existing_folderitems_with([merged]);

        records.delete(record.id);

        if (!outstanding(listing).length) {
            status(
                listing,
                "Toutes les repetitions sont enregistrees.",
                "success"
            );
        }
    }

    function synchronizeReady(listing) {
        outstanding(listing).forEach(synchronize);
    }

    function blocked(listing) {
        synchronizeReady(listing);

        if (!outstanding(listing).length) {
            return false;
        }

        status(
            listing,
            "Action suspendue : terminez la sauvegarde des repetitions.",
            "warning"
        );

        return true;
    }

    async function transport(record, entry) {
        var url = new URL(
            record.metadata.url,
            window.location.href
        );

        if (url.origin !== window.location.origin) {
            throw new Error("Invalid autosave origin");
        }

        var body = new URLSearchParams();

        body.set("keyword", entry.keyword);
        body.set("value", entry.value);
        body.set("revision", entry.revision);
        body.set("_authenticator", record.metadata.csrf);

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

        if (!response.ok) {
            throw new Error("Autosave HTTP " + response.status);
        }

        var result = await response.json();

        if (result.saved !== true ||
            result.form_id !== record.listing.form_id ||
            !Array.isArray(result.folderitems) ||
            result.folderitems.length !== 1 ||
            result.folderitems[0].uid !== record.uid ||
            !result.folderitems[0].trimeta_autosave ||
            result.folderitems[0].trimeta_autosave.revision !==
                result.revision) {
            throw new Error("Invalid native row confirmation");
        }

        return result;
    }

    function getRecord(listing, row) {
        var id = listing.form_id + ":" + row.uid;
        var record = records.get(id);

        if (record) {
            return record;
        }

        record = {
            id: id,
            listing: listing,
            uid: row.uid,
            metadata: row.trimeta_autosave
        };

        record.queue = window.trimetaCreateRepetitionQueue({
            revision: record.metadata.revision,

            transport: function (entry) {
                return transport(record, entry);
            },

            onChange: function (state) {
                if (state.blocked) {
                    var pending = state.pending.map(function (entry) {
                        return entry.keyword + " = " + entry.value;
                    }).join(" ; ");

                    status(
                        listing,
                        "Sauvegarde non confirmee. " +
                        "Valeurs a conserver : " + pending +
                        ". Verifiez les donnees avant de recharger.",
                        "danger"
                    );

                    return;
                }

                if (state.active || state.pending.length) {
                    status(
                        listing,
                        "Enregistrement automatique...",
                        "muted"
                    );

                    return;
                }

                synchronize(record);
            }
        });

        records.set(id, record);

        return record;
    }

    function install(listing) {
        if (installed.has(listing) ||
            !listing.root_el ||
            !listing.state ||
            typeof listing.saveEditableField !== "function" ||
            typeof listing.update_existing_folderitems_with !== "function") {
            return;
        }

        if (!/_(lab|field)_analyses$/.test(listing.form_id)) {
            return;
        }

        installed.add(listing);

        var nativeSave = listing.saveEditableField;

        listing.saveEditableField = function (uid, key, value, item) {
            var row = currentRow(listing, uid) || item;
            var metadata = row && row.trimeta_autosave;

            if (!metadata ||
                !Object.prototype.hasOwnProperty.call(
                    metadata.values, key
                ) ||
                !row.allow_edit ||
                row.allow_edit.indexOf(key) < 0) {

                return nativeSave.apply(this, arguments);
            }

            if (typeof value !== "string" &&
                typeof value !== "number") {
                status(listing, "Valeur invalide.", "danger");
                return false;
            }

            var record = getRecord(listing, row);

            record.queue.enqueue(key, String(value));

            return true;
        };

        // Protect native actions while autosave is unresolved.
        [
            "doAction",
            "ajax_do_transition_for",
            "saveAjaxQueue",
            "ajax_save",
            "ajaxLoadActionURL",
            "fetch_folderitems",
            "export"
        ].forEach(function (name) {
            var native = listing[name];

            if (typeof native !== "function") {
                return;
            }

            listing[name] = function () {
                if (blocked(listing)) {
                    return Promise.resolve(false);
                }

                return native.apply(this, arguments);
            };
        });

        // Pass the new callbacks to the native React table.
        listing.forceUpdate();
    }

    function scan() {
        if (!window.listings ||
            !window.trimetaCreateRepetitionQueue) {
            return;
        }

        Object.keys(window.listings).forEach(function (id) {
            install(window.listings[id]);
        });
    }

    function boot() {
        scan();

        window.setTimeout(scan, 0);
        window.addEventListener("load", scan);

        document.addEventListener("focusout", function () {
            window.setTimeout(function () {
                records.forEach(synchronize);
            }, 0);
        });

        document.addEventListener("submit", function (event) {
            if (records.size) {
                event.preventDefault();
                event.stopImmediatePropagation();
            }
        }, true);

        window.addEventListener("beforeunload", function (event) {
            if (!records.size) {
                return;
            }

            event.preventDefault();
            event.returnValue = "";
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", boot);
    } else {
        boot();
    }
}());

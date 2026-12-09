"use strict";

const assert = require("assert");
const fs = require("fs");
const vm = require("vm");
const path = require("path");

async function test() {
    const first = "a".repeat(32);
    const second = "b".repeat(32);
    const uid = "c".repeat(32);

    const contacts = {
        [first]: { uid: first, Title: "Analyste A" },
        [second]: { uid: second, Title: "Analyste B" }
    };

    const handlers = {};
    const requests = [];
    const attributes = {
        "data-records": JSON.stringify({
            [first]: contacts[first]
        }),
        "data-values": JSON.stringify([first])
    };

    const status = {
        textContent: "",
        className: ""
    };

    const listing = {
        state: {
            folderitems: [{
                uid: uid,
                AssignedLabAnalyst: "Analyste A",
                R1: { value: "12.00" },
                R2: { value: "14.00" },
                Result: "13.0",
                replace: {}
            }]
        },

        setState: function (update) {
            Object.assign(this.state, update(this.state));
        }
    };

    const root = {
        id: "trimeta-analyst-" + uid,
        style: {},

        setAttribute: function (key, value) {
            attributes[key] = value;
        },

        getAttribute: function (key) {
            return attributes[key] || null;
        },

        removeAttribute: function (key) {
            delete attributes[key];
        }
    };

    const instance = {
        root_el: root,

        state: {
            values: [first],
            records: contacts
        },

        set_values: function (values, options) {
            assert.strictEqual(options.silent, true);
            assert.strictEqual(options.sync, false);

            this.state.values = Array.from(values);
        }
    };

    const container = {
        dataset: {
            current: first,
            revision: "revision-0",
            csrf: "test-token",
            url: "/analysis/trimeta-assign-analyst",
            confirmedRecords: attributes["data-records"]
        },

        querySelector: function (selector) {
            return selector.includes("status")
                ? status : root;
        },

        closest: function () {
            return {
                dataset: { form_id: "test_lab_analyses" }
            };
        },

        cloneNode: function () {
            return {
                querySelector: function () {
                    return {
                        innerHTML: "",
                        style: {},
                        removeAttribute: function () {}
                    };
                },

                outerHTML: JSON.stringify({
                    current: this.dataset.current,
                    values: JSON.parse(
                        attributes["data-values"]
                    )
                })
            };
        }
    };

    let reject = false;

    const sandbox = {
        URL,
        URLSearchParams,
        Set,
        JSON,

        console: {
            error: function () {}
        },

        MutationObserver: function () {
            this.observe = function () {};
        },

        document: {
            getElementById: function (id) {
                return status.popupStyle &&
                    status.popupStyle.id === id
                    ? status.popupStyle : null;
            },

            createElement: function (tag) {
                assert.strictEqual(tag, "style");
                return {id: "", textContent: ""};
            },

            head: {
                appendChild: function (element) {
                    assert(!status.popupStyle);
                    status.popupStyle = element;
                }
            },

            readyState: "complete",
            activeElement: null,
            body: {},

            addEventListener: function (name, callback) {
                handlers[name] = callback;
            },

            querySelectorAll: function () {
                return [container];
            }
        },

        window: {
            alert: function (message) {
                status.alertCount = (status.alertCount || 0) + 1;
                status.alertMessage = message;
            },
            location: {
                href: "http://localhost/sample",
                origin: "http://localhost"
            },

            listings: {
                test_lab_analyses: listing
            },

            senaite: {
                core: {
                    widgets: {
                        [root.id]: instance
                    }
                }
            },

            addEventListener: function () {},
            setTimeout: function () {}
        },

        fetch: async function (url, options) {
            const body = new URLSearchParams(options.body);

            requests.push(body);

            return {
                ok: !reject,

                json: async function () {
                    return reject
                        ? { saved: false, error: "Conflict" }
                        : {
                            saved: true,
                            selected: body.get("lab_analyst"),
                            revision: "revision-" + requests.length
                        };
                }
            };
        }
    };

    vm.runInNewContext(
        fs.readFileSync(
            path.join(
                __dirname,
                "../browser/resources/analyst_reference.js"
            ),
            "utf8"
        ),
        sandbox
    );

    function event(type, value) {
        return {
            type,
            detail: { value },

            target: {
                matches: function () { return true; },
                closest: function () { return container; }
            },

            stopPropagation: function () {}
        };
    }

    // Native deselection.
    instance.state.values = [];

    await handlers.deselect(event("deselect", first));

    assert.strictEqual(container.dataset.current, "");
    assert.strictEqual(requests[0].get("lab_analyst"), "");
    assert.strictEqual(
        listing.state.folderitems[0].AssignedLabAnalyst, ""
    );

    assert.deepStrictEqual(
        JSON.parse(attributes["data-values"]), []
    );

    console.log("[PASS] Native deselection synchronized");

    // Native selection.
    instance.state.values = [second];

    await handlers.select(event("select", second));

    assert.strictEqual(container.dataset.current, second);

    assert.strictEqual(
        requests[1].get("revision"), "revision-1"
    );

    assert.strictEqual(
        listing.state.folderitems[0].AssignedLabAnalyst,
        "Analyste B"
    );

    assert.deepStrictEqual(
        JSON.parse(attributes["data-values"]), [second]
    );

    console.log("[PASS] Native selection synchronized");
    console.log("[PASS] Assignment revision chained");

    // Server refuses a subsequent change.
    reject = true;
    instance.state.values = [first];

    await handlers.select(event("select", first));

    assert.strictEqual(container.dataset.current, second);
    assert.deepStrictEqual(instance.state.values, [second]);

    assert.strictEqual(
        container.dataset.revision, "revision-2"
    );

    assert.strictEqual(status.textContent, "");
    assert(!status.className.includes("text-danger"));
    assert(!status.className.includes("text-success"));
    assert.strictEqual(status.alertCount, 1);
    assert.strictEqual(
        status.alertMessage,
        "Affectation non enregistrée. Veuillez réessayer."
    );

    console.log("[PASS] Inline diagnostic messages hidden");
    console.log("[PASS] User notified on assignment failure");

    console.log("[PASS] Previous selection restored on failure");
    console.log("[PASS] Failed assignment not confirmed");

    assert(status.popupStyle);
    assert.strictEqual(
        status.popupStyle.id,
        "trimeta-analyst-popup-positioning"
    );
    assert(status.popupStyle.textContent.includes(
        ":has(> .queryselectwidget-results-table)"
    ));
    assert(status.popupStyle.textContent.includes(
        "transform: none !important"
    ));
    assert(status.popupStyle.textContent.includes(
        "translate: none !important"
    ));
    console.log("[PASS] Popup CSS correction installed");

    const row = listing.state.folderitems[0];

    assert.strictEqual(row.R1.value, "12.00");
    assert.strictEqual(row.R2.value, "14.00");
    assert.strictEqual(row.Result, "13.0");

    console.log("[PASS] Scientific row data preserved");
}

test().catch(function (error) {
    console.error(error);
    process.exitCode = 1;
});

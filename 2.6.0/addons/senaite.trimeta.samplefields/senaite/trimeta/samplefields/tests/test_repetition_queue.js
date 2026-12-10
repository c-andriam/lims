"use strict";

const assert = require("assert");
const createQueue = require(
    "../browser/resources/repetition_queue.js"
);

async function test() {
    let requests = [];
    let releases = [];
    let active = 0;
    let maxActive = 0;
    let values = { R1: "", R2: "" };

    const queue = createQueue({
        revision: "rev-0",

        transport: function (entry) {
            active++;
            maxActive = Math.max(maxActive, active);
            requests.push(entry);

            return new Promise(resolve => {
                releases.push(() => {
                    active--;

                    values[entry.keyword] =
                        entry.value.trim().replace(/,/g, ".");

                    resolve({
                        saved: true,
                        revision: "rev-" + requests.length,
                        values: Object.assign({}, values)
                    });
                });
            });
        }
    });

    const completion = queue.enqueue("R1", "2,50");

    await Promise.resolve();

    assert.strictEqual(requests.length, 1);

    queue.enqueue("R2", "2,66");
    queue.enqueue("R1", "3,00");
    queue.enqueue("R1", "4,00");

    assert.strictEqual(requests.length, 1);

    releases.shift()();

    await Promise.resolve();

    assert.strictEqual(requests.length, 2);
    assert.strictEqual(requests[1].keyword, "R1");
    assert.strictEqual(requests[1].value, "4,00");
    assert.strictEqual(requests[1].revision, "rev-1");

    releases.shift()();

    await Promise.resolve();

    assert.strictEqual(requests.length, 3);
    assert.strictEqual(requests[2].keyword, "R2");
    assert.strictEqual(requests[2].revision, "rev-2");

    releases.shift()();

    assert.strictEqual(await completion, true);
    assert.strictEqual(maxActive, 1);
    assert.strictEqual(queue.state().pending.length, 0);

    assert.deepStrictEqual(values, {
        R1: "4.00",
        R2: "2.66"
    });

    console.log("[PASS] Requests serialized");
    console.log("[PASS] Latest measurement preserved");
    console.log("[PASS] Revisions chained");
    console.log("[PASS] No concurrent request per analysis");

    let attempts = 0;

    const failing = createQueue({
        revision: "rev-0",

        transport: async function () {
            attempts++;
            throw new Error("Network interrupted");
        }
    });

    assert.strictEqual(
        await failing.enqueue("R1", "7,50"),
        false
    );

    await failing.enqueue("R1", "8,00");
    await failing.enqueue("R2", "9,00");

    assert.strictEqual(attempts, 1);

    assert.strictEqual(
        failing.state().pending.length, 2
    );

    assert.strictEqual(
        failing.state().pending[0].value, "8,00"
    );

    assert(failing.state().blocked);

    console.log("[PASS] Network failure retains measurements");
    console.log("[PASS] No unsafe automatic retry");

    const rejected = createQueue({
        revision: "rev-0",

        transport: async function () {
            return {
                saved: true,
                revision: "rev-1",
                values: { R1: "99" }
            };
        }
    });

    assert.strictEqual(
        await rejected.enqueue("R1", "12"),
        false
    );

    assert.strictEqual(rejected.state().pending.length, 1);
    assert.strictEqual(rejected.state().revision, "rev-0");

    console.log("[PASS] Incorrect confirmation rejected");
}

test().catch(error => {
    console.error(error);
    process.exitCode = 1;
});

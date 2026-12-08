(function (root, factory) {
    "use strict";

    var createQueue = factory();

    if (typeof module === "object" && module.exports) {
        module.exports = createQueue;
    } else {
        root.trimetaCreateRepetitionQueue = createQueue;
    }

}(typeof window !== "undefined" ? window : this, function () {
    "use strict";

    return function createQueue(options) {
        var revision = options.revision;
        var pending = new Map();
        var running = null;
        var blocked = null;
        var latest = null;
        var active = false;

        function state() {
            return {
                revision: revision,
                pending: Array.from(pending.values()),
                active: active,
                blocked: blocked,
                latest: latest
            };
        }

        function emit() {
            if (typeof options.onChange === "function") {
                options.onChange(state());
            }
        }

        async function drain() {
            active = true;
            emit();

            try {
                while (pending.size && !blocked) {
                    var entry = pending.values().next().value;

                    var response = await options.transport({
                        keyword: entry.keyword,
                        value: entry.value,
                        revision: revision
                    });

                    var normalized = entry.value
                        .trim()
                        .replace(/,/g, ".");

                    if (!response ||
                        response.saved !== true ||
                        typeof response.revision !== "string" ||
                        !response.revision ||
                        !response.values ||
                        response.values[entry.keyword] !== normalized) {
                        throw new Error(
                            "Autosave confirmation invalid"
                        );
                    }

                    revision = response.revision;
                    latest = response;

                    // Never discard a newer input.
                    if (pending.get(entry.keyword) === entry) {
                        pending.delete(entry.keyword);
                    }

                    emit();
                }

                return !blocked && pending.size === 0;

            } catch (error) {
                blocked = error;
                emit();

                return false;

            } finally {
                active = false;
                emit();
            }
        }

        function flush() {
            if (running) {
                return running;
            }

            if (blocked || !pending.size) {
                return Promise.resolve(!blocked);
            }

            running = Promise.resolve()
                .then(drain)
                .finally(function () {
                    running = null;
                });

            return running;
        }

        function enqueue(keyword, value) {
            if (!/^R[1-9][0-9]*$/.test(keyword) ||
                typeof value !== "string") {
                throw new Error("Invalid repetition");
            }

            pending.set(keyword, {
                keyword: keyword,
                value: value
            });

            emit();

            return flush();
        }

        return {
            enqueue: enqueue,
            flush: flush,
            state: state
        };
    };
}));

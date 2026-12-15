# -*- coding: utf-8 -*-
"""Synthetic D16 contention and CSV benchmark, no site or production storage."""
from __future__ import print_function
import threading
import time
from six.moves import queue

import transaction
from persistent.mapping import PersistentMapping
from ZODB import DB
from ZODB.MappingStorage import MappingStorage
from ZODB.POSException import ConflictError
from senaite.trimeta.samplefields.security.ledger import (
    advance_revision, initialize, read_ledger)
from senaite.trimeta.samplefields.worksheet.csv_preview import preview_numeric_results


def contention():
    db = DB(MappingStorage())
    tm = transaction.TransactionManager()
    owner = db.open(transaction_manager=tm)
    try:
        record = owner.root()["record"] = PersistentMapping()
        initialize(record, "synthetic", "a" * 64, "seed")
        tm.commit()
        for turn in range(10):
            ready, outcomes = queue.Queue(), queue.Queue()
            gate = threading.Event()

            def worker(index):
                local = transaction.TransactionManager()
                conn = db.open(transaction_manager=local)
                try:
                    obj = conn.root()["record"]
                    previous = read_ledger(obj)["snapshot"]
                    advance_revision(obj, previous, "%064x" % (turn * 4 + index + 1),
                                     "actor-%d" % index)
                    ready.put(index)
                    if not gate.wait(10):
                        raise RuntimeError("gate timeout")
                    local.commit()
                    outcomes.put("committed")
                except ConflictError:
                    outcomes.put("conflict")
                except Exception as error:
                    outcomes.put(type(error).__name__)
                finally:
                    local.abort()
                    conn.close()

            threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
            for thread in threads:
                thread.start()
            try:
                for thread in threads:
                    ready.get(timeout=10)
            finally:
                gate.set()
                for thread in threads:
                    thread.join(15)
            results = [outcomes.get(timeout=2) for thread in threads]
            if sorted(results) != ["committed"] + ["conflict"] * 3:
                raise RuntimeError(results)
            owner.sync()
            if len(read_ledger(record)["revisions"]) != turn + 2:
                raise RuntimeError("Unexpected number of revisions")
        print("ZODB: 10 commits, 30 conflicts, 11 revisions including seed")
    finally:
        tm.abort()
        owner.close()
        db.close()


def csv_timings(size):
    rows = [("A-%d" % n, "unit", "") for n in range(size)]
    payload = ("key;unit;value\r\n" + "".join(
        "%s;unit;0,12345\r\n" % row[0] for row in rows)).encode("ascii")
    times = []
    for iteration in range(5):
        start = time.time()
        batch = preview_numeric_results(payload, ("key", "unit", "value"),
                                        rows, "key", "value", ";", "both")
        times.append((time.time() - start) * 1000)
        if len(batch) != size or batch[-1] != (rows[-1][0], "0.12345"):
            raise RuntimeError("Incomplete CSV preview")
    print("CSV %d median %.1f ms max %.1f ms" % (size, sorted(times)[2], max(times)))


if __name__ == "__main__":
    contention()
    for size in (100, 1000, 5000):
        csv_timings(size)

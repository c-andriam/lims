# -*- coding: utf-8 -*-
"""Shared scientific metadata protection."""

from AccessControl import Unauthorized

from senaite.trimeta.samplefields.security.ledger import (
    get_metadata_locks,
    read_ledger,
)
from senaite.trimeta.samplefields.security.snapshot import object_uid


def has_scientific_result(analysis):

    stored = analysis.getField("Result").get(analysis)

    return (
        stored not in (None, "")
        or analysis.getResult() not in (None, "")
    )


def is_calculation_participant(analysis):

    return bool(
        analysis.getCalculation() is not None
        or analysis.getDependencies()
        or analysis.getDependents()
    )


def capture_metadata_state(analyses):

    return dict(
        (
            object_uid(analysis),
            (
                has_scientific_result(analysis),
                analysis.getRawMethod() or "",
                analysis.getRawInstrument() or "",
                analysis.getUnit() or "",
                is_calculation_participant(analysis),
            ),
        )
        for analysis in analyses
    )


def validate_metadata_transition(before, after, record):

    locks = set(get_metadata_locks(record))

    if set(before) != set(after):
        raise ValueError("Scientific metadata scope changed")

    if not locks.issubset(before):
        raise ValueError("Unknown locked scientific analysis")

    for uid in before:

        previous = before[uid]
        current = after[uid]

        if previous[1:4] != current[1:4]:

            if previous[4] or current[4]:
                raise Unauthorized(
                    "Scientific metadata belongs to calculation graph"
                )

            if record.get("metadata_lock_version") != 1:
                raise Unauthorized(
                    "Scientific metadata migration required"
                )

        if uid in locks or previous[0]:

            if previous[1:4] != current[1:4]:
                raise Unauthorized(
                    "Scientific metadata locked by existing result"
                )

        if previous[0] or current[0]:
            locks.add(uid)

    return frozenset(locks)


def check_existing_result_metadata(analysis, name, value):
    """Reject metadata changes while a scientific result exists."""

    if name == "Unit":
        current = analysis.getUnit()
    elif name == "Method":
        current = analysis.getRawMethod()
    elif name == "Instrument":
        current = analysis.getRawInstrument()
    else:
        raise ValueError("Unsupported scientific metadata")

    if (value or "") == (current or ""):
        return

    if is_calculation_participant(analysis):
        raise Unauthorized(
            "Scientific metadata belongs to calculation graph"
        )

    record = read_ledger(analysis.getRequest())

    if record is None:
        raise ValueError("Missing scientific ledger")

    if record.get("metadata_lock_version") != 1:
        raise Unauthorized(
            "Scientific metadata migration required"
        )

    if (
        has_scientific_result(analysis)
        or object_uid(analysis) in get_metadata_locks(record)
    ):
        raise Unauthorized(
            "Scientific metadata locked by existing result"
        )

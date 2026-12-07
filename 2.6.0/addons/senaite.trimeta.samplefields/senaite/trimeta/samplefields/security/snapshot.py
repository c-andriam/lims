# -*- coding: utf-8 -*-
"""Scientific analysis snapshots and dependency validation."""

from senaite.trimeta.samplefields.security.policy import (
    valid_identity,
)
from senaite.trimeta.samplefields.security.fingerprint import (
    normalize,
    normalize_text,
    scientific_fingerprint,
)


SCIENTIFIC_ACCESSORS = (
    ("result", "getResult"),
    ("result_type", "getResultType"),
    ("results_range", "getResultsRange"),
    ("result_options", "getResultOptions"),
    ("string_result", "getStringResult"),
    ("keyword", "getKeyword"),
    ("unit", "getUnit"),
    ("interims", "getInterimFields"),
    ("uncertainty", "getUncertainty"),
    ("remarks", "getRemarks"),
    ("hidden", "getHidden"),
    ("detection_operand", "getDetectionLimitOperand"),
    ("lower_detection", "getLowerDetectionLimit"),
    ("upper_detection", "getUpperDetectionLimit"),
    ("lower_quantification", "getLowerLimitOfQuantification"),
    ("upper_quantification", "getUpperLimitOfQuantification"),
    ("detection_selector", "getDetectionLimitSelector"),
    ("manual_detection", "getAllowManualDetectionLimit"),
)


def object_uid(obj):
    if obj is None:
        raise ValueError("Missing scientific object")

    uid = normalize_text(obj.UID())

    if not valid_identity(uid):
        raise ValueError("Invalid scientific UID")

    return uid


def optional_uid(obj):
    if obj is None:
        return None

    return object_uid(obj)


def collect_calculation(calculation):
    if calculation is None:
        return None

    return normalize({
        "uid": object_uid(calculation),
        "formula": calculation.getMinifiedFormula(),
        "interims": calculation.getInterimFields(),
    })


def collect_analysis(analysis):
    """Collect analysis data without rounding or silent defaults."""

    data = {
        "uid": object_uid(analysis),
        "stored_result": analysis.getField("Result").get(analysis),
        "method_uid": optional_uid(analysis.getMethod()),
        "instrument_uid": optional_uid(analysis.getInstrument()),
        "calculation": collect_calculation(
            analysis.getCalculation()
        ),
    }

    from senaite.trimeta.samplefields.security.approval import (
        INTEGER_TYPES,
    )

    required = analysis.getNumberOfRequiredVerifications()

    if isinstance(required, bool):
        raise ValueError("Invalid verification requirement")

    if not isinstance(required, INTEGER_TYPES) or required < 1:
        raise ValueError("Invalid verification requirement")

    data["required_verifications"] = required

    for key, accessor in SCIENTIFIC_ACCESSORS:
        data[key] = getattr(analysis, accessor)()

    dependencies = [
        object_uid(dependency)
        for dependency in analysis.getDependencies()
    ]

    if len(dependencies) != len(set(dependencies)):
        raise ValueError("Duplicate analysis dependency")

    data["dependencies"] = dependencies

    return normalize(data)


def validate_dependencies(records):
    """Reject missing dependencies and dependency cycles."""

    visiting = set()
    completed = set()

    def visit(uid):
        if uid in visiting:
            raise ValueError("Circular analysis dependency")

        if uid in completed:
            return

        if uid not in records:
            raise ValueError("Missing analysis dependency")

        visiting.add(uid)

        for dependency in records[uid]["dependencies"]:
            visit(dependency)

        visiting.remove(uid)
        completed.add(uid)

    for uid in records:
        visit(uid)


def collect_analysis_graph(analyses):
    """Collect a closed, explicitly supplied analysis graph."""

    if not isinstance(analyses, (tuple, list)) or not analyses:
        raise ValueError("Missing analyses")

    records = {}

    for analysis in analyses:
        data = collect_analysis(analysis)
        uid = data["uid"]

        if uid in records:
            raise ValueError("Duplicate analysis UID")

        records[uid] = data

    validate_dependencies(records)

    return {
        "schema": "trimeta-analysis-graph-v3",
        "analyses": [
            records[uid] for uid in sorted(records)
        ],
    }


def analysis_graph_fingerprint(analyses):
    return scientific_fingerprint(
        collect_analysis_graph(analyses)
    )

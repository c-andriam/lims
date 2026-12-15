# -*- coding: utf-8 -*-
"""Advisory worksheet checks using native SENAITE ranges only."""
from senaite.trimeta.samplefields.dashboard.results import to_number


def classify(value, bounds, operand=None):
    """Never infer missing limits or turn a censored result into a number."""
    low = to_number(bounds.get("min"))
    high = to_number(bounds.get("max"))
    if low is None or high is None:
        return "missing"
    if low > high:
        return "invalid"
    if value in (None, ""):
        return "pending"
    number = to_number(value)
    if operand or number is None:
        return "indeterminate"
    return "ok" if low <= number <= high else "nok"


def evaluate(item, source):
    duplicate = item.portal_type == "DuplicateAnalysis"
    if duplicate:
        variation = to_number(source.getDuplicateVariation())
        if variation is None:
            return "missing"
        if variation < 0:
            return "invalid"
        if source.getResult() in (None, ""):
            return "pending"
        if source.getDetectionLimitOperand() or to_number(source.getResult()) is None:
            return "indeterminate"
    elif item.portal_type == "ReferenceAnalysis":
        if not source.isValid():
            return "expired"
        specs = [spec for spec in source.getReferenceResults()
                 if spec.get("uid") == item.getServiceUID()]
        if not specs:
            return "missing"
        if len(specs) != 1:
            return "invalid"
    else:
        raise ValueError("Not a worksheet quality control")
    return classify(item.getResult(), item.getResultsRange() or {},
                    item.getDetectionLimitOperand())

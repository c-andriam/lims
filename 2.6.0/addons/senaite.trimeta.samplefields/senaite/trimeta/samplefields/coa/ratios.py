# -*- coding: utf-8 -*-
"""Native ratio definitions, explicit setup and result checks."""
import re
from decimal import Decimal, localcontext

try:
    TEXT = basestring
except NameError:
    TEXT = str

ANALYTES = ("vanilline", "phb", "acide_vanillique", "acide_phb")
RATIOS = (
    ("J32", "vanilline", "phb"),
    ("J33", "acide_vanillique", "phb"),
    ("J34", "acide_phb", "phb"),
    ("J35", "vanilline", "acide_vanillique"),
    ("J36", "vanilline", "acide_phb"),
)
KEYWORD = re.compile(r"\A[A-Za-z][A-Za-z0-9_]*\Z")


def build_plan(keywords):
    """Require explicit distinct native keywords; never write to SENAITE."""
    expected = set(ANALYTES) | set(row[0] for row in RATIOS)
    if set(keywords) != expected:
        raise ValueError("Expected four source and five derived service keywords")
    values = list(keywords.values())
    if any(not isinstance(value, TEXT) or not KEYWORD.match(value)
           for value in values):
        raise ValueError("Use ASCII service keywords: letters, digits, underscore")
    if len(set(value.lower() for value in values)) != len(values):
        raise ValueError("Source and derived keywords must be distinct")
    return [dict(cell=cell, keyword=keywords[cell],
                 numerator=keywords[numerator], denominator=keywords[denominator],
                 formula="[{}] / [{}]".format(keywords[numerator], keywords[denominator]))
            for cell, numerator, denominator in RATIOS]


def _matches_formula(calculation, spec):
    formula = calculation.getMinifiedFormula()
    return isinstance(formula, TEXT) and formula.replace(" ", "") == spec["formula"].replace(" ", "")


def _inspect_catalog(mapping, services):
    """Classify without changing the site or returning any sample data."""
    from bika.lims import api
    plan = build_plan(mapping)
    selected = {}
    for service in services.objectValues():
        if api.get_portal_type(service) != "AnalysisService":
            continue
        keyword = service.getKeyword()
        if keyword not in mapping.values():
            continue
        if keyword in selected or not api.is_active(service):
            raise ValueError("Duplicate or inactive service: " + keyword)
        selected[keyword] = service
    if set(selected) != set(mapping.values()):
        raise ValueError("Incomplete native catalogue")
    units = {(selected[mapping[key]].getField("Unit").get(selected[mapping[key]]) or "").strip()
             for key in ANALYTES}
    if len(units) != 1 or not all(units):
        raise ValueError("Incompatible source units")
    states = {}
    for spec in plan:
        target = selected[spec["keyword"]]
        cell = spec["cell"]
        if (target.getField("Unit").get(target) or "").strip() not in ("", "1"):
            raise ValueError("Expected dimensionless target: " + cell)
        calc = target.getCalculation()
        if calc is None:
            states[cell] = "unconfigured"
            continue
        expected = {api.get_uid(selected[spec[key]]) for key in ("numerator", "denominator")}
        if (getattr(calc, "_trimeta_ratio_keywords", None) != mapping
                or not _matches_formula(calc, spec)
                or set(calc.getRawDependentServices()) != expected):
            raise ValueError("Unexpected existing calculation: " + cell)
        states[cell] = "configured"
    return plan, selected, states


def check_catalog(mapping, services):
    return _inspect_catalog(mapping, services)[2]


def configure_ratios(mapping, services, calculations):
    """Internal setup for five explicitly selected, unconfigured services.

    Never commit, grant permissions or modify a previously configured
    calculation. The caller supplies native folders in the current site.
    """
    import transaction
    from bika.lims import api
    plan, selected, states = _inspect_catalog(mapping, services)
    if any(state != "unconfigured" for state in states.values()):
        raise ValueError("Existing calculations must not be replaced")
    checkpoint = transaction.savepoint(optimistic=True)
    try:
        for spec in plan:
            target = selected[spec["keyword"]]
            calc = api.create(calculations, "Calculation", title="Ratio " + spec["keyword"])
            calc.setFormula(spec["formula"])
            calc._trimeta_ratio_keywords = dict(mapping)
            calc.reindexObject()
            expected = {api.get_uid(selected[spec[key]]) for key in ("numerator", "denominator")}
            if set(calc.getRawDependentServices()) != expected:
                raise ValueError("Unexpected dependencies: " + spec["cell"])
            target.setCalculation(calc)
            target.setUseDefaultCalculation(False)
            target.reindexObject()
            if api.get_uid(target.getCalculation()) != api.get_uid(calc):
                raise ValueError("Calculation binding failed")
    except Exception:
        try:
            checkpoint.rollback()
        except Exception:
            transaction.doom()
            raise
        raise
    return plan


def registered_ratio(analysis):
    calculation = getattr(analysis, "getCalculation", lambda: None)()
    return getattr(calculation, "_trimeta_ratio_keywords", None) is not None


def check_report_value(numerator, denominator, result):
    """Compare at display precision using exact products, not float division.

    For a reported value r and reporting step s, positive half-up rounding
    requires (r-s/2)*d <= n < (r+s/2)*d. Sub-cent results display the
    stored decimal instead, so use its own last decimal place.
    """
    from senaite.trimeta.samplefields.result_precision import format_measure
    if not denominator:
        raise ValueError("Zero ratio denominator")
    if bool(numerator) != bool(result):
        raise ValueError("Unexpected zero in ratio")
    if not numerator:
        return
    displayed = Decimal(format_measure(str(result)))
    step = Decimal("0.01")
    if not displayed:
        displayed = result
        step = Decimal((0, (1,), result.as_tuple().exponent))
    with localcontext() as context:
        context.prec = (len(displayed.as_tuple().digits)
                        + len(denominator.as_tuple().digits) + 4)
        half = step / 2
        if not (displayed - half) * denominator <= numerator < (displayed + half) * denominator:
            raise ValueError("Native ratio disagrees with source measurements")


def validate_ratio(analysis):
    """Only guard explicitly registered workbook ratios, never infer by title."""
    from senaite.trimeta.samplefields.compat import to_text
    from senaite.trimeta.samplefields.dashboard.results import to_number
    calculation = analysis.getCalculation()
    mapping = getattr(calculation, "_trimeta_ratio_keywords", None)
    if mapping is None:
        return
    specs = [spec for spec in build_plan(mapping)
             if spec["keyword"] == analysis.getKeyword()]
    if len(specs) != 1:
        raise ValueError("Unexpected ratio keyword")
    spec = specs[0]
    if not _matches_formula(calculation, spec):
        raise ValueError("Unexpected ratio formula")
    dependencies = list(analysis.getDependencies())
    inputs = dict((item.getKeyword(), item) for item in dependencies)
    if len(dependencies) != 2 or set(inputs) != {spec["numerator"], spec["denominator"]}:
        raise ValueError("Invalid ratio dependencies")

    def measured(item):
        value = to_number(item.getResult())
        if (value is None or value < 0 or abs(value.adjusted()) > 1000
                or len(value.as_tuple().digits) > 1000 or item.getDetectionLimitOperand()
                or item.getResultType() != "numeric" or item.getResultOptions()):
            raise ValueError("Expected an uncensored quantitative result")
        return value

    numerator = inputs[spec["numerator"]]
    denominator = inputs[spec["denominator"]]
    unit = to_text(numerator.getUnit()).strip()
    if not unit or unit != to_text(denominator.getUnit()).strip():
        raise ValueError("Ratio requires identical explicit source units")
    if to_text(analysis.getUnit()).strip() not in ("", "1"):
        raise ValueError("Dimensionless ratio required")
    check_report_value(measured(numerator), measured(denominator), measured(analysis))

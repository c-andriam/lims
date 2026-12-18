# -*- coding: utf-8 -*-
"""Transactional scientific AJAX field updates."""

from senaite.trimeta.samplefields.security.metadata import (
    check_existing_result_metadata,
)

import re
import transaction

from decimal import Decimal, InvalidOperation

from zope.lifecycleevent import modified

from senaite.core.datamanagers.content.analysis import (
    RoutineAnalysisDataManager,
)

from AccessControl import Unauthorized, getSecurityManager
from Acquisition import aq_base
from bika.lims import api
from six import string_types

from senaite.core.interfaces import IDataManager
from zope.component import queryAdapter

from senaite.trimeta.samplefields.security.submit import (
    TrimetaSubmitAdapter,
)
from senaite.trimeta.samplefields.security.revision import (
    apply_scientific_mutations,
)
from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
)
from senaite.trimeta.samplefields.security.snapshot import (
    object_uid,
    collect_analysis,
)
from senaite.trimeta.samplefields.security.resolver import (
    protect_read,
)


QUALIFIED_FIELDS = frozenset((
    "Result",
    "Uncertainty",
    "Remarks",
    "Hidden",
    "DetectionLimitOperand",
    "Unit",
    "Method",
    "Instrument",
))


class DeferredAnalysisDataManager(RoutineAnalysisDataManager):
    """Preserve native field mutation but defer recursive calculation."""

    def recalculate_results(self, obj, recalculated=None):
        return set()


INTERIM_TOKEN = re.compile(
    '\\[([A-Za-z_][A-Za-z0-9_]*)\\]'
)


def validate_dynamic_repetition_value(value):
    from senaite.trimeta.samplefields.repetitions import normalize_values

    value = validate_interim_value(value)

    if value:
        value = normalize_values([value, value])[0]

    return value


def dynamic_interim_keys(analysis, calculation):
    from senaite.trimeta.samplefields.repetitions import (
        is_dynamic_calculation,
    )

    if not is_dynamic_calculation(calculation):
        raise ValueError("Unqualified dynamic calculation")

    if analysis.getResultType() != "numeric":
        raise ValueError("Non-numeric dynamic calculation")

    definitions = calculation.getInterimFields()
    fields = analysis.getInterimFields()

    declared = [item.get("keyword") for item in definitions]
    actual = [item.get("keyword") for item in fields]

    if declared != ["R1", "R2"]:
        raise ValueError("Invalid shared repetition definition")

    expected = {
        "R{}".format(index)
        for index in range(1, len(fields) + 1)
    }

    if len(fields) < 2 or set(actual) != expected:
        raise ValueError("Invalid dynamic repetition structure")

    if any(item.get("hidden") for item in definitions + fields):
        raise ValueError("Hidden repetition field")

    if any(item.get("value") not in (None, "") for item in definitions):
        raise ValueError("Shared repetition defaults not qualified")

    if expected.intersection(api.get_fields(analysis)):
        raise ValueError("Repetition keyword conflicts with schema")

    for field in fields:
        value = field.get("value")

        if value not in (None, ""):
            validate_dynamic_repetition_value(
                value if isinstance(value, string_types) else str(value)
            )

    return frozenset(expected)


def fixed_interim_keys(analysis):
    """Resolve fixed numeric inputs from a simple arithmetic formula."""

    calculation = analysis.getCalculation()

    if calculation is None or analysis.getDependencies():
        raise ValueError("Unsupported interim calculation scope")

    if analysis.getStringResult():
        raise ValueError("Non-numeric interim calculation")

    if getattr(calculation, "trimeta_variable_repetitions", False):
        return dynamic_interim_keys(analysis, calculation)

    formula = calculation.getMinifiedFormula()

    keys = set(INTERIM_TOKEN.findall(formula))

    arithmetic = INTERIM_TOKEN.sub("1", formula)

    if not keys or not re.match(
        '^[0-9+*/(). \t-]+\\Z', arithmetic
    ):
        raise ValueError("Unsupported interim formula")

    definitions = calculation.getInterimFields()
    fields = analysis.getInterimFields()

    declared = [item.get("keyword") for item in definitions]
    actual = [item.get("keyword") for item in fields]

    if (
        len(declared) != len(keys)
        or len(actual) != len(keys)
        or set(declared) != keys
        or set(actual) != keys
    ):
        raise ValueError("Incomplete fixed interim scope")

    if any(
        item.get("value") not in (None, "")
        for item in definitions
    ):
        raise ValueError("Shared interim defaults not qualified")

    if keys.intersection(api.get_fields(analysis)):
        raise ValueError("Interim keyword conflicts with schema")

    return frozenset(keys)


def validate_interim_value(value):
    """Accept missing measurements or finite numeric text."""

    if not isinstance(value, string_types):
        raise ValueError("Invalid scientific interim value")

    value = value.strip()

    if not value:
        return value

    try:
        numeric = Decimal(value)

    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Invalid scientific interim value")

    if not numeric.is_finite():
        raise ValueError("Non-finite scientific interim value")

    return value


def missing_calculation_inputs(analysis):

    dependencies = analysis.getDependencies()

    if any(
        item.getResult() in (None, "")
        for item in dependencies
    ):
        return True

    if not dependencies:

        keys = fixed_interim_keys(analysis)

        if getattr(
                analysis.getCalculation(),
                "trimeta_variable_repetitions", False):
            return any(
                item.get("value") in (None, "")
                for item in analysis.getInterimFields()
            )

        values = [
            validate_interim_value(
                analysis.getInterimValue(key) or ""
            )
            for key in keys
        ]

        return any(value == "" for value in values)

    return False


def validate_calculated_result(analysis, success=None):
    """Reject mathematical errors and unexplained missing results."""

    result = analysis.getResult()

    if result in ("NA", "0/0"):

        raise ValueError(
            "Invalid scientific calculated result"
        )

    missing = missing_calculation_inputs(analysis)

    if missing:

        if result not in (None, ""):
            raise ValueError(
                "Calculated result has missing dependencies"
            )

        return

    if success is False:

        raise ValueError(
            "Native scientific recalculation failed"
        )

    if result in (None, ""):

        raise ValueError(
            "Missing scientific calculated result"
        )

    from senaite.trimeta.samplefields.coa.ratios import validate_ratio
    validate_ratio(analysis)
    if not analysis.getStringResult():

        try:
            numeric = Decimal(str(result))

        except (InvalidOperation, TypeError, ValueError):
            raise ValueError(
                "Invalid scientific calculated result"
            )

        if not numeric.is_finite():
            raise ValueError(
                "Non-finite scientific calculated result"
            )


def resolve_transitive_dependents(dependencies, dependents):
    """Validate an acyclic graph and resolve all downstream analyses."""

    remaining = dict(
        (uid, len(items))
        for uid, items in dependencies.items()
    )

    ready = sorted(
        uid for uid in remaining
        if remaining[uid] == 0
    )

    ordered = []

    while ready:

        uid = ready.pop(0)
        ordered.append(uid)

        for dependent in sorted(dependents[uid]):

            remaining[dependent] -= 1

            if remaining[dependent] == 0:
                ready.append(dependent)

    if len(ordered) != len(dependencies):
        raise ValueError("Circular scientific dependency")

    transitive = {}

    for uid in reversed(ordered):

        targets = set(dependents[uid])

        for dependent in dependents[uid]:
            targets.update(transitive[dependent])

        transitive[uid] = frozenset(targets)

    return transitive


def validate_dependency_scope(scope):
    """Validate closed native calculation dependencies."""

    objects = {}

    for item in scope:
        protect_read(item)

        uid = object_uid(item)

        if uid in objects:
            raise ValueError("Duplicate scientific analysis")

        objects[uid] = item

    dependencies = {}
    dependents = {}

    for uid, item in objects.items():

        dependencies[uid] = set()
        dependents[uid] = set()

        for related, target in (
            (item.getDependencies(), dependencies[uid]),
            (item.getDependents(), dependents[uid]),
        ):

            for analysis in related:

                related_uid = object_uid(analysis)
                expected = objects.get(related_uid)

                if (
                    expected is None
                    or aq_base(expected) is not aq_base(analysis)
                ):
                    raise ValueError(
                        "External scientific dependency"
                    )

                if related_uid == uid or related_uid in target:
                    raise ValueError(
                        "Invalid scientific dependency"
                    )

                target.add(related_uid)

        calculation = item.getCalculation()

        if calculation is not None:

            protect_read(calculation)

            if not dependencies[uid]:
                fixed_interim_keys(item)

            expected_services = set(
                objects[dep].getRawAnalysisService()
                for dep in dependencies[uid]
            )

            actual_services = set(
                calculation.getRawDependentServices()
            )

            if actual_services != expected_services:
                raise ValueError(
                    "Incomplete calculation dependencies"
                )

        elif dependencies[uid]:
            raise ValueError("Missing scientific calculation")

    for uid in objects:

        for dep in dependencies[uid]:
            if uid not in dependents[dep]:
                raise ValueError(
                    "Inconsistent scientific dependency"
                )

        for dep in dependents[uid]:
            if uid not in dependencies[dep]:
                raise ValueError(
                    "Inconsistent scientific dependent"
                )

    transitive = resolve_transitive_dependents(
        dependencies,
        dependents,
    )

    has_multiple_levels = any(
        dependencies[uid] and dependents[uid]
        for uid in objects
    )

    requires_ordered_recalculation = (
        has_multiple_levels
        and any(
            len(dependencies[uid]) > 1
            or len(dependents[uid]) > 1
            for uid in objects
        )
    )

    requires_ordered_recalculation = (
        requires_ordered_recalculation
        or any(
            item.getCalculation() is not None
            and not dependencies[uid]
            for uid, item in objects.items()
        )
    )

    return objects, transitive, requires_ordered_recalculation


def validate_save_queue(view, save_queue):
    """Validate the complete queue before executing native writes."""

    if not isinstance(save_queue, dict) or not save_queue:
        raise ValueError("Invalid scientific save queue")

    checker = TrimetaSubmitAdapter(
        view.context,
        view.request,
    )

    protect_read(view.context)

    samples = {}
    operations = []
    allowed_objects = {}
    dependency_targets = {}
    calculated_samples = set()
    deferred_samples = set()

    for uid in sorted(save_queue):

        if not isinstance(uid, string_types):
            raise ValueError("Invalid analysis UID")

        if not api.is_uid(uid):
            raise ValueError("Invalid analysis UID")

        fields = save_queue[uid]

        if not isinstance(fields, dict) or not fields:
            raise ValueError("Invalid scientific fields")

        analysis = api.get_object_by_uid(uid)

        if analysis is None:
            raise ValueError("Unknown scientific analysis")

        if object_uid(analysis) != uid:
            raise ValueError("Scientific analysis UID mismatch")

        sample = checker._check_analysis(analysis)

        sample_uid = object_uid(sample)

        if sample_uid not in samples:

            scope = resolve_sample_analyses(sample)

            objects, dependents, deferred = validate_dependency_scope(
                scope
            )

            if deferred:
                deferred_samples.add(sample_uid)

            allowed_objects.update(objects)
            dependency_targets.update(dependents)

            if any(item.getCalculation() is not None
                   for item in scope):
                calculated_samples.add(sample_uid)

            samples[sample_uid] = sample

        expected = allowed_objects.get(uid)

        if (
            expected is None
            or aq_base(expected) is not aq_base(analysis)
        ):
            raise Unauthorized("Analysis outside scientific scope")

        manager = queryAdapter(
            analysis,
            interface=IDataManager,
        )

        if manager is None:
            raise ValueError("Missing native data manager")

        if sample_uid in deferred_samples:

            if type(manager) is not RoutineAnalysisDataManager:

                raise ValueError(
                    "Unsupported deferred native data manager"
                )

        interim_keys = frozenset()

        if (
            analysis.getCalculation() is not None
            and not analysis.getDependencies()
        ):
            interim_keys = fixed_interim_keys(analysis)

        for name in sorted(fields, key=lambda n: (n != "Method", n)):

            is_interim = name in interim_keys
            value = fields[name]

            if is_interim:

                if getattr(
                        analysis.getCalculation(),
                        "trimeta_variable_repetitions", False):
                    value = validate_dynamic_repetition_value(value)
                else:
                    value = validate_interim_value(value)

            if name not in QUALIFIED_FIELDS and not is_interim:
                raise ValueError(
                    "Unqualified scientific field: {}".format(name)
                )

            if sample_uid in calculated_samples:

                if name in ("Unit", "Method", "Instrument"):

                    if (
                        analysis.getCalculation() is not None
                        or analysis.getDependencies()
                        or dependency_targets[uid]
                    ):
                        raise Unauthorized(
                            "Scientific metadata belongs to calculation graph"
                        )

                elif name != "Result" and not is_interim:
                    raise ValueError(
                        "Calculated scope field not yet qualified"
                    )

                if (
                    analysis.getCalculation() is not None
                    and not is_interim
                ):
                    raise Unauthorized(
                        "Direct calculated result editing denied"
                    )

                if is_interim:

                    checker._check_field(
                        analysis, "Result"
                    )

                    result_field = analysis.getField("Result")

                    if not result_field.checkPermission(
                        "set", analysis
                    ):
                        raise Unauthorized(
                            "Calculated result editing denied"
                        )

                for dep_uid in sorted(
                    dependency_targets[uid]
                ):

                    dependent = allowed_objects[dep_uid]

                    checker._check_analysis(dependent)

                    checker._check_field(
                        dependent, "Result"
                    )

                    result_field = dependent.getField("Result")

                    if not result_field.checkPermission(
                        "set", dependent
                    ):
                        raise Unauthorized(
                            "Dependent result editing denied"
                        )

            field_name = "InterimFields" if is_interim else name

            checker._check_field(
                analysis, field_name
            )

            field = analysis.getField(field_name)

            if not field.checkPermission("set", analysis):
                raise Unauthorized(
                    "Native field permission denied"
                )

            if name in ("Unit", "Method", "Instrument"):

                if not isinstance(value, string_types):
                    raise ValueError("Invalid scientific metadata")

                check_existing_result_metadata(
                    analysis, name, value
                )

            if name == "Unit":

                if not isinstance(value, string_types):
                    raise ValueError("Invalid scientific unit")

                allowed_units = set(
                    item.get("ResultValue")
                    for item in view.get_unit_vocabulary(analysis)
                    if not item.get("disabled")
                )

                if value not in allowed_units:
                    raise Unauthorized("Scientific unit not allowed")

            if name == "Method":

                if not isinstance(value, string_types):
                    raise ValueError("Invalid scientific method")

                allowed_methods = set(
                    item.get("ResultValue")
                    for item in view.get_methods_vocabulary(analysis)
                    if not item.get("disabled")
                )

                if value not in allowed_methods:
                    raise Unauthorized("Scientific method not allowed")

                method = None

                if value:
                    if not api.is_uid(value):
                        raise Unauthorized("Invalid scientific method UID")

                    method = api.get_object_by_uid(value, None)

                    if (
                        method is None
                        or api.get_portal_type(method) != "Method"
                        or not api.is_active(method)
                        or not getSecurityManager().checkPermission(
                            "View", method
                        )
                    ):
                        raise Unauthorized("Scientific method unavailable")

                    protect_read(method)

                instrument = analysis.getInstrument()

                if instrument is not None:

                    protect_read(instrument)

                    compatible = set()

                    if method is not None:
                        compatible = set(
                            item.get("ResultValue")
                            for item in view.get_instruments_vocabulary(
                                analysis, method=method
                            )
                            if not item.get("disabled")
                        )

                    if api.get_uid(instrument) not in compatible:

                        if "Instrument" not in fields:
                            raise Unauthorized(
                                "Incompatible scientific instrument"
                            )

                        checker._check_field(analysis, "Instrument")

                        if not analysis.getField("Instrument").checkPermission(
                            "set", analysis
                        ):
                            raise Unauthorized(
                                "Native instrument permission denied"
                            )

                        operations.append((
                            analysis,
                            "Instrument",
                            "",
                            frozenset([uid]),
                            sample_uid in deferred_samples,
                        ))

            if name == "Instrument":

                if not isinstance(value, string_types):
                    raise ValueError("Invalid scientific instrument")

                service = analysis.getAnalysisService()

                if service is None:
                    raise Unauthorized("Scientific service unavailable")

                protect_read(service)

                method = analysis.getMethod()

                if "Method" in fields:
                    method_uid = fields["Method"]
                    method = (
                        api.get_object_by_uid(method_uid, None)
                        if method_uid else None
                    )

                    if value and method is None:
                        raise Unauthorized(
                            "Instrument requires compatible method"
                        )

                if method is not None:
                    protect_read(method)

                allowed_instruments = set(
                    item.get("ResultValue")
                    for item in view.get_instruments_vocabulary(
                        analysis, method=method
                    )
                    if not item.get("disabled")
                )

                if value not in allowed_instruments:
                    raise Unauthorized("Scientific instrument not allowed")

                if value:

                    if not api.is_uid(value):
                        raise Unauthorized("Invalid instrument UID")

                    instrument = api.get_object_by_uid(value, None)

                    if (
                        instrument is None
                        or api.get_portal_type(instrument) != "Instrument"
                        or not api.is_active(instrument)
                        or not instrument.isValid()
                        or not getSecurityManager().checkPermission(
                            "View", instrument
                        )
                    ):
                        raise Unauthorized("Scientific instrument unavailable")

                    protect_read(instrument)

            permitted_updates = set([uid])

            if sample_uid in calculated_samples:
                permitted_updates.update(
                    dependency_targets[uid]
                )

            operations.append((
                analysis,
                name,
                value,
                frozenset(permitted_updates),
                sample_uid in deferred_samples,
            ))

    return (
        tuple(samples[uid] for uid in sorted(samples)),
        tuple(operations),
        allowed_objects,
        dependency_targets,
    )


def apply_ajax_save_queue(view, save_queue):
    """Execute native AJAX field writes and revisions atomically.

    Internal server operation.

    The HTTP caller must validate POST and CSRF.
    The caller must roll back on subsequent response failures.
    No independent transaction commit is performed.
    """

    checkpoint = transaction.savepoint(optimistic=True)

    try:

        samples, operations, allowed, targets = validate_save_queue(
            view,
            save_queue,
        )

        def mutate():

            before = dict(
                (uid, collect_analysis(item))
                for uid, item in allowed.items()
            )

            states = dict(
                (uid, api.get_workflow_status_of(item))
                for uid, item in allowed.items()
            )

            sample_states = tuple(
                api.get_workflow_status_of(sample)
                for sample in samples
            )

            updated = {}
            deferred_updates = {}
            pending_calculations = set()

            for analysis, name, value, permitted, deferred in operations:

                source_uid = object_uid(analysis)

                before_metadata = (
                    collect_analysis(analysis)
                    if name in ("Unit", "Method", "Instrument") else None
                )

                if deferred:

                    manager = DeferredAnalysisDataManager(
                        analysis
                    )

                    objects = manager.set(name, value)

                    pending_calculations.update(
                        permitted.difference([source_uid])
                    )

                    if analysis.getCalculation() is not None:
                        pending_calculations.add(source_uid)

                else:

                    objects = view.set_field(
                        analysis,
                        name,
                        value,
                    )

                if name == "Unit":
                    if analysis.getUnit() != value:
                        raise ValueError("Scientific unit not persisted")

                    expected_unit = dict(before_metadata)
                    expected_unit["unit"] = collect_analysis(analysis)["unit"]

                    if collect_analysis(analysis) != expected_unit:
                        raise ValueError("Unexpected scientific unit side effect")

                if name == "Method":

                    method = analysis.getMethod()
                    actual = api.get_uid(method) if method else ""

                    if actual != value:
                        raise ValueError("Scientific method not persisted")

                    current = collect_analysis(analysis)
                    expected = dict(before_metadata)
                    expected["method_uid"] = current["method_uid"]

                    if current != expected:
                        raise ValueError("Unexpected scientific method side effect")

                if name == "Instrument":

                    instrument = analysis.getInstrument()
                    actual = api.get_uid(instrument) if instrument else ""

                    if actual != value:
                        raise ValueError("Scientific instrument not persisted")

                    current = collect_analysis(analysis)
                    expected = dict(before_metadata)
                    expected["instrument_uid"] = current["instrument_uid"]

                    if current != expected:
                        raise ValueError("Unexpected instrument side effect")

                if not objects:
                    raise ValueError(
                        "Native scientific field update failed"
                    )

                target_found = False

                for obj in objects:

                    uid = object_uid(obj)

                    expected = allowed.get(uid)

                    if uid not in permitted:
                        raise ValueError(
                            "Unexpected dependent mutation scope"
                        )

                    if (
                        expected is None
                        or aq_base(expected) is not aq_base(obj)
                    ):
                        raise ValueError(
                            "Unexpected scientific mutation scope"
                        )

                    if aq_base(obj) is aq_base(analysis):
                        target_found = True

                    updated[uid] = obj

                    if deferred:
                        deferred_updates[uid] = obj

                if not deferred:

                    reported = set(
                        object_uid(item)
                        for item in objects
                    )

                    for dep_uid in sorted(
                        permitted.difference([source_uid])
                    ):

                        dependent = allowed[dep_uid]

                        validate_calculated_result(
                            dependent
                        )

                        if (
                            dependent.getResult() not in (None, "")
                            and dep_uid not in reported
                        ):
                            raise ValueError(
                                "Unreported scientific mutation"
                            )

                if not target_found:
                    raise ValueError(
                        "Native field update omitted its target"
                    )

            # Every ancestor has strictly more downstream nodes
            # than its descendants in the validated acyclic graph.
            # This ordering therefore respects all dependencies.
            ordered = sorted(
                pending_calculations,
                key=lambda uid: (-len(targets[uid]), uid),
            )

            for uid in ordered:

                item = allowed[uid]

                if missing_calculation_inputs(item):

                    item.setResult("")

                    validate_calculated_result(item)

                else:

                    success = item.calculateResult(
                        override=True,
                        cascade=False,
                    )

                    validate_calculated_result(
                        item,
                        success=bool(success),
                    )

                updated[uid] = item
                deferred_updates[uid] = item

            # Publish native modification events only after the
            # complete deferred graph has been recalculated.
            for uid in sorted(deferred_updates):

                deferred_updates[uid].reindexObject()

            for uid in sorted(deferred_updates):

                modified(deferred_updates[uid])

            # Preserve the native AJAX edited notifications.
            for uid in sorted(updated):
                view.notify_edited(updated[uid])

            for uid, item in allowed.items():

                after = collect_analysis(item)

                if after["calculation"] != before[uid]["calculation"]:
                    raise ValueError(
                        "Shared scientific calculation modified"
                    )

                if after["dependencies"] != before[uid]["dependencies"]:
                    raise ValueError(
                        "Scientific dependency graph modified"
                    )

                if after != before[uid] and uid not in updated:
                    raise ValueError(
                        "Unreported scientific mutation"
                    )

                if api.get_workflow_status_of(item) != states[uid]:
                    raise ValueError(
                        "Unexpected analysis workflow mutation"
                    )

            if tuple(
                api.get_workflow_status_of(sample)
                for sample in samples
            ) != sample_states:
                raise ValueError(
                    "Unexpected sample workflow mutation"
                )

            return tuple(
                updated[uid]
                for uid in sorted(updated)
            )

        updated, snapshots = apply_scientific_mutations(
            samples,
            mutate,
        )

        return updated, snapshots

    except Exception:

        try:
            checkpoint.rollback()

        except Exception:
            transaction.doom()
            raise

        raise

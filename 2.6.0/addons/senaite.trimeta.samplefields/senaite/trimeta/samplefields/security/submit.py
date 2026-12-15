# -*- coding: utf-8 -*-
"""Atomic scientific submission of routine analyses."""

from senaite.trimeta.samplefields.security.metadata import (
    check_existing_result_metadata,
)

import transaction

from AccessControl import Unauthorized
from AccessControl import getSecurityManager
from Acquisition import aq_base
from bika.lims import api
from bika.lims.browser.workflow.analysis import (
    WorkflowActionSubmitAdapter,
)
from bika.lims.interfaces import IAnalysisRequest
from bika.lims.interfaces import IWorksheet
from bika.lims.interfaces import ISubmitted
from plone.protect import CheckAuthenticator

from senaite.core.permissions import (
    EditResults,
    EditFieldResults,
    FieldEditAnalysisResult,
)

from senaite.trimeta.samplefields.security.lifecycle import (
    authenticated_actor,
)
from senaite.trimeta.samplefields.security.ledger import (
    read_ledger,
)
from senaite.trimeta.samplefields.security.resolver import (
    protect_read,
)
from senaite.trimeta.samplefields.security.revision import (
    apply_scientific_mutations,
    protected_scientific_snapshot,
)
from senaite.trimeta.samplefields.security.snapshot import (
    object_uid,
)


MISSING = object()


class TrimetaSubmitAdapter(WorkflowActionSubmitAdapter):
    """Submit routine analyses with trusted scientific evidence."""

    def __call__(self, action, objects):

        if action != "submit":
            raise ValueError("Invalid scientific submission action")

        if self.request.get("REQUEST_METHOD") != "POST":
            raise Unauthorized("Scientific submission requires POST")

        CheckAuthenticator(self.request)

        checkpoint = transaction.savepoint(optimistic=True)

        try:
            submitted = self._submit(objects)
            return self.success(submitted)

        except Exception:
            checkpoint.rollback()
            raise

    def _check_analysis(self, analysis, acknowledge=False):

        if getattr(analysis, "portal_type", None) != "Analysis":
            raise ValueError(
                "Unsupported scientific submission scope"
            )

        sample = analysis.getRequest()

        protect_read(sample)
        protect_read(analysis)

        if IAnalysisRequest.providedBy(self.context):

            if aq_base(sample) is not aq_base(self.context):
                raise Unauthorized("Analysis outside sample context")

        elif IWorksheet.providedBy(self.context):

            worksheet = analysis.getWorksheet()

            if (
                worksheet is None
                or aq_base(worksheet) is not aq_base(self.context)
            ):
                raise Unauthorized("Analysis outside worksheet context")

        else:
            raise Unauthorized("Invalid submission context")

        manager = getSecurityManager()

        authenticated_actor(manager, sample)

        if acknowledge:

            if (
                api.get_workflow_status_of(analysis)
                != "to_be_verified"
                or not ISubmitted.providedBy(analysis)
            ):
                raise Unauthorized(
                    "Analysis not previously submitted"
                )

            if not manager.checkPermission("View", analysis):
                raise Unauthorized("Scientific analysis access denied")

            if not manager.checkPermission("View", sample):
                raise Unauthorized("Scientific sample access denied")

            if not api.is_active(sample):
                raise Unauthorized("Inactive scientific sample")

            if analysis.getSubmittedBy() != manager.getUser().getId():
                raise Unauthorized(
                    "Previous submission belongs to another analyst"
                )

            ledger = read_ledger(sample)

            if (
                protected_scientific_snapshot(sample)[2]
                != ledger["snapshot"][2]
            ):
                raise ValueError(
                    "Scientific submission integrity mismatch"
                )

            return sample


        permission = (
            EditFieldResults
            if analysis.getPointOfCapture() == "field"
            else EditResults
        )

        for required in (
            permission,
            FieldEditAnalysisResult,
            "View",
        ):
            if not manager.checkPermission(required, analysis):
                raise Unauthorized("Scientific result editing denied")

        if not manager.checkPermission("View", sample):
            raise Unauthorized("Scientific sample access denied")

        if not api.is_active(sample):
            raise Unauthorized("Inactive scientific sample")

        state = api.get_workflow_status_of(analysis)

        allowed_states = ["unassigned", "assigned"]

        if analysis.getPointOfCapture() == "field":
            allowed_states.append("registered")

        if state not in allowed_states:
            raise Unauthorized("Scientific analysis is not editable")

        return sample

    def _check_field(self, analysis, name):

        field = analysis.getField(name)

        if field is None:
            raise ValueError(
                "Unknown scientific field: {}".format(name)
            )

        permission = getattr(field, "write_permission", None)

        if not permission:
            raise Unauthorized("Missing field write permission")

        if not getSecurityManager().checkPermission(
            permission, analysis
        ):
            raise Unauthorized(
                "Scientific field editing denied: {}".format(name)
            )

    def _plan_metadata(self, analysis):
        """Reuse qualified AJAX validation without a separate revision."""

        from six import string_types
        from zope.component import queryMultiAdapter

        from senaite.trimeta.samplefields.security.ajax import (
            validate_save_queue,
        )

        from senaite.trimeta.samplefields.security.http import (
            ScientificListingMixin,
        )

        from senaite.trimeta.samplefields.security.snapshot import (
            collect_analysis,
        )

        uid = object_uid(analysis)
        sample = analysis.getRequest()
        fields = {}

        unit = self.get_form_value(
            "Unit", uid, default=MISSING
        )

        if unit is not MISSING:

            if not isinstance(unit, string_types):
                raise ValueError("Invalid scientific unit")

            check_existing_result_metadata(
                analysis, "Unit", unit
            )

            if unit != (analysis.getUnit() or ""):
                raise Unauthorized(
                    "Scientific unit must be saved before submission"
                )

        for name in ("Method", "Instrument"):

            value = self.get_form_value(
                name, uid, default=MISSING
            )

            if value is MISSING:
                continue

            if value is None:
                value = ""

            if not isinstance(value, string_types):
                raise ValueError("Invalid scientific metadata")

            current = getattr(
                analysis, "getRaw" + name
            )() or ""

            if value != current:
                fields[name] = value

        if "Instrument" not in fields:

            instrument = analysis.getInstrument()

            if analysis.getRawInstrument() and instrument is None:
                raise Unauthorized(
                    "Assigned scientific instrument unavailable"
                )

            if instrument is not None:

                protect_read(instrument)

                if (
                    api.get_portal_type(instrument) != "Instrument"
                    or not api.is_active(instrument)
                    or not getSecurityManager().checkPermission(
                        "View", instrument
                    )
                ):
                    raise Unauthorized(
                        "Assigned scientific instrument unavailable"
                    )

                certificate = instrument.getLatestValidCertification()

                if certificate is not None:
                    protect_read(certificate)

                if not instrument.isValid():
                    raise Unauthorized(
                        "Assigned scientific instrument invalid"
                    )

        raw_method = analysis.getRawMethod() or ""
        raw_instrument = analysis.getRawInstrument() or ""

        if not fields and not raw_method and not raw_instrument:
            return []

        service = analysis.getAnalysisService()

        if service is None:
            raise Unauthorized(
                "Scientific service unavailable"
            )

        protect_read(service)

        table_name = (
            "table_field_analyses"
            if analysis.getPointOfCapture() == "field"
            else "table_lab_analyses"
        )

        view = queryMultiAdapter(
            (sample, self.request),
            name=table_name,
        )

        if not isinstance(view, ScientificListingMixin):
            raise ValueError("Missing scientific submission listing")

        if raw_method and "Method" not in fields:

            method = analysis.getMethod()

            if method is None:
                raise Unauthorized(
                    "Assigned scientific method unavailable"
                )

            protect_read(method)

            if (
                api.get_portal_type(method) != "Method"
                or not api.is_active(method)
                or api.get_uid(method) != raw_method
                or not getSecurityManager().checkPermission(
                    "View", method
                )
            ):
                raise Unauthorized(
                    "Assigned scientific method unavailable"
                )

            allowed_methods = set(
                item.get("ResultValue")
                for item in view.get_methods_vocabulary(analysis)
                if not item.get("disabled")
            )

            if raw_method not in allowed_methods:
                raise Unauthorized(
                    "Assigned scientific method not allowed"
                )

        if (
            raw_instrument
            and "Instrument" not in fields
            and "Method" not in fields
        ):

            allowed_instruments = set(
                item.get("ResultValue")
                for item in view.get_instruments_vocabulary(
                    analysis,
                    method=analysis.getMethod(),
                )
                if not item.get("disabled")
            )

            if raw_instrument not in allowed_instruments:
                raise Unauthorized(
                    "Assigned scientific instrument incompatible"
                )

        if not fields:
            return []

        samples, planned, allowed, targets = validate_save_queue(
            view,
            {uid: fields},
        )

        if len(samples) != 1:
            raise ValueError("Unexpected submission metadata scope")

        operations = []

        for target, name, value, permitted, deferred in planned:

            if (
                object_uid(target) != uid
                or name not in ("Method", "Instrument")
                or permitted != frozenset([uid])
            ):
                raise ValueError("Unexpected metadata mutation plan")

            def apply(value, target=target, name=name):

                before = dict(
                    (key, collect_analysis(item))
                    for key, item in allowed.items()
                )

                getattr(target, "set" + name)(value or None)

                actual = getattr(
                    target, "getRaw" + name
                )() or ""

                if actual != value:
                    raise ValueError(
                        "Scientific metadata not persisted"
                    )

                key = name.lower() + "_uid"

                current = collect_analysis(target)

                expected = dict(before[uid])
                expected[key] = current[key]

                if current != expected:
                    raise ValueError(
                        "Unexpected submission metadata side effect"
                    )

                for other_uid, item in allowed.items():

                    if other_uid == uid:
                        continue

                    if collect_analysis(item) != before[other_uid]:
                        raise ValueError(
                            "Unexpected dependent metadata mutation"
                        )

            operations.append((apply, value))

        return operations

    def _plan_fields(self, analysis, interims):

        uid = object_uid(analysis)

        operations = self._plan_metadata(analysis)

        fields = (
            ("Remarks", analysis.getRemarks, analysis.setRemarks),
            ("Analyst", analysis.getAnalyst, analysis.setAnalyst),
            ("Uncertainty", analysis.getUncertainty,
             analysis.setUncertainty),
            ("DetectionLimitOperand",
             analysis.getDetectionLimitOperand,
             analysis.setDetectionLimitOperand),
            ("Hidden", analysis.getHidden, analysis.setHidden),
            ("Result", analysis.getResult, analysis.setResult),
        )

        for name, getter, setter in fields:

            value = self.get_form_value(
                name, uid, default=MISSING
            )

            if value is MISSING:
                continue

            current = getter()

            if name == "Hidden":
                value = value in ("on", True)

            if value == current:
                continue

            if name == "Result" and (
                    analysis.getCalculation() is not None or analysis.getDependents()):
                raise Unauthorized("Save and recalculate before submitting")
            self._check_field(analysis, name)

            operations.append((setter, value))

        if uid in interims:

            value = interims[uid]

            if value != analysis.getInterimFields():
                if analysis.getCalculation() is not None or analysis.getDependents():
                    raise Unauthorized("Save calculation inputs before submitting")

                self._check_field(analysis, "InterimFields")

                # Interim fields must be stored before the result.
                operations.insert(
                    0,
                    (analysis.setInterimFields, value),
                )

        return operations

    def _submission_dependencies(self, objects):

        selected = set(object_uid(item) for item in objects)
        visiting = set()
        visited = set()
        pending = []

        def visit(analysis):

            uid = object_uid(analysis)

            if uid in visiting:
                raise ValueError(
                    "Cyclic scientific submission dependencies"
                )

            if uid in visited:
                return

            visiting.add(uid)

            for dependency in analysis.getDependencies():

                if getattr(
                    dependency, "portal_type", None
                ) != "Analysis":
                    raise Unauthorized(
                        "Unsupported scientific dependency"
                    )

                if aq_base(dependency.getRequest()) is not aq_base(
                    analysis.getRequest()
                ):
                    raise Unauthorized(
                        "Dependency outside scientific sample"
                    )

                if ISubmitted.providedBy(dependency):
                    continue

                dep_uid = object_uid(dependency)

                if dep_uid not in selected and dep_uid not in visited:

                    self._check_analysis(dependency)

                    if (
                        dependency.getPointOfCapture()
                        != analysis.getPointOfCapture()
                    ):
                        raise Unauthorized(
                            "Dependency outside capture scope"
                        )

                    if self._plan_metadata(dependency):
                        raise Unauthorized(
                            "Dependency metadata must be saved first"
                        )

                    pending.append(dependency)

                visit(dependency)

            visiting.remove(uid)
            visited.add(uid)

        for analysis in objects:
            visit(analysis)

        return list(objects) + pending

    def _submit_ajax(self, objects):
        """Acknowledge prior submissions without repeating mutations."""

        pending = []
        acknowledged = []

        for analysis in objects:

            if (
                api.get_workflow_status_of(analysis)
                == "to_be_verified"
                and ISubmitted.providedBy(analysis)
            ):
                self._check_analysis(
                    analysis,
                    acknowledge=True,
                )
                acknowledged.append(analysis)

            else:
                pending.append(analysis)

        submitted = self._submit(pending) if pending else []

        return submitted + acknowledged

    def _submit(self, objects):
        """Internal server operation; no independent commit."""

        objects = list(objects)

        if not objects:
            raise ValueError("Empty scientific submission")

        checkpoint = transaction.savepoint(optimistic=True)

        try:

            protect_read(self.context)

            samples = {}
            selected = set()
            operations = []

            interims = self.get_interims_data()

            if not isinstance(interims, dict):
                raise ValueError("Invalid interim data")

            # Validate every object and field before any mutation.
            for analysis in objects:

                sample = self._check_analysis(analysis)

                uid = object_uid(analysis)

                if uid in selected:
                    raise ValueError("Duplicate submitted analysis")

                selected.add(uid)

                samples[object_uid(sample)] = sample

                operations.extend(
                    self._plan_fields(analysis, interims)
                )

            affected = self._submission_dependencies(
                objects
            )

            ordered_samples = tuple(
                samples[uid] for uid in sorted(samples)
            )

            def mutate():

                for setter, value in operations:
                    setter(value)

            # Submission must not replace a calculated value or promote
            # an incomplete graph. Use the same checks as the save queue.
            from senaite.trimeta.samplefields.security.ajax import (
                missing_calculation_inputs, validate_calculated_result,
            )
            for item in affected:
                if item.getCalculation() is not None:
                    if missing_calculation_inputs(item):
                        raise ValueError("Incomplete scientific calculation")
                    validate_calculated_result(item)

            # Persist scientific revisions before native transitions.
            result, snapshots = apply_scientific_mutations(
                ordered_samples,
                mutate,
            )

            expected_ledgers = tuple(
                read_ledger(sample)
                for sample in ordered_samples
            )

            # Execute native workflow transitions.
            for analysis in objects:

                state = api.get_workflow_status_of(analysis)

                # A previous native transition may have promoted
                # submission to one of its dependencies.
                if (
                    state == "to_be_verified"
                    and ISubmitted.providedBy(analysis)
                ):
                    continue

                transitioned = self.do_action(
                    "submit", [analysis]
                )

                if not transitioned:
                    raise ValueError(
                        "Native scientific submission failed"
                    )

            # Do not accept a partially submitted batch.
            for analysis in affected:

                if (
                    api.get_workflow_status_of(analysis)
                    != "to_be_verified"
                    or not ISubmitted.providedBy(analysis)
                ):
                    raise ValueError(
                        "Incomplete scientific submission"
                    )

            # Native workflow effects must not silently change
            # the scientific evidence.
            for sample, expected in zip(
                ordered_samples, expected_ledgers
            ):

                if read_ledger(sample) != expected:
                    raise ValueError(
                        "Scientific ledger changed during submission"
                    )

                fingerprint = protected_scientific_snapshot(
                    sample
                )[2]

                if fingerprint != expected["snapshot"][2]:
                    raise ValueError(
                        "Untracked post-submission mutation"
                    )

            return affected

        except Exception:
            try:
                checkpoint.rollback()
            except Exception:
                transaction.doom()
                raise
            raise

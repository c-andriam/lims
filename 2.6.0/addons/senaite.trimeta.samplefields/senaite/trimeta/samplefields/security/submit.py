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

    def _check_analysis(self, analysis):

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

    def _plan_fields(self, analysis, interims):

        uid = object_uid(analysis)

        operations = []

        unit = self.get_form_value(
            "Unit", uid, default=MISSING
        )

        if unit is not MISSING:
            check_existing_result_metadata(
                analysis, "Unit", unit
            )

        fields = (
            ("Remarks", analysis.getRemarks, analysis.setRemarks),
            ("Instrument", analysis.getInstrument,
             analysis.setInstrument),
            ("Method", analysis.getMethod, analysis.setMethod),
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

            if name in ("Instrument", "Method"):
                current = api.get_uid(current) if current else None
                value = value or None

            elif name == "Hidden":
                value = value in ("on", True)

            if value == current:
                continue

            self._check_field(analysis, name)

            if name in ("Method", "Instrument"):
                check_existing_result_metadata(
                    analysis, name, value
                )

            operations.append((setter, value))

        if uid in interims:

            value = interims[uid]

            if value != analysis.getInterimFields():

                self._check_field(analysis, "InterimFields")

                # Interim fields must be stored before the result.
                operations.insert(
                    0,
                    (analysis.setInterimFields, value),
                )

        return operations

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

            ordered_samples = tuple(
                samples[uid] for uid in sorted(samples)
            )

            def mutate():

                for setter, value in operations:
                    setter(value)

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
            for analysis in objects:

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

            return objects

        except Exception:
            try:
                checkpoint.rollback()
            except Exception:
                transaction.doom()
                raise
            raise

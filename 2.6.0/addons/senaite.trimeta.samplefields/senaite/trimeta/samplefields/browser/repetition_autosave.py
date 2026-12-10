# -*- coding: utf-8 -*-
"""Transactional autosave for existing repetition measurements."""

import hashlib
import json
import math
import re
import transaction

from Acquisition import aq_base
from AccessControl import Unauthorized
from bika.lims import api
from senaite.app.listing.decorators import returns_safe_json
from plone.protect import CheckAuthenticator
from Products.Five.browser import BrowserView
from zope.component import getMultiAdapter

from senaite.trimeta.samplefields.compat import string_types
from senaite.trimeta.samplefields.browser.repetitions import (
    can_edit,
    revision,
)
from senaite.trimeta.samplefields.repetitions import KEYWORD


NUMBER = re.compile(
    r"^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
    r"(?:[eE][+-]?[0-9]+)?\Z"
)


def normalize(value):
    if not isinstance(value, string_types):
        raise ValueError("Invalid measurement type")

    value = value.strip().replace(",", ".")

    if not value:
        return ""

    if len(value) > 128 or not NUMBER.match(value):
        raise ValueError("Invalid numeric measurement")

    number = float(value)

    if math.isnan(number) or math.isinf(number):
        raise ValueError("Non-finite measurement")

    return value


def values_of(analysis):
    values = {}

    for field in analysis.getInterimFields():
        key = field.get("keyword", "")

        if not KEYWORD.match(key):
            raise ValueError("Unsupported interim field")

        if key in values:
            raise ValueError("Duplicate repetition")

        if field.get("hidden"):
            raise ValueError("Hidden repetition")

        if analysis.getField(key) is not None:
            raise ValueError("Conflicting repetition field")

        value = field.get("value", "")

        values[key] = normalize(
            "" if value is None else str(value)
        )

    expected = {
        "R{}".format(index)
        for index in range(1, len(values) + 1)
    }

    if len(values) < 2 or set(values) != expected:
        raise ValueError("Invalid repetition structure")

    return values


def can_autosave(analysis, request):
    if not can_edit(analysis, request):
        return False

    if analysis.getResultType() != "numeric":
        return False

    if analysis.getDependencies(with_retests=True):
        return False

    if analysis.getDependents(with_retests=True):
        return False

    field = analysis.getField("InterimFields")

    if field is None or not field.checkPermission(
            "set", analysis):
        return False

    try:
        values_of(analysis)
    except ValueError:
        return False

    return True


def autosave_revision(analysis):
    calculation = analysis.getCalculation()

    snapshot = [
        getattr(analysis, "_trimeta_repetition_revision", 0),
        revision(analysis),
        calculation.getFormula(),
        calculation.getPythonImports(),
        calculation.getInterimFields(),
    ]

    return hashlib.sha256(
        json.dumps(
            snapshot,
            sort_keys=True,
            default=str,
        ).encode("utf-8")
    ).hexdigest()


def protect_read(obj):
    base = aq_base(obj)

    if base._p_jar is not None:
        base._p_jar.readCurrent(base)


class RepetitionAutosaveView(BrowserView):

    @returns_safe_json
    def response(self, payload, status=200):
        self.request.response.setStatus(status)

        self.request.response.setHeader(
            "Content-Type",
            "application/json; charset=utf-8",
        )

        self.request.response.setHeader(
            "Cache-Control",
            "no-store",
        )

        return payload

    def __call__(self):
        analysis = self.context

        if self.request.get("REQUEST_METHOD") != "POST":
            return self.response(
                {"saved": False}, 405
            )

        CheckAuthenticator(self.request)

        if not can_autosave(analysis, self.request):
            raise Unauthorized("Repetition autosave forbidden")

        checkpoint = transaction.savepoint(optimistic=True)

        try:
            calculation = analysis.getCalculation()
            sample = analysis.getRequest()

            for obj in (analysis, calculation, sample):
                protect_read(obj)

            if not can_autosave(analysis, self.request):
                raise Unauthorized("Analysis no longer editable")

            if self.request.form.get("revision") != (
                    autosave_revision(analysis)):
                raise ValueError("Stale analysis revision")

            key = self.request.form.get("keyword", "")

            values = values_of(analysis)

            if not isinstance(key, string_types) or key not in values:
                raise ValueError("Unknown repetition")

            value = normalize(
                self.request.form.get("value")
            )

            state = api.get_workflow_status_of(analysis)

            calculation_uid = api.get_uid(calculation)

            changed = values[key] != value

            from senaite.trimeta.samplefields.security.ajax import (
                apply_ajax_save_queue,
                validate_save_queue,
            )
            from senaite.trimeta.samplefields.security.revision import (
                capture_revision,
            )

            name = (
                "table_field_analyses"
                if analysis.getPointOfCapture() == "field"
                else "table_lab_analyses"
            )

            listing = getMultiAdapter(
                (sample, self.request),
                name=name,
            )

            listing._check_scientific_request()

            uid = api.get_uid(analysis)
            queue = {uid: {key: value}}

            listing._check_capture_scope(queue)

            if changed:
                values[key] = value

                updated, snapshots = apply_ajax_save_queue(
                    listing,
                    queue,
                )

                if set(api.get_uid(obj) for obj in updated) != {uid}:
                    raise ValueError("Unexpected autosave mutation scope")

                if analysis.getDetectionLimitOperand():
                    raise ValueError("Unexpected detection operand")

                if all(values.values()):
                    result = analysis.getResult()

                    if result in (None, "", "NA", "0/0"):
                        raise ValueError("Native calculation failed")

                    number = float(result)

                    if math.isnan(number) or math.isinf(number):
                        raise ValueError("Invalid calculated result")

            else:
                validate_save_queue(listing, queue)
                capture_revision(sample)

            if values_of(analysis) != values:
                raise ValueError("Measurement postcondition failed")

            if api.get_uid(analysis.getCalculation()) != calculation_uid:
                raise ValueError("Calculation changed unexpectedly")

            if api.get_workflow_status_of(analysis) != state:
                raise ValueError("Workflow changed unexpectedly")

            if not all(values.values()) and analysis.getResult():
                raise ValueError("Incomplete calculated result")

            if changed:
                analysis._trimeta_repetition_revision = (
                    getattr(
                        analysis,
                        "_trimeta_repetition_revision",
                        0,
                    ) + 1
                )

            name = (
                "table_field_analyses"
                if analysis.getPointOfCapture() == "field"
                else "table_lab_analyses"
            )

            listing = getMultiAdapter(
                (sample, self.request),
                name=name,
            )

            uid = api.get_uid(analysis)

            listing.contentFilter["UID"] = [uid]

            rows = listing.get_folderitems()

            matching = [
                row for row in rows
                if row.get("uid") == uid
            ]

            if len(matching) != 1:
                raise ValueError("Native analysis row unavailable")

            row = matching[0]

            metadata = row.get("trimeta_autosave", {})

            if metadata.get("revision") != autosave_revision(analysis):
                raise ValueError("Native row revision mismatch")

            if metadata.get("values") != values:
                raise ValueError("Native row measurement mismatch")

            return self.response({
                "saved": True,
                "folderitems": [row],
                "form_id": listing.form_id,
                "values": values,
                "result": analysis.getResult(),
                "revision": autosave_revision(analysis),
            })

        except ValueError as error:
            checkpoint.rollback()

            return self.response({
                "saved": False,
                "error": str(error),
            }, 409)

        except Exception:
            checkpoint.rollback()
            raise

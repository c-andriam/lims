# -*- coding: utf-8 -*-
"""Scientific HTTP boundary for Trimeta result listings."""


class ScientificListingMixin(object):

    scientific_readonly = False
    scientific_capture_point = None

    def _check_scientific_request(self):

        from AccessControl import Unauthorized
        from AccessControl import getSecurityManager
        from plone.protect import CheckAuthenticator
        from ZPublisher.HTTPRequest import HTTPRequest

        from senaite.core.permissions import (
            ManageAnalysisRequests,
            ViewResults,
        )

        from bika.lims.interfaces import (
            IAnalysisRequest,
            IWorksheet,
        )

        from senaite.trimeta.samplefields.security.lifecycle import (
            authenticated_actor,
        )

        if not isinstance(self.request, HTTPRequest):
            raise Unauthorized("Scientific HTTP request required")

        if self.request.get("REQUEST_METHOD") != "POST":
            raise Unauthorized("Scientific mutation requires POST")

        manager = getSecurityManager()

        try:

            authenticated_actor(manager, self.context)

        except ValueError:

            raise Unauthorized(
                "Scientific authentication required"
            )

        CheckAuthenticator(self.request)

        if not manager.checkPermission("View", self.context):
            raise Unauthorized("Scientific context access denied")

        if IAnalysisRequest.providedBy(self.context):
            permission = ManageAnalysisRequests

        elif IWorksheet.providedBy(self.context):
            permission = ViewResults

        else:
            raise Unauthorized("Unsupported scientific context")

        if not manager.checkPermission(permission, self.context):
            raise Unauthorized("Scientific listing access denied")

        if self.scientific_readonly or not self.allow_edit:
            raise Unauthorized("Scientific listing is read-only")

    def _check_capture_scope(self, save_queue):

        from AccessControl import Unauthorized
        from bika.lims import api

        if not isinstance(save_queue, dict) or not save_queue:
            raise ValueError("Invalid scientific save queue")

        if self.scientific_capture_point is None:
            return

        for uid in save_queue:

            if not api.is_uid(uid):
                raise ValueError("Invalid scientific analysis UID")

            analysis = api.get_object_by_uid(uid)

            if (
                analysis is None
                or api.get_portal_type(analysis) != "Analysis"
            ):
                raise Unauthorized("Unsupported scientific analysis")

            if (
                analysis.getPointOfCapture()
                != self.scientific_capture_point
            ):
                raise Unauthorized("Analysis outside capture scope")

    def _scientific_submit_response(self):

        from AccessControl import Unauthorized
        from bika.lims import api
        from bika.lims.interfaces import IWorkflowActionAdapter
        from zope.component import queryMultiAdapter

        from senaite.trimeta.samplefields.security.submit import (
            TrimetaSubmitAdapter,
        )

        payload = self.get_json()

        if not isinstance(payload, dict):
            raise ValueError("Invalid scientific transition payload")

        uids = payload.get("uids")
        chained = payload.get("chained_uids")

        if (
            not isinstance(uids, list)
            or not uids
            or not isinstance(chained, list)
        ):
            raise ValueError("Invalid scientific submission selection")

        for uid in uids + chained:
            if not isinstance(uid, basestring) or not api.is_uid(uid):
                raise ValueError("Invalid scientific analysis UID")

        if len(set(uids)) != len(uids):
            raise ValueError("Duplicate scientific submission UID")

        self._check_capture_scope(
            dict((uid, {}) for uid in uids)
        )

        objects = []

        for uid in uids:

            analysis = api.get_object_by_uid(uid)

            if (
                analysis is None
                or api.get_portal_type(analysis) != "Analysis"
            ):
                raise Unauthorized(
                    "Unsupported scientific submission scope"
                )

            objects.append(analysis)

        adapter = queryMultiAdapter(
            (self.context, self.request),
            interface=IWorkflowActionAdapter,
            name="workflow_action_submit",
        )

        if not isinstance(adapter, TrimetaSubmitAdapter):
            raise Unauthorized(
                "Scientific submission adapter unavailable"
            )

        submitted = adapter._submit_ajax(objects)

        updated_uids = [
            api.get_uid(item)
            for item in submitted
        ]

        self.contentFilter["UID"] = updated_uids

        folderitems = self.get_folderitems()

        if not isinstance(folderitems, (tuple, list)):
            raise ValueError(
                "Invalid scientific submission response"
            )

        return {
            "count": len(folderitems),
            "uids": updated_uids,
            "folderitems": folderitems,
            "errors": {},
            "redirects": {},
        }


    def _scientific_replacement_response(self, payload):

        import json

        from Acquisition import aq_base
        from AccessControl import Unauthorized, getSecurityManager
        from ZPublisher.HTTPRequest import HTTPRequest
        from bika.lims import api
        from bika.lims.interfaces import IAnalysisRequest, IWorksheet

        from senaite.core.permissions import (
            ManageAnalysisRequests,
            ViewResults,
        )

        from senaite.trimeta.samplefields.security.lifecycle import (
            authenticated_actor,
        )
        from senaite.trimeta.samplefields.security.replacement import (
            replace_analysis,
        )
        from senaite.trimeta.samplefields.security.resolver import (
            protect_read,
        )

        if not isinstance(self.request, HTTPRequest):
            raise Unauthorized("Scientific HTTP request required")

        if self.scientific_readonly:
            raise Unauthorized("Scientific listing is read-only")

        manager = getSecurityManager()

        authenticated_actor(manager, self.context)
        protect_read(self.context)

        if not manager.checkPermission("View", self.context):
            raise Unauthorized("Scientific context access denied")

        uids = payload.get("uids")
        chained = payload.get("chained_uids")
        action = payload.get("transition")

        if not isinstance(uids, list) or len(uids) != 1:
            raise ValueError("Replacement requires one analysis")

        if not isinstance(chained, list):
            raise ValueError("Invalid chained UIDs")

        for uid in uids + chained:
            if not isinstance(uid, basestring) or not api.is_uid(uid):
                raise ValueError("Invalid scientific UID")

        self._check_capture_scope({uids[0]: {}})

        source = api.get_object_by_uid(uids[0])

        if source is None or api.get_portal_type(source) != "Analysis":
            raise Unauthorized("Unsupported replacement scope")

        if IAnalysisRequest.providedBy(self.context):

            permission = ManageAnalysisRequests

            if aq_base(source.getRequest()) is not aq_base(self.context):
                raise Unauthorized("Analysis outside sample context")

        elif IWorksheet.providedBy(self.context):

            permission = ViewResults
            worksheet = source.getWorksheet()

            if worksheet is None or (
                aq_base(worksheet) is not aq_base(self.context)
            ):
                raise Unauthorized("Analysis outside worksheet context")

        else:
            raise Unauthorized("Unsupported replacement context")

        if not manager.checkPermission(permission, self.context):
            raise Unauthorized("Scientific listing access denied")

        def invoke():

            response = super(
                ScientificListingMixin, self
            ).ajax_do_action_for()

            data = json.loads(response)

            if not isinstance(data, dict):
                raise ValueError("Invalid replacement response")

            if data.get("errors") != {}:
                raise ValueError("Native replacement returned errors")

            replacement_uid = source.getRawRetest()

            if not replacement_uid:
                raise ValueError("Native replacement missing")

            expected = set([uids[0], replacement_uid])

            if set(data.get("uids", [])) != expected:
                raise ValueError("Unexpected replacement response scope")

            return response

        response, snapshot = replace_analysis(
            source,
            action,
            invoke,
        )

        return response


    def ajax_do_action_for(self):

        import transaction

        from senaite.app.listing.decorators import (
            inject_runtime,
            returns_safe_json,
        )

        from AccessControl import Unauthorized
        from plone.protect import CheckAuthenticator

        if self.request.get("REQUEST_METHOD") != "POST":
            raise Unauthorized(
                "Scientific transition requires POST"
            )

        CheckAuthenticator(self.request)

        payload = self.get_json()

        if not isinstance(payload, dict):
            raise ValueError("Invalid transition payload")


        if payload.get("transition") in ("retract", "retest"):
            return self._scientific_replacement_response(payload)

        if payload.get("transition") != "submit":
            return super(
                ScientificListingMixin, self
            ).ajax_do_action_for()

        self._check_scientific_request()

        checkpoint = transaction.savepoint(
            optimistic=True
        )

        try:

            self.request.response.setHeader(
                "Content-Type",
                "application/json",
            )

            render = returns_safe_json(
                inject_runtime(
                    self._scientific_submit_response
                )
            )

            return render()

        except Exception:

            try:
                checkpoint.rollback()

            except Exception:
                transaction.doom()
                raise

            raise

    def _scientific_save_response(self):

        from bika.lims import api

        from senaite.trimeta.samplefields.security.ajax import (
            apply_ajax_save_queue,
        )

        payload = self.get_json()

        if not isinstance(payload, dict):
            raise ValueError("Invalid scientific JSON payload")

        save_queue = payload.get("save_queue")

        self._check_capture_scope(save_queue)

        updated, snapshots = apply_ajax_save_queue(
            self,
            save_queue,
        )

        updated_uids = [
            api.get_uid(item)
            for item in updated
        ]

        self.contentFilter["UID"] = updated_uids

        folderitems = self.get_folderitems()

        if not isinstance(folderitems, (tuple, list)):
            raise ValueError("Invalid scientific listing response")

        return {
            "count": len(folderitems),
            "uids": updated_uids,
            "folderitems": folderitems,
        }

    def ajax_set_fields(self):
        """Protect the complete native JSON response transaction."""

        import transaction

        from senaite.app.listing.decorators import (
            inject_runtime,
            returns_safe_json,
        )

        self._check_scientific_request()

        checkpoint = transaction.savepoint(
            optimistic=True
        )

        try:

            self.request.response.setHeader(
                "Content-Type",
                "application/json",
            )

            render = returns_safe_json(
                inject_runtime(
                    self._scientific_save_response
                )
            )

            # Serialization must complete before this operation
            # can return successfully to the publisher.
            return render()

        except Exception:

            try:
                checkpoint.rollback()

            except Exception:
                transaction.doom()
                raise

            raise

    def _scientific_preview_response(self):
        """Build a preview using authoritative server-side data."""

        from cgi import escape

        from AccessControl import Unauthorized
        from AccessControl import getSecurityManager
        from bika.lims import api

        from senaite.trimeta.samplefields.security.submit import (
            TrimetaSubmitAdapter,
        )

        from senaite.trimeta.samplefields.security.resolver import (
            protect_read,
        )

        payload = self.get_json()

        if not isinstance(payload, dict):
            raise Unauthorized("Invalid scientific preview payload")

        handler = payload.get("handler")
        data = payload.get("data")

        handlers = {
            "_on_method_change": "Method",
            "_on_unit_change": "Unit",
        }

        if not isinstance(handler, basestring):
            raise Unauthorized("Invalid scientific preview handler")

        if handler not in handlers:
            raise Unauthorized("Scientific preview handler denied")

        if not isinstance(data, dict):
            raise Unauthorized("Invalid scientific preview data")

        field_name = handlers[handler]

        if self.columns.get(field_name, {}).get("on_change") != handler:
            raise Unauthorized("Scientific preview unavailable")

        uid = data.get("uid")
        value = data.get("value")
        submitted_item = data.get("item")

        if not isinstance(uid, basestring) or not api.is_uid(uid):
            raise Unauthorized("Invalid scientific preview UID")

        if not isinstance(value, basestring):
            raise Unauthorized("Invalid scientific preview value")

        if (
            not isinstance(submitted_item, dict)
            or submitted_item.get("uid") != uid
        ):
            raise Unauthorized("Scientific preview row mismatch")

        self._check_capture_scope({
            uid: {field_name: value},
        })

        analysis = api.get_object_by_uid(uid, None)

        if (
            analysis is None
            or api.get_uid(analysis) != uid
            or api.get_portal_type(analysis) != "Analysis"
        ):
            raise Unauthorized("Invalid scientific analysis")

        checker = TrimetaSubmitAdapter(
            self.context,
            self.request,
        )

        sample = checker._check_analysis(analysis)

        checker._check_field(analysis, field_name)

        field = analysis.getField(field_name)

        if not field.checkPermission("set", analysis):
            raise Unauthorized("Scientific preview field denied")

        # Obtain the row from the native server listing.
        # Never return the untrusted client-supplied HTML.
        self.contentFilter["UID"] = [uid]

        def find_rows(items):

            for item in items:

                if not isinstance(item, dict):
                    continue

                if item.get("uid") == uid:
                    yield item

                for key in item.get("transposed_keys", []):

                    child = item.get(key)

                    if isinstance(child, dict):

                        for row in find_rows([child]):
                            yield row

        rows = list(find_rows(self.get_folderitems()))

        if len(rows) != 1:
            raise Unauthorized("Scientific preview row unavailable")

        row = rows[0]

        if field_name not in row.get("allow_edit", []):
            raise Unauthorized("Scientific preview field not editable")

        manager = getSecurityManager()

        if field_name == "Method":

            choices = self.get_methods_vocabulary(analysis)

            allowed = set(
                item.get("ResultValue")
                for item in choices
                if not item.get("disabled")
            )

            if value not in allowed:
                raise Unauthorized("Scientific method not allowed")

            # Preserve the native empty-method preview behavior.
            if not value:
                return {"count": 0, "folderitems": []}

            if not api.is_uid(value):
                raise Unauthorized("Invalid scientific method UID")

            method = api.get_object_by_uid(value, None)

            if (
                method is None
                or api.get_portal_type(method) != "Method"
                or not api.is_active(method)
                or not manager.checkPermission("View", method)
            ):
                raise Unauthorized("Scientific method unavailable")

            protect_read(method)

            instruments = self.get_instruments_vocabulary(
                analysis,
                method=method,
            )

            for option in instruments:

                instrument_uid = option.get("ResultValue")

                if not instrument_uid:
                    continue

                instrument = api.get_object_by_uid(
                    instrument_uid,
                    None,
                )

                if (
                    instrument is None
                    or not manager.checkPermission(
                        "View", instrument
                    )
                ):
                    raise Unauthorized("Scientific instrument unavailable")

                protect_read(instrument)

            choices = dict(row.get("choices", {}))
            choices["Instrument"] = instruments

            result = {
                "uid": uid,
                "choices": choices,
            }

        else:

            choices = self.get_unit_vocabulary(analysis)

            allowed = set(
                item.get("ResultValue")
                for item in choices
                if not item.get("disabled")
            )

            if value not in allowed:
                raise Unauthorized("Scientific unit not allowed")

            safe_unit = escape(
                api.safe_unicode(value),
                quote=True,
            )

            after = dict(row.get("after", {}))

            after["Result"] = self.render_unit(safe_unit)

            if (
                row.get("Uncertainty")
                or "Uncertainty" in row.get("allow_edit", [])
            ):
                after["Uncertainty"] = self.render_unit(safe_unit)

            result = {
                "uid": uid,
                "after": after,
            }

        return {
            "count": 1,
            "folderitems": [result],
        }

    def ajax_on_change(self):
        """Execute an authorized, non-persistent scientific preview."""

        import transaction

        from senaite.app.listing.decorators import (
            inject_runtime,
            returns_safe_json,
        )

        self._check_scientific_request()

        checkpoint = transaction.savepoint(
            optimistic=True
        )

        try:

            self.request.response.setHeader(
                "Content-Type",
                "application/json",
            )

            render = returns_safe_json(
                inject_runtime(
                    self._scientific_preview_response
                )
            )

            return render()

        finally:

            # A preview must never retain persistent mutations.
            try:
                checkpoint.rollback()

            except Exception:
                transaction.doom()
                raise

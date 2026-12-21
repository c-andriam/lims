# -*- coding: utf-8 -*-
"""Internal access to the Impress preview and its AJAX controller."""
import re

from AccessControl import Unauthorized, getSecurityManager
from bika.lims import api
from bika.lims.interfaces import IAnalysisRequestsFolder
from senaite.core.permissions import ManageAnalysisRequests
from senaite.impress.ajax import AjaxPublishView
from senaite.impress.publishview import PublishView


def require_internal_preview(context):
    manager = getSecurityManager()
    user = manager.getUser()
    if (not user.getId() or api.get_current_client() is not None
            or set(user.getRolesInContext(context)).intersection(
                ("Anonymous", "Client", "ClientGuest"))
            or not manager.checkPermission(ManageAnalysisRequests, context)):
        raise Unauthorized("Internal laboratory permission required")


def reissue_preview_url(context, request):
    """Open a single published sample in its own Impress storage context."""
    if (request.get("REQUEST_METHOD") != "GET"
            or not IAnalysisRequestsFolder.providedBy(context)):
        return None
    uid = request.form.get("items")
    if isinstance(uid, (tuple, list)) and len(uid) == 1:
        uid = uid[0]
    if not isinstance(uid, (str, type(u""))):
        return None
    if not re.match(r"^[a-fA-F0-9]{32}\Z", uid):
        return None
    sample = api.get_object_by_uid(uid, None)
    if (sample is None or api.get_portal_type(sample) != "AnalysisRequest"
            or api.get_uid(sample) != uid):
        return None
    if not getSecurityManager().checkPermission("View", sample):
        raise Unauthorized("Sample access required")
    if api.get_workflow_status_of(sample) != "published":
        return None
    require_internal_preview(sample)
    return sample.absolute_url() + "/publish?items=" + uid


class InternalPreview(PublishView):
    def __call__(self):
        require_internal_preview(self.context)
        target = reissue_preview_url(self.context, self.request)
        if target:
            return self.request.response.redirect(target, status=302)
        return super(InternalPreview, self).__call__()


class InternalAjaxPreview(AjaxPublishView):
    def __call__(self):
        require_internal_preview(self.context)
        return super(InternalAjaxPreview, self).__call__()

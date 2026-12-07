# -*- coding: utf-8 -*-
"""Internal access to the Impress preview and its AJAX controller."""
from AccessControl import Unauthorized, getSecurityManager
from bika.lims import api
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


class InternalPreview(PublishView):
    def __call__(self):
        require_internal_preview(self.context)
        return super(InternalPreview, self).__call__()


class InternalAjaxPreview(AjaxPublishView):
    def __call__(self):
        require_internal_preview(self.context)
        return super(InternalAjaxPreview, self).__call__()

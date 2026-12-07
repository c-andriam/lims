# -*- coding: utf-8 -*-

import transaction

from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite

from senaite.app.listing import ListingView
from senaite.core.browser.viewlets.listings import (
    ListingTableActionsViewlet,
)
from senaite.trimeta.samplefields.dashboard.view import (
    DashboardView,
)

app = makerequest(app)
site = app["senaite"]

user = app.acl_users.getUserById("admin")
assert user is not None

newSecurityManager(None, user.__of__(app.acl_users))
setSite(site)

original = ListingView.context_actions

try:
    ListingView.context_actions = {
        "Add": {"url": "client-add"}
    }

    dashboard = DashboardView(site, app.REQUEST)

    assert dashboard.context_actions == {}
    print("[PASS] Dashboard context actions empty")

    viewlet = ListingTableActionsViewlet(
        site, app.REQUEST, dashboard, None
    )

    assert list(viewlet.get_context_actions()) == []
    print("[PASS] Dashboard action buttons absent")

    assert "Add" in ListingView.context_actions
    print("[PASS] Shared listing actions preserved")

    print("DASHBOARD HOTFIX : OK")

finally:
    ListingView.context_actions = original
    transaction.abort()
    setSite(None)
    app.REQUEST.close()

# -*- coding: utf-8 -*-
"""Read effective permissions from a trusted Zope security manager."""

import logging

from ZODB.POSException import ConflictError

from senaite.trimeta.samplefields.security.policy import (
    REQUIRED_CAPABILITIES,
    valid_identity,
)
from senaite.trimeta.samplefields.security.permissions import (
    PERMISSIONS_BY_CAPABILITY,
)

logger = logging.getLogger("senaite.trimeta.samplefields.security")

EXCLUDED_ROLES = frozenset((
    "Anonymous",
    "Client",
    "ClientGuest",
    "Manager",
    "Site Administrator",
))

NATIVE_PERMISSIONS = {
    ("technical_verify", "verify"): (
        "senaite.core: Transition: Verify",
    ),
    ("technical_verify", "multi_verify"): (
        "senaite.core: Transition: Verify",
    ),
    ("technical_verify", "retest"): (
        "senaite.core: Transition: Verify",
        "senaite.core: Transition: Retest",
    ),
    ("final_approve", None): (),
    ("publish", "prepublish"): (
        "senaite.core: Transition: Publish Results",
    ),
    ("publish", "publish"): (
        "senaite.core: Transition: Publish Results",
    ),
    ("publish", "republish"): (
        "senaite.core: Transition: Publish Results",
    ),
}


def denied_facts():
    return {
        "actor_id": None,
        "authenticated": False,
        "capabilities": (),
        "native_allowed": False,
    }


def read_native_facts(manager, context, action, transition_id):
    """Read identity and permissions without trusting request parameters."""

    facts = denied_facts()

    try:
        permissions = NATIVE_PERMISSIONS.get(
            (action, transition_id)
        )

        if permissions is None:
            return facts

        user = manager.getUser()
        actor_id = user.getId()

        if not valid_identity(actor_id):
            return facts

        roles = frozenset(
            user.getRolesInContext(context)
        )

        if "Authenticated" not in roles:
            return facts

        if roles.intersection(EXCLUDED_ROLES):
            return facts

        facts["actor_id"] = actor_id
        facts["authenticated"] = True

        capability = REQUIRED_CAPABILITIES[action]
        permission = PERMISSIONS_BY_CAPABILITY[capability]

        if manager.checkPermission(permission, context):
            facts["capabilities"] = (capability,)

        required = (
            "View",
            "senaite.core: View Results",
        ) + permissions

        facts["native_allowed"] = all(
            bool(manager.checkPermission(name, context))
            for name in required
        )

        return facts

    except ConflictError:
        raise

    except Exception:
        logger.exception("Unable to resolve native security facts")
        return denied_facts()

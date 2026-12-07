# -*- coding: utf-8 -*-
"""Object-level access checks for scientific operations."""

import logging

from ZODB.POSException import ConflictError

from senaite.trimeta.samplefields.security.native import (
    EXCLUDED_ROLES,
)
from senaite.trimeta.samplefields.security.policy import (
    valid_identity,
)

logger = logging.getLogger("senaite.trimeta.samplefields.security")

REQUIRED_PERMISSIONS = (
    "View",
    "senaite.core: View Results",
)


def check_object_scope(manager, objects):
    """Check access to every object resolved by trusted server code."""

    if not isinstance(objects, (list, tuple)):
        return False

    if not objects:
        return False

    try:
        user = manager.getUser()

        if not valid_identity(user.getId()):
            return False

        for obj in objects:
            if obj is None:
                return False

            roles = frozenset(user.getRolesInContext(obj))

            if "Authenticated" not in roles:
                return False

            if roles.intersection(EXCLUDED_ROLES):
                return False

            for permission in REQUIRED_PERMISSIONS:
                if not manager.checkPermission(permission, obj):
                    return False

        return True

    except ConflictError:
        raise

    except Exception:
        logger.exception("Unable to verify object access scope")
        return False

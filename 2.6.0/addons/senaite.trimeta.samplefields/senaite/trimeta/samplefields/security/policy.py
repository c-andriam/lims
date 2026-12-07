# -*- coding: utf-8 -*-
"""Pure authorization policy for sensitive scientific operations."""

try:
    STRING_TYPES = (basestring,)
except NameError:
    STRING_TYPES = (str,)

REQUIRED_CAPABILITIES = {
    "technical_verify": "verify_technical",
    "final_approve": "approve_final",
    "publish": "publish_coa",
}


def valid_identity(value):
    return (
        isinstance(value, STRING_TYPES)
        and bool(value.strip())
        and value == value.strip()
    )


def valid_identities(values):
    return (
        isinstance(values, (list, tuple, set, frozenset))
        and bool(values)
        and all(valid_identity(value) for value in values)
    )


def authorize(
        action,
        actor_id=None,
        capabilities=(),
        authenticated=False,
        native_allowed=False,
        scope_allowed=False,
        state_allowed=False,
        contributors=(),
        technical_verifiers=(),
        approval_valid=False):
    """Return an explicit boolean. Deny incomplete authorization context."""

    if not isinstance(action, STRING_TYPES):
        return False

    required = REQUIRED_CAPABILITIES.get(action)

    if required is None:
        return False

    if authenticated is not True:
        return False

    if not valid_identity(actor_id):
        return False

    if not valid_identities(capabilities):
        return False

    if required not in capabilities:
        return False

    if native_allowed is not True:
        return False

    if scope_allowed is not True:
        return False

    if state_allowed is not True:
        return False

    if action in ("technical_verify", "final_approve"):
        if not valid_identities(contributors):
            return False

        if actor_id in contributors:
            return False

    if action == "final_approve":
        if not valid_identities(technical_verifiers):
            return False

        if actor_id in technical_verifiers:
            return False

        if set(contributors).intersection(technical_verifiers):
            return False

    if action == "publish":
        return approval_valid is True

    return True

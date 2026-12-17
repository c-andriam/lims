# -*- coding: utf-8 -*-
"""Administration de la politique de simulation; aucun effet externe."""
from senaite.trimeta.samplefields import notification_policy as policy
from senaite.trimeta.samplefields.inventory import require
from senaite.trimeta.samplefields.audit import text_field


def fresh():
    return dict(revision=0, config=policy.defaults(), journal={})


def update(store, expected, config, actor, now, reason):
    require(type(expected) is int and expected == store["revision"]
            and expected < 99999999, "Revision perimee.")
    require(bool(actor), "Auteur requis.")
    reason = text_field(reason, 512, True)
    new = policy.validate(config)
    old = policy.validate(store["config"])
    require(new != old, "Aucune modification.")
    number = expected+1
    require(number not in store["journal"], "Conflit journal.")
    store["journal"][number] = dict(number=number, actor=actor, date=now,
                                    reason=reason, before=dict(old), after=dict(new))
    store["config"] = new
    store["revision"] = number
    return dict(new)

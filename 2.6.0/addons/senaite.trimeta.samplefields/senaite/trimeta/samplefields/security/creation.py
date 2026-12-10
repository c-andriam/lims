# -*- coding: utf-8 -*-
"""Scientific initialization for native sample creation."""

import transaction

from Acquisition import aq_base
from AccessControl import getSecurityManager
from ZODB.utils import z64
from bika.lims import api
from bika.lims.interfaces import IAnalysisRequestRetest
from plone.browserlayer.interfaces import ILocalBrowserLayerType
from zope.component import getSiteManager

from senaite.trimeta.samplefields.security.ledger import read_ledger
from senaite.trimeta.samplefields.security.lifecycle import (
    UnsupportedScientificScope,
    initialize_created_sample,
    verify_created_sample,
)
from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
)


def on_sample_initialized(sample, event):
    """Initialize only new samples on a Trimeta-enabled site."""

    if getattr(sample, "portal_type", None) != "AnalysisRequest":
        return

    manager = getSiteManager(sample)

    if manager.queryUtility(
        ILocalBrowserLayerType,
        name="senaite.trimeta.samplefields",
    ) is None:
        return

    obj = aq_base(sample)

    if obj._p_jar is None or obj._p_serial != z64:
        return

    if api.is_temporary(sample):
        return

    if IAnalysisRequestRetest.providedBy(sample):
        return

    if api.get_workflow_status_of(sample) not in (
        "sample_due",
        "sample_received",
        "to_be_sampled",
    ):
        return

    try:
        if sample.getParentAnalysisRequest():
            return

        if sample.getPrimaryAnalysisRequest():
            return

        analyses = resolve_sample_analyses(sample)

        for analysis in analyses:
            if aq_base(analysis)._p_serial != z64:
                raise ValueError(
                    "Scientific analysis is not newly created"
                )

        security = getSecurityManager()

        if read_ledger(sample) is None:
            initialize_created_sample(sample, security)
        else:
            verify_created_sample(sample, security)

    except UnsupportedScientificScope:
        return

    except Exception:
        # A caller must not commit a failed native initialization.
        transaction.doom()
        raise

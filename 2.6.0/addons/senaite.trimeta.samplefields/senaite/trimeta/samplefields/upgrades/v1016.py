# -*- coding: utf-8 -*-
"""Install Trimeta scientific permissions."""

PROFILE = "profile-senaite.trimeta.samplefields:default"


def upgrade(tool):
    tool.runImportStepFromProfile(
        PROFILE,
        "rolemap",
        run_dependencies=False,
    )
    return True

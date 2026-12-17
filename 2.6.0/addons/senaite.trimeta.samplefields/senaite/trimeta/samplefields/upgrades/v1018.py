# -*- coding: utf-8 -*-
from bika.lims import api
from senaite.trimeta.samplefields.equipment_history import setup_history_actions


def upgrade(tool):
    setup_history_actions(api.get_portal())
    return True

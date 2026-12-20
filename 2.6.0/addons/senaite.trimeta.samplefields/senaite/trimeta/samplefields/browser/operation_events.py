# -*- coding: utf-8 -*-
"""Record web content events in the same ZODB transaction as the change."""
from Acquisition import aq_base
from AccessControl import Unauthorized
import transaction
from BTrees.OOBTree import OOBTree
from bika.lims import api
from zope.annotation.interfaces import IAnnotations
from zope.globalrequest import getRequest
from zope.component.hooks import getSite

from ..compat import to_text, string_types
from .excel_log import record, admin

SNAPSHOTS = 'trimeta.operations.latest.v1'
# Never serialize arbitrary form values, authentication data, blobs or the request.
SAFE_FIELDS = {
    'Client': ('Name', 'ClientID', 'Phone', 'Fax', 'EmailAddress', 'TaxNumber'),
    'Contact': ('Firstname', 'Surname', 'EmailAddress', 'BusinessPhone', 'BusinessFax',
                'MobilePhone', 'JobTitle'),
    'Batch': ('title', 'ClientBatchID', 'description'),
    'AnalysisRequest': ('SampleCode', 'ClientSampleID', 'ClientAssignedSampleCode',
                        'CodeArticle', 'Designation', 'Origin', 'SampleCondition',
                        'PackagingCondition', 'AnalysisSheetNumber', 'Aroma', 'Color', 'Texture'),
    'Analysis': ('Result', 'Unit'),
}


def scope(obj):
    req = getRequest()
    site = getSite()
    if site is None or req is None or req.get('REQUEST_METHOD') not in ('POST', 'PUT', 'DELETE', 'PATCH'):
        return None
    if not hasattr(aq_base(obj), 'portal_type'):
        return None
    path = obj.getPhysicalPath()
    root = site.getPhysicalPath()
    if path[:len(root)] != root or path == root or 'portal_factory' in path or 'portal_setup' in path:
        return None
    return site


def facts(obj):
    data = {'path': u'/'.join(map(to_text, obj.getPhysicalPath()))}
    for name in SAFE_FIELDS.get(obj.portal_type, ()):
        field = obj.getField(name)
        if field is not None:
            value = field.get(obj)
            if isinstance(value, string_types):
                data[name] = to_text(value)
    return data


def capture(obj, action, deleted=False, reason=u''):
    site = scope(obj)
    if site is None:
        return
    uid = api.get_uid(obj) or obj.getId()
    annotations = IAnnotations(site)
    if SNAPSHOTS not in annotations:
        annotations[SNAPSHOTS] = OOBTree()
    cache = annotations[SNAPSHOTS]
    data = facts(obj)
    old = cache.get(uid, {})
    if deleted:
        cache.pop(uid, None)
    else:
        cache[uid] = data
    record(obj.portal_type, uid, action, data if deleted else old,
           {} if deleted else data, reason, source=u'SENAITE')


def added(obj, event):
    if event.object is obj:
        capture(obj, u'Création')


def modified(obj, event):
    if event.object is obj:
        capture(obj, u'Modification')


def removed(obj, event):
    if event.object is not obj or scope(obj) is None:
        return
    # Operate on the original removal only, not recursive child events.
    req = getRequest()
    reason = to_text(req.form.get('archive_reason') or req.form.get('reason')).strip()
    if obj.portal_type in protected_types():
        # These records must be preserved through the archive operation.
        transaction.doom()
        raise Unauthorized(u'Utiliser l’archivage avec motif.')
    if not admin() or not 1 <= len(reason) <= 512:
        transaction.doom()
        raise Unauthorized('Administrator and removal reason required')
    capture(obj, u'Suppression', True, reason)


def protected_types():
    from .bulk_create import REFERENCES
    return set(REFERENCES.values()) | set(SAFE_FIELDS) | {'Worksheet', 'Instrument'}


def before_transition(obj, event):
    if not event.transition or event.transition.id != 'deactivate' or scope(obj) is None:
        return
    if obj.portal_type in protected_types():
        reason = to_text((getattr(event, 'kwargs', None) or {}).get('comment', '')).strip()
        if not admin() or not 1 <= len(reason) <= 512:
            raise Unauthorized('Administrator and archive reason required')


def moved(obj, event):
    if event.object is obj and event.oldParent is not None and event.newParent is not None:
        capture(obj, u'Déplacement')


def transitioned(obj, event):
    if event.transition is None or scope(obj) is None:
        return
    record(obj.portal_type, api.get_uid(obj) or obj.getId(),
           u'Changement d’état · ' + to_text(event.transition.id),
           {'state': getattr(event.old_state, 'id', '')},
           {'state': getattr(event.new_state, 'id', '')},
           to_text((getattr(event, 'kwargs', None) or {}).get('comment', ''))[:512], source=u'SENAITE')

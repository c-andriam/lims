from Testing.makerequest import makerequest
from zope.component.hooks import setSite
from zope.annotation.interfaces import IAnnotations
from AccessControl.SecurityManagement import newSecurityManager
from senaite.trimeta.samplefields.browser.inventory import STORE
from senaite.trimeta.samplefields.security.ledger import read_ledger
from senaite.trimeta.samplefields.security.revision import protected_scientific_snapshot
from senaite.trimeta.samplefields.security.scientific_scope import resolve_sample_analyses
from decimal import Decimal
import os, transaction

if not os.path.exists('/data/.seeded') or os.environ.get('QA_RESTORE') != 'recette':
    raise RuntimeError("Dedicated restore fixture required")
app = makerequest(app)
site = app['senaite']
setSite(site)
newSecurityManager(None, app.acl_users.getUserById('admin').__of__(app.acl_users))
try:
    if not getattr(site, '_trimeta_qa_seed', False):
        raise RuntimeError("Synthetic fixture required")
    stock = IAnnotations(site)[STORE]
    if (stock['items']['QA-ETH-001']['balance'] != Decimal('8.5')
            or stock['journal'][2]['raw'] != '1,8'
            or stock['journal'][3]['after']['balance'] != Decimal('8.5')):
        raise RuntimeError("Inventory mismatch")
    cl = site.clients['client-1']
    origins, results = [], []
    for key in ('QAT-0001', 'QAT-0002'):
        sample = cl[key]
        origins.append(sample.getField('Origin').get(sample))
        analysis = resolve_sample_analyses(sample)[0]
        results.append(Decimal(analysis.getResult()))
        if analysis.getWorksheet().getId() != 'WS-001':
            raise RuntimeError("Assignment mismatch")
        if read_ledger(sample)['snapshot'][2] != protected_scientific_snapshot(sample)[2]:
            raise RuntimeError("Scientific evidence mismatch")
    if sorted(origins) != ['Recette A', 'Recette B'] or sorted(results) != [Decimal('1.25'), Decimal('2.5')]:
        raise RuntimeError("Excel data mismatch")
    print('QA_RECOVERY_OK inventory journal origins worksheet results scientific_fingerprints')
    if os.environ.get("QA_PREVIEW") == "recette":
        sample = cl["QAT-0002"]
        from zope.globalrequest import setRequest
        from zope.interface import alsoProvides
        from senaite.trimeta.samplefields.interfaces import ISenaiteTrimetaLayer
        from senaite.trimeta.samplefields.coa.preview import InternalPreview, require_internal_preview
        from AccessControl import Unauthorized
        from bika.lims import api
        req = site.REQUEST
        setRequest(req)
        alsoProvides(req, ISenaiteTrimetaLayer)
        site.setupCurrentSkin(req)
        user = site.acl_users.getUserById('qa_client')
        newSecurityManager(None, user.__of__(site.acl_users))
        try:
            require_internal_preview(sample)
        except Unauthorized:
            print("QA_EXTERNAL_PREVIEW_DENIED")
        else:
            raise AssertionError("Client preview")
        user = site.acl_users.getUserById('qa_labmanager')
        newSecurityManager(None, user.__of__(site.acl_users))
        require_internal_preview(sample)
        for lang, template in [('fr', 'COA-Trimeta.pt'), ('en', 'COA-Trimeta-EN.pt')]:
            view = InternalPreview(sample, req)
            reports = view.generate_reports_for(
                [api.get_uid(sample)], template='senaite.trimeta.samplefields:' + template,
                report_options={'provisional': True})
            if len(reports) != 1 or not reports[0].pdf.startswith('%PDF'):
                raise AssertionError('Invalid PDF')
            with open('/evidence/' + lang + '.pdf', 'wb') as out:
                out.write(reports[0].pdf)
            print("QA_PDF " + lang + " " + str(len(reports[0].pdf)))
finally:
    transaction.abort()
    setSite(None)

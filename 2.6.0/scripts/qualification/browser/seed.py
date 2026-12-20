# -*- coding: utf-8 -*-
"""Provision the empty isolated browser fixture once. Never run on an existing LIMS."""
import os
import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
from zope.globalrequest import setRequest
from zope.interface import alsoProvides
from DateTime import DateTime
from bika.lims import api
from bika.lims.interfaces import IWorksheetFolder
from bika.lims.utils.analysisrequest import create_analysisrequest, receive_sample
from senaite.trimeta.samplefields.interfaces import ISenaiteTrimetaLayer
from senaite.trimeta.samplefields.tests import utils
from senaite.trimeta.samplefields.security.ledger import read_ledger
from senaite.trimeta.samplefields.security.scientific_scope import resolve_sample_analyses

if not (os.path.isfile('/data/.recette') and os.path.isfile('/run/qualification/seed-access')
        and os.environ.get('QA_ONLY') == 'lims-phase2-recette'):
    raise RuntimeError('Dedicated QA instance required')
app = makerequest(app)
site = app['senaite']
setSite(site)
request = app.REQUEST
setRequest(request)
alsoProvides(request, ISenaiteTrimetaLayer)
user = app.acl_users.getUserById('admin')
newSecurityManager(None, user.__of__(app.acl_users))
site.setupCurrentSkin(request)
try:
    if getattr(site, '_trimeta_qa_seed', None):
        raise RuntimeError('Fixture already provisioned')
    if site.clients.objectIds('Client'):
        raise RuntimeError('Empty synthetic client folder required')
    roles = ('Analyst', 'Verifier', 'LabManager', 'Publisher', 'Client')
    with open('/run/qualification/seed-access') as inp:
        for role in roles:
            uid = 'qa_' + role.lower()
            site.portal_membership.addMember(uid, inp.readline().strip(), [role], [])
            if site.acl_users.getUserById(uid) is None:
                raise RuntimeError('Missing QA actor')
    typ = utils.create_sampletype(site, 'Vanille fictive', 'QAT')
    svc = utils.create_analysisservice(site, 'Mesure de recette', 'QAMES')
    cl = utils.create_client(site, 'RECETTE - Client fictif', 'QADEMO')
    # Explicit native values for the visual QA specimen, not production data.
    cl.getField("Name").set(cl, "RECETTE - Client fictif")
    cl.reindexObject()
    person = utils.create_contact(cl, 'Contact', 'Fictif')
    if not person.setUser('qa_client'):
        raise RuntimeError('Native client contact linkage failed')
    person.reindexObject()
    cl.reindexObjectSecurity()
    from AccessControl import getSecurityManager
    checks = (
        (site.databoxes, "senaite.databox: Add DataBox"),
        (site.databoxes, "senaite.databox: Manage DataBox"),
        (site.databoxes, "senaite.databox: Export DataBox"),
        (site.senaite_storage, "senaite.storage: Add Storage Facility"),
        (site.senaite_storage, "senaite.storage: Transition: Add Samples"),
        (site.senaite_storage, "senaite.storage: Transition: Recover Samples"),
    )
    try:
        for actor_id, allowed in (("qa_client", False), ("qa_labmanager", True)):
            actor = site.acl_users.getUserById(actor_id)
            newSecurityManager(request, actor.__of__(site.acl_users))
            for context, permission in checks:
                if bool(getSecurityManager().checkPermission(permission, context)) != allowed:
                    raise RuntimeError("Unexpected permission: %s %s" % (actor_id, permission))
    finally:
        newSecurityManager(None, user.__of__(app.acl_users))
    contact = utils.create_labcontact(site, 'Analyste', 'Recette')
    contact.setUsername('qa_analyst')
    contact.reindexObject()
    # Synthetic graphic only: no real person's signature.
    import base64
    signatory = utils.create_labcontact(site, "QA", "Signataire fictif")
    signature = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")
    signatory.getField("Signature").set(signatory, signature)
    signatory.getField("JobTitle").set(signatory, "QA SIGNATAIRE")
    signatory.reindexObject()
    department_manager = utils.create_labcontact(site, "QA", "Responsable fictif")
    from PIL import Image, ImageDraw
    from io import BytesIO
    # Unique size for the embedded PDF raster check. No personal signature.
    marker = Image.new("RGB", (137, 37), "white")
    ImageDraw.Draw(marker).text((8, 11), "TEST QA", fill="black")
    marker_file = BytesIO()
    marker.save(marker_file, format="PNG")
    department_manager.getField("Signature").set(department_manager, marker_file.getvalue())
    department_manager.reindexObject()
    from senaite.trimeta.samplefields.coa.metadata import signature_uri
    assert signature_uri(department_manager).startswith("data:image/png;base64,")
    department = api.create(site.setup.departments, "Department",
                            title="QA Department", department_id="QADEP",
                            manager=api.get_uid(department_manager))
    svc.getCategory().setDepartment(api.get_uid(department))
    svc.getCategory().reindexObject()
    svc.getField("Department").set(svc, api.get_uid(department))
    svc.reindexObject()
    samples, analyses = [], []
    for n in (1, 2):
        sample = create_analysisrequest(cl, request, {
            'Client': cl, 'Contact': person, 'SampleType': typ,
            'DateSampled': DateTime("2026/12/14 09:00:00"), 'SampleCode': 'RECETTE-00%d' % n,
            'ClientSampleID': 'LOT-FICTIF-%d' % n}, [api.get_uid(svc)])
        # Populate the real mandatory Trimeta fields in this synthetic fixture.
        # Native header save validates every submitted field, not just dates.
        reception = {
            "CodeArticle": "V-GNN",
            "Designation": "Vanille fictive QA %d" % n,
            "ReceptionWeight": "500.00",
            "QuantityReceived": "500.00",
            "QuantityUnderAnalysis": "100.00",
            "TechSampleWeight": "50.00",
            "ReceptionTemperature": "20",
            "SampleCondition": "Conforme",
            "PackagingCondition": "Sachet zip",
            "Origin": "Origine fictive %d" % n,
            "SupplierCustomerDetail": "Fournisseur fictif QA",
            "Receptionist": api.get_uid(contact),
            "Contract": "QA-CONTRAT-%d" % n,
            "EntryVoucher": "QA-ENTREE-%d" % n,
            "AnalysisSheetNumber": "QA-FICHE-%d" % n,
        }
        if n == 1:
            reception["ClientOrderNumber"] = "QA-PO-001"
            reception["ClientAssignedSampleCode"] = "CLI-0007"
        for name, value in reception.items():
            field = sample.getField(name)
            if field is None:
                raise RuntimeError("Missing required fixture field: " + name)
            field.set(sample, value)
            if not field.get(sample):
                raise RuntimeError("Empty required fixture field: " + name)
        sample.getField("FinalValidator").set(sample, api.get_uid(signatory))
        for name, value in (("Texture", u"Souple"), ("Color", u"Noir"),
                            ("Aroma", u"Vanillé")):
            field = sample.getField(name)
            field.set(sample, value)
            if not field.get(sample):
                raise RuntimeError("Missing synthetic organoleptic value: " + name)
        # Distinct minute-aligned civil times survive native widget serialization
        # and obey the native DateReceived >= DateSampled constraint.
        receive_sample(sample, date_received=DateTime("2026/12/14 10:00:00"))
        sample.reindexObject()
        if not read_ledger(sample):
            raise RuntimeError('Scientific ledger missing')
        samples.append(sample)
        current_analyses = resolve_sample_analyses(sample)
        if len(current_analyses) != 1 or api.get_uid(current_analyses[0].getDepartment()) != api.get_uid(department):
            raise RuntimeError("Native service department not copied to analysis")
        if tuple(api.get_uid(item) for item in sample.getDepartments()) != (api.get_uid(department),):
            raise RuntimeError("Native sample department missing")
        analyses.extend(current_analyses)
    folders = [o for o in site.objectValues() if IWorksheetFolder.providedBy(o)]
    if len(folders) != 1 or len(analyses) != 2:
        raise RuntimeError('Invalid synthetic scope')
    ws = api.create(folders[0], 'Worksheet')
    request['ws_uid'] = api.get_uid(ws)
    ws.addAnalyses(analyses)
    for item in analyses:
        item.setAnalyst('qa_analyst')
        item.reindexObject()
    if api.get_workflow_status_of(ws) != 'open' or any(
            api.get_workflow_status_of(a) != 'assigned' for a in analyses):
        raise RuntimeError('Unexpected worksheet or analysis state')
    # Native instrument and calibration, with fictitious limits only.
    instrument = api.create(site.bika_setup.bika_instruments, "Instrument",
                            title="QA Balance fictive")
    from senaite.trimeta.samplefields.metrology_fields import calibration_assessment
    fixture = []
    for label, measured, expected in (("QA conforme", "100,02", "ok"),
                                     ("QA hors limites", "100,06", "nok"),
                                     ("QA incomplet", "", "pending")):
        calibration = api.create(instrument, "InstrumentCalibration",
                                 title=label, Instrument=instrument)
        calibration.setDownFrom(DateTime() - 3)
        calibration.setDownTo(DateTime() - 2)
        values = {"TrimetaTarget": "100", "TrimetaMeasured": measured,
                  "TrimetaMeasureUnit": "g", "TrimetaLowerLimit": "99,95",
                  "TrimetaUpperLimit": "100,05"}
        for key, value in values.items():
            field = calibration.getField(key)
            if field is None:
                raise RuntimeError("Missing metrology field: " + key)
            field.set(calibration, value)
        calibration.reindexObject()
        if calibration_assessment(calibration) != expected:
            raise RuntimeError("Incorrect native metrology assessment")
        fixture.append((api.get_uid(calibration), expected, measured))
    site._trimeta_qa_metrology = (api.get_uid(instrument), tuple(fixture))
    print("PASS native calibration schema and three synthetic measurements")
    from senaite.trimeta.samplefields.browser.audit import STORE as AUDIT_STORE, fresh as audit_fresh, persist as audit_persist
    from zope.annotation.interfaces import IAnnotations
    audit_store = audit_fresh()
    payload = dict(date="2026-12-17", auditor="QA auditor", audited="QA unit",
                   observation="Synthetic observation", finding="QA gap",
                   recommendation="QA recommendation", next_date="2027-01-17")
    first = audit_persist(audit_store, "create", "", 0, payload,
                          "qa_labmanager", "2026-12-17 10:00:00")
    audit_persist(audit_store, "update", first["id"], 1,
                  dict(payload, finding="QA gap revised"), "qa_labmanager", "2026-12-17 11:00:00")
    IAnnotations(site)[AUDIT_STORE] = audit_store
    from senaite.trimeta.samplefields.browser.corrective import STORE as ACTION_STORE, persist as action_persist
    actions = audit_fresh()
    action = dict(title="QA action", responsible="QA responsible", start="2026-12-17",
                  due="2027-01-17", progress="0", evidence="")
    first_action = action_persist(actions, audit_store, "create", first["id"], "", 0,
                                  action, "qa_labmanager", "2026-12-17 10:00:00")
    action_persist(actions, audit_store, "update", first["id"], first_action["id"], 1,
                   dict(action, progress="25"), "qa_labmanager", "2026-12-17 11:00:00")
    IAnnotations(site)[ACTION_STORE] = actions
    # Independent synthetic manager and second, closed audit for recovery.
    site.portal_membership.addMember("qa_labmanager2", os.urandom(24).encode("hex"),
                                     ["LabManager"], [])
    from senaite.trimeta.samplefields.browser.audit import close_audit
    closed_parent = audit_persist(audit_store, "create", "", 2,
                                  dict(payload, audited="QA closed unit"),
                                  "qa_labmanager", "2026-12-17 12:00:00")
    completed = action_persist(actions, audit_store, "create", closed_parent["id"], "", 2,
                               dict(action, progress="100", evidence="QA completion"),
                               "qa_labmanager", "2026-12-17 12:05:00")
    verified = action_persist(actions, audit_store, "verify", closed_parent["id"], completed["id"], 3,
                              dict(outcome="effective", reason="QA independent evidence"),
                              "qa_labmanager2", "2026-12-17 12:10:00")
    close_audit(audit_store, actions, closed_parent["id"], 3, 4,
                "QA closure evidence", "qa_labmanager2", "2026-12-17 12:15:00")

    from senaite.trimeta.samplefields import notification_queue as nq
    from senaite.trimeta.samplefields.notification_storage import STORE as QUEUE_STORE, fresh as queue_fresh
    queue = queue_fresh()
    alert = dict(category="stock", reference="QA-QUEUE", state_code="low", date="")
    row = nq.enqueue(queue, alert, "2026-12-17", "qa_sink", 0, "qa_labmanager", "2026-12-17 12:00:00")
    key = row["id"]
    nq.claim(queue, key, 1, "a"*32, 3, "qa_labmanager", "2026-12-17 12:01:00")
    nq.finish(queue, key, 2, "a"*32, "failed_before_send", "QA transport not reached",
              "qa_labmanager", "2026-12-17 12:02:00")
    nq.claim(queue, key, 3, "b"*32, 3, "qa_labmanager", "2026-12-17 12:03:00")
    nq.finish(queue, key, 4, "b"*32, "simulated_success", "",
              "qa_labmanager", "2026-12-17 12:04:00")
    IAnnotations(site)[QUEUE_STORE] = queue
    from senaite.trimeta.samplefields.browser.notification_config import STORE as CONFIG_STORE, fresh as config_fresh
    from senaite.trimeta.samplefields import notification_config as nc
    config = config_fresh()
    nc.update(config, 0, dict(config["config"], hour=9, categories=("stock",)),
              "qa_labmanager", "2026-12-17 12:05:00", "QA configuration")
    IAnnotations(site)[CONFIG_STORE] = config
    # Synthetic binary payload used only by the isolated recovery test.
    from ZODB.blob import Blob
    site._trimeta_qa_recovery_blob = Blob(b"Trimeta synthetic recovery fixture v1\n")
    # Check new workbook paths with real schemas, then roll all test rows back.
    from senaite.trimeta.samplefields.browser import bulk_create as bulk
    from openpyxl import load_workbook
    from io import BytesIO
    import traceback
    actor = site.acl_users.getUserById('qa_client')
    newSecurityManager(request, actor.__of__(site.acl_users))
    if any(bulk.available(o) for o in (site, site.clients, site.batches, cl)):
        raise RuntimeError('Client can access bulk creation')
    actor = site.acl_users.getUserById('qa_labmanager')
    newSecurityManager(request, actor.__of__(site.acl_users))
    failures = []
    article = dict(code='QA-NEW', name='QA test', category='Liquide', condition='Bon',
                   place='Placard 1', unit='L', amount='12', level=bulk.inv.LEVELS['required'])
    sample_input = dict(reception, Client=api.get_uid(cl), Contact=api.get_uid(person),
                        SampleType=api.get_uid(typ), Analyses=api.get_uid(svc),
                        DateSampled='2026-12-14 09:00', DateReceived='2026-12-14 10:00',
                        SampleCode='QA-NEW-RECEPTION', ClientAssignedSampleCode='CLI-TEST',
                        Aroma=u'Vanillé', AnalysisPreparer=api.get_uid(contact))
    tests = [(site.batches, 'batches', dict(title='QA serie', BatchDate='2026-12-14')),
             (site.clients, 'list_clientsfolder', dict(Name=u'QA Café', ClientID='QABULK')),
             (cl, 'contacts', dict(Firstname='QA', Surname='Recette')),
             (site, 'supply', article), (site, 'equipment', dict(article, code='EQ-NEW', unit='g')),
             (site, 'places', dict(place='QA tiroir', occupancy='Vide')),
             (site, 'audit', dict(date='2026-12-14', auditor='QA', audited='QA labo')),
             (site, 'corrective', dict(title='QA test', responsible='QA', start='2026-12-12',
                                       due='2026-12-20', progress='0')),
             (site, 'samples', sample_input),
             (site.samples, 'samples', dict(sample_input, SampleCode='QA-NEW-FOLDER')),
             (cl, 'samples', dict(sample_input, SampleCode='QA-NEW-CLIENT'))]
    setup_folders = {api.get_portal_type(o): o for o in site.setup.objectValues()}
    tests.extend([
        (setup_folders['SampleTypes'], 'reference',
         dict(title=u'QA Excel variété', prefix='QAXL', min_volume='10 g',
              retention_period='1440', hazardous='Non')),
        (setup_folders['SamplePoints'], 'reference',
         dict(title='QA Excel point', sample_types=api.get_uid(typ),
              sampling_frequency='120', composite='Oui')),
        (setup_folders['AnalysisCategories'], 'reference',
         dict(title='QA Excel category', department=api.get_uid(department), sort_key='2'))])
    for container, kind, inputs in tests:
        checkpoint = transaction.savepoint(optimistic=True)
        try:
            if kind == 'reference':
                newSecurityManager(None, user.__of__(app.acl_users))
                if api.get_portal_type(container) == 'SampleTypes':
                    for field, folder in [('sample_matrix', 'SampleMatrices'), ('container_type', 'ContainerTypes')]:
                        link = api.create(setup_folders[folder], bulk.REFERENCES[folder],
                                          title=u'QA Excel ' + folder)
                        link.reindexObject()
                        inputs[field] = api.get_uid(link)
            request.form['audit_id'] = first['id']
            assert kind in bulk.available(container), kind
            columns, mandatory = bulk.schema(container, kind)
            request.form['excel_page'] = '0'
            if kind == 'samples':
                try:
                    bulk.check_sample_lists(columns, mandatory, {1: ['QA']})
                except bulk.Invalid as exc:
                    assert all(label in exc.args[0] for label in
                               (u'Contact', u'Type', u'Réceptionniste'))
                else:
                    raise AssertionError('Incomplete sample catalog accepted')
                sparse = [[u'QA'] + [u''] * (len(columns)-1) for _ in range(6)]
                sparse[1][1] = u'QA'
                try:
                    bulk.check_sample_cells([[], []] + sparse, columns, mandatory)
                except bulk.Invalid as exc:
                    assert u'Contact (B), lignes 3, 5–8' in exc.args[0]
                    assert u'Type (C), lignes 3–8' in exc.args[0]
                    assert u'Réceptionniste (R), lignes 3–8' in exc.args[0]
                else:
                    raise AssertionError('Incomplete rows accepted')
            data = bulk.template(container, kind, columns, mandatory)
            workbook = load_workbook(BytesIO(data))
            for index, (fieldname, label) in enumerate(columns, 1):
                cell = workbook.active.cell(3, index)
                assert not cell.protection.locked
                assert (cell.fill.fgColor.rgb == 'FF9DC3E6') == (fieldname in mandatory)
                if fieldname in inputs:
                    value = inputs[fieldname]
                    if (kind == 'samples' and fieldname in bulk.REFS or
                            kind == 'reference' and fieldname in bulk.SETUP_LINKS):
                        if kind == 'samples':
                            labels = bulk.sample_labels(container, fieldname)
                            matches = [title for title, uid in labels.items() if uid == value]
                            assert matches and not matches[0].endswith('[' + value + ']'), fieldname
                            assert any(item.value == matches[0] for items in workbook['Choix'].rows
                                       for item in items), fieldname
                        else:
                            matches = [item.value for items in workbook['Choix'].rows for item in items
                                       if item.value and item.value.endswith('[' + value + ']')]
                        assert matches, fieldname
                        value = matches[0]
                    if (kind == 'samples' and fieldname in bulk.REFS or
                            kind in ('supply', 'equipment') and fieldname in ('level', 'unit', 'condition', 'place')):
                        assert any(rule.type == 'list' and cell.coordinate in rule.sqref
                                   for rule in workbook.active.data_validations.dataValidation), fieldname
                    cell.value = value
            buf = BytesIO()
            workbook.save(buf)
            nonce, parsed = bulk.parse(container, kind, columns, mandatory, buf.getvalue())
            assert len(parsed) == 1
            if kind == 'samples' and container == site.samples:
                original = buf.getvalue()
                def pair(overrides):
                    trial = load_workbook(BytesIO(original))
                    for j, (name, label) in enumerate(columns, 1):
                        trial.active.cell(4, j).value = overrides.get(name, trial.active.cell(3, j).value)
                    output = BytesIO()
                    trial.save(output)
                    return bulk.parse(container, kind, columns, mandatory, output.getvalue())
                different = utils.create_client(site, 'QA secondary', 'QASECOND')
                alien = utils.create_contact(different, 'QA', 'Secondary')
                alien.reindexObject()
                for override, message in [
                        (dict(Contact=None, SampleType=None), u'Contact (B), ligne 4'),
                        (dict(AnalysisSheetNumber='QA-DUP'), u'Ligne 4 : code'),
                        (dict(SampleCode='QA-LATE', DateReceived='2026-12-14 08:00'), u'Ligne 4'),
                        (dict(SampleCode='QA-BAD', DateSampled='2026-02-30 10:00'), u'Ligne 4'),
                        (dict(SampleCode='QA-NUM', EntryVoucher=1234), u'Cellule T4'),
                        (dict(SampleCode='QA-FORM', EntryVoucher='=1+1'), u'Formules'),
                        (dict(SampleCode='QA-OTHER', Contact=api.get_uid(alien)), u'Contact (B)')]:
                    try:
                        trial_nonce, trial_rows = pair(override)
                        bulk.apply_once(container, request, kind, trial_nonce, trial_rows)
                    except bulk.Invalid as exc:
                        assert message in bulk.to_text(exc.args[0]), repr(exc)
                    else:
                        raise AssertionError('Invalid sample pair accepted')
                    assert len(cl.objectIds('AnalysisRequest')) == 2
                    assert nonce not in bulk.IAnnotations(container).get(bulk.HISTORY, {})
                nonce, parsed = pair(dict(SampleCode='QA-PAIR', AnalysisSheetNumber='QA-PAIR'))
                bulk.apply_once(container, request, kind, nonce, parsed)
                assert len(cl.objectIds('AnalysisRequest')) == 4
                try:
                    bulk.apply_once(container, request, kind, nonce, parsed)
                except bulk.Invalid as exc:
                    assert u'déjà été importé' in bulk.to_text(exc.args[0])
                else:
                    raise AssertionError('Workbook replay accepted')
            else:
                bulk.apply(container, request, kind, parsed)
            request.form['excel_page'] = '1'
            if kind not in ('samples', 'repetitions'):
                reopened = load_workbook(BytesIO(bulk.template(container, kind, columns, mandatory)))
                assert reopened.active.cell(3, reopened.active.max_column).value, 'missing existing row'
            if kind == 'contacts':
                sheet = reopened.active
                pos = next(i for i in range(3, 53) if sheet.cell(i, 2).value == 'Recette')
                sheet.cell(pos, 3).value = u'contact@example.org'
                sheet.cell(pos, 3).hyperlink = 'mailto:contact@example.org'
                buf = BytesIO()
                reopened.save(buf)
                nonce, updated = bulk.parse(container, kind, columns, mandatory, buf.getvalue())
                assert len(updated) == 1
                bulk.apply(container, request, kind, updated)
                assert updated[0][1]['_original'][1].getField('EmailAddress').get(
                    updated[0][1]['_original'][1]) == 'contact@example.org'
            if kind == 'list_clientsfolder':
                from senaite.core.catalog import CLIENT_CATALOG
                clients = [o for o in container.objectValues('Client') if o.getClientID() == 'QABULK']
                assert len(clients) == 1, 'client ID'
                client = clients[0]
                assert bulk.to_text(client.getField('Name').get(client)) == inputs['Name'], 'client name'
                assert bulk.to_text(client.Title()) == inputs['Name'], 'client title'
                brains = api.search({'UID': api.get_uid(client)}, catalog=CLIENT_CATALOG)
                assert len(brains) == 1, 'client catalog count'
                assert bulk.to_text(brains[0].Title) == inputs['Name'], 'indexed client name'
                sheet = reopened.active
                pos = next(i for i in range(3, 53) if sheet.cell(i, 2).value == 'QABULK')
                sheet.cell(pos, 3).value = u'qa@example.org'
                sheet.cell(pos, 3).hyperlink = 'mailto:qa@example.org'
                sheet.cell(pos, 4).value = u'+261 000'
                buf = BytesIO()
                reopened.save(buf)
                args = (container, kind, columns, mandatory, buf.getvalue())
                for wrong in ('mailto:other@example.org', 'https://example.org/',
                              'mailto:qa@example.org?subject=test'):
                    sheet.cell(pos, 3).hyperlink = wrong
                    bad = BytesIO()
                    reopened.save(bad)
                    try:
                        bulk.parse(container, kind, columns, mandatory, bad.getvalue())
                    except bulk.Invalid:
                        pass
                    else:
                        raise AssertionError('unsafe link accepted')
                nonce, updated = bulk.parse(*args)
                assert len(updated) == 1
                bulk.apply(container, request, kind, updated)
                assert client.getField('EmailAddress').get(client) == 'qa@example.org'
                assert client.getField('Phone').get(client) == '+261 000'
                try:
                    bulk.parse(*args)
                except bulk.Invalid:
                    pass
                else:
                    raise AssertionError('stale client accepted')
                from senaite.trimeta.samplefields.browser import excel_log as log
                events = IAnnotations(site)[log.LOG]
                entry = events.keys()[-1]
                assert 'qa@example.org' in events[entry]['after']
                try:
                    log.withdraw(entry, 'QA')
                except bulk.Unauthorized:
                    pass
                else:
                    raise AssertionError('non-admin withdrew log')
                newSecurityManager(None, user.__of__(app.acl_users))
                try:
                    try:
                        log.withdraw(entry, ' ')
                    except ValueError:
                        pass
                    else:
                        raise AssertionError('missing reason')
                    log.withdraw(entry, 'QA withdrawal')
                    assert entry in events and events[events.keys()[-1]]['reason'] == 'QA withdrawal'
                    archive = load_workbook(BytesIO(bulk.template(container, kind, columns, mandatory)))
                    sheet = archive.active
                    sheet.cell(pos, sheet.max_column-1).value = 'QA archive'
                    buf = BytesIO()
                    archive.save(buf)
                    nonce, updates = bulk.parse(container, kind, columns, mandatory, buf.getvalue())
                    old_method = request.get('REQUEST_METHOD', 'GET')
                    request.set('REQUEST_METHOD', 'POST')
                    try:
                        bulk.apply(container, request, kind, updates)
                        assert any(ev['source'] == 'SENAITE' and ev['target'] == api.get_uid(client)
                                   and ev['reason'] == 'QA archive' for ev in events.values()), 'workflow trace'
                    finally:
                        request.set('REQUEST_METHOD', old_method)
                    assert not api.is_active(client), 'active after archive'
                    assert events[events.keys()[-1]]['reason'] == 'QA archive'
                finally:
                    newSecurityManager(request, actor.__of__(site.acl_users))
            if kind == 'samples':
                assert len(cl.objectIds('AnalysisRequest')) == 2 + len(parsed)
                from senaite.trimeta.samplefields.browser.sample_excel import export_samples
                items = bulk.existing_samples(container, api.get_uid(cl))
                assert items, 'No editable sample'
                data = export_samples(items[0], request, [item.getId() for item in items])
                incoming = bulk.read_book(data, choices=True)
                assert bulk.update_samples(container, request, data, incoming) == 0
                if container == site.samples:
                    edit_book = load_workbook(BytesIO(data))
                    column = incoming[0].index('Aroma') + 1
                    assert not edit_book.active.cell(3, column).protection.locked, 'Aroma locked'
                    edit_book.active.cell(3, column).value = u'Boisé'
                    buf = BytesIO()
                    edit_book.save(buf)
                    changed = buf.getvalue()
                    assert bulk.update_samples(container, request, changed,
                                               bulk.read_book(changed, choices=True)) == 1
                    assert bulk.to_text(items[0].getField('Aroma').get(items[0])) == u'Boisé'
                    try:
                        bulk.update_samples(container, request, data, incoming)
                    except bulk.Invalid:
                        pass
                    else:
                        raise AssertionError('Outdated workbook accepted')
                if container == cl:
                    other = utils.create_client(site, 'QA other', 'QAOTHER')
                    try:
                        bulk.update_samples(other, request, data, incoming)
                    except bulk.Invalid:
                        pass
                    else:
                        raise AssertionError('Cross-client import accepted')
                created = [o for o in cl.objectValues('AnalysisRequest')
                           if o.getField('SampleCode').get(o) == inputs['SampleCode']][0]
                assert created.getField('ClientAssignedSampleCode').get(created) == 'CLI-TEST'
                expected = u'Boisé' if container == site.samples and created == items[0] else u'Vanillé'
                assert bulk.to_text(created.getField('Aroma').get(created)) == expected
                assert api.get_uid(contact) in created.getField('AnalysisPreparer').getRaw(created)
            if kind == 'reference':
                typename = bulk.REFERENCES[api.get_portal_type(container)]
                matches = [o for o in container.objectValues() if api.get_portal_type(o) == typename
                           and bulk.to_text(o.Title()) == inputs['title']]
                assert len(matches) == 1, typename
                try:
                    bulk.apply(container, request, kind, parsed)
                except bulk.Invalid as invalid:
                    assert u'Nom déjà utilisé' in bulk.to_text(invalid.args[0])
                else:
                    raise AssertionError('Duplicate accepted')
            if kind == 'batches':
                batch = next(o for o in container.objectValues('Batch') if o.Title() == 'QA serie')
                assert 'samples' in bulk.available(batch), 'Batch reception unavailable'
                bulk.apply(batch, request, 'samples', [(3, dict(sample_input, SampleCode='QA-BATCH'))])
                linked = bulk.existing_samples(batch, api.get_uid(cl))
                assert len(linked) == 1 and linked[0].getField('SampleCode').get(linked[0]) == 'QA-BATCH'
        except Exception as error:
            traceback.print_exc()
            failures.append('%s=%s' % (api.get_portal_type(container) if kind == 'reference' else kind, repr(error)[:165]))
        finally:
            request.form.pop('audit_id', None)
            request.form.pop('excel_page', None)
            checkpoint.rollback()
    newSecurityManager(None, user.__of__(app.acl_users))
    if failures:
        raise RuntimeError('Bulk workbook qualification: ' + ', '.join(failures))
    site._trimeta_qa_seed = True
    transaction.commit()
    for obj in samples + [ws]:
        print('QA_URL ' + '/'.join(obj.getPhysicalPath()))
finally:
    transaction.abort()
    setSite(None)

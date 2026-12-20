# -*- coding: utf-8 -*-
"""Reopen only the disposable CI fixture after the browser transaction tests."""
import os
from decimal import Decimal

import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from bika.lims import api
from zope.component.hooks import setSite
from zope.globalrequest import setRequest
from zope.interface import alsoProvides

from senaite.trimeta.samplefields.interfaces import ISenaiteTrimetaLayer
from senaite.trimeta.samplefields.security.guards import WorkflowGuard
from senaite.trimeta.samplefields.security.ledger import current_approval, read_ledger
from senaite.trimeta.samplefields.security.provenance import contributors_from_ledger
from senaite.trimeta.samplefields.security.resolver import resolve_context
from senaite.trimeta.samplefields.security.revision import protected_scientific_snapshot
from senaite.trimeta.samplefields.security.scientific_scope import resolve_sample_analyses
from senaite.trimeta.samplefields.security.snapshot import object_uid


def require(condition, message):
    if not condition:
        raise AssertionError(message)


require(os.environ.get("QA_READBACK") == "recette" and all(
    os.path.isfile("/data/" + marker) for marker in (".recette", ".ready", ".seeded")),
    "Dedicated fixture required")
app = makerequest(app)
site = app["senaite"]
setSite(site)
request = site.REQUEST
setRequest(request)
alsoProvides(request, ISenaiteTrimetaLayer)
try:
    admin = app.acl_users.getUserById("admin")
    require(admin is not None, "Missing fixture administrator")
    newSecurityManager(None, admin.__of__(app.acl_users))
    site.setupCurrentSkin(request)
    require(getattr(site, "_trimeta_qa_seed", False), "Synthetic marker missing")
    from senaite.trimeta.samplefields.listings.metrology import CalibrationListingAdapter, STATUS, LABELS
    from senaite.trimeta.samplefields.metrology_fields import FIELDS, calibration_assessment
    from bika.lims.browser.instrument import InstrumentCalibrationsView
    from zope.component import subscribers
    from senaite.app.listing.interfaces import IListingViewAdapter
    instrument_uid, calibration_records = site._trimeta_qa_metrology
    instrument = api.get_object_by_uid(instrument_uid)
    view = InstrumentCalibrationsView(instrument, request)
    adapters = [item for item in subscribers((view, instrument), IListingViewAdapter)
                if isinstance(item, CalibrationListingAdapter)]
    require(len(adapters) == 1, "Metrology listing adapter not registered")
    adapter = adapters[0]
    adapter.before_render()
    require(STATUS in view.columns and all(
        STATUS in state["columns"] for state in view.review_states),
        "Metrology column missing")
    for uid, expected, measured in calibration_records:
        calibration = api.get_object_by_uid(uid)
        row = {"state_class": "state-inactive"}
        before = tuple(calibration.getField(name).get(calibration)
                       for name, label, numeric in FIELDS)
        adapter.folder_item(calibration, row, 0)
        require(row[STATUS] == LABELS[expected] and row["TrimetaMeasured"] == measured,
                "Native metrology row mismatch")
        require(row["state_class"] == "state-inactive", "Native state overwritten")
        require(calibration_assessment(calibration) == expected and
                before == tuple(calibration.getField(name).get(calibration)
                                for name, label, numeric in FIELDS),
                "Listing changed scientific inputs")
    print("PASS native metrology listing, advisory status and read-only rendering")
    # Native life-history listing with four different intervention types.
    from DateTime import DateTime
    from AccessControl import Unauthorized
    from zope.component import queryMultiAdapter
    from senaite.trimeta.samplefields.browser.equipment_life import EquipmentLifeView
    checkpoint = transaction.savepoint(optimistic=True)
    try:
        for kind in ("InstrumentMaintenanceTask", "InstrumentCertification",
                     "InstrumentValidation"):
            api.create(instrument, kind, title="QA " + kind, Instrument=instrument)
        life = queryMultiAdapter((instrument, request), name="trimeta-equipment-life")
        require(isinstance(life, EquipmentLifeView), "Life history view not registered")
        require(not life.context_actions and not life.allow_edit
                and not life.show_workflow_action_buttons, "History is not read-only")
        objects = [obj for obj in instrument.objectValues()
                   if obj.portal_type in life.contentFilter["portal_type"]]
        require(len(objects) == 6, "Unexpected life history size")
        require(all(life.allowed_object(obj) for obj in objects), "Missing native intervention")
        require(life.contentFilter["path"]["depth"] == 1
                and life.contentFilter["path"]["query"] == api.get_path(instrument),
                "History scope not restricted")
        other_instrument = api.create(site.bika_setup.bika_instruments, "Instrument",
                                      title="QA other instrument")
        foreign_task = api.create(other_instrument, "InstrumentCalibration",
                                  title="QA foreign calibration", Instrument=other_instrument)
        require(not life.allowed_object(foreign_task), "Foreign instrument leaked")
        for obj in objects:
            row = {"url": obj.absolute_url(), "Title": obj.Title(), "replace": {}}
            life.folderitem(obj, row, 0)
            require(row["TrimetaLifeType"] and row["TrimetaLifeCreated"],
                    "Life history row incomplete")
        require("trimeta_equipment_life" in [action.getId() for action in
                site.portal_types.Instrument.listActions()], "Life history tab missing")
        external = site.acl_users.getUserById("qa_client")
        newSecurityManager(request, external.__of__(site.acl_users))
        try:
            EquipmentLifeView(instrument, request)
        except Unauthorized:
            pass
        else:
            raise AssertionError("External client allowed to see equipment history")
    finally:
        newSecurityManager(None, admin.__of__(app.acl_users))
        checkpoint.rollback()
    print("PASS native equipment life history, four types, scope and external denial")
    from zope.annotation.interfaces import IAnnotations
    from senaite.trimeta.samplefields.browser.inventory import STORE, post_entry
    from senaite.trimeta.samplefields import inventory as inv
    from senaite.trimeta.samplefields.browser.equipment_stock import EquipmentStockView
    store = IAnnotations(site)[STORE]
    checkpoint = transaction.savepoint(optimistic=True)
    try:
        form = dict(code="QA-BALANCE", kind="equipment", category="Balance",
                    name="QA balance", unit=u"Pi\u00e8ce(s)", amount="1",
                    condition="Bon", level="required", place="Placard 1", minimum="0")
        now = "2026-12-17 12:00:00"
        actor = "qa_labmanager"
        form.update(brand="QA", reference="QA-REF-1", specifics="0.01 g",
                    test_function="Pesage", test_status="NOK")
        created = post_entry(store, "create", form, actor, True, now)
        before_issue = store["revision"]
        try:
            post_entry(store, "issue", dict(code="QA-BALANCE", amount="1"), actor, False, now)
        except inv.Refused:
            pass
        else:
            raise AssertionError("NOK equipment issued")
        require(store["revision"] == before_issue, "Denied issue created a movement")
        form.update(test_status="OK")
        require(not inv.instrument_event(created, instrument_uid), "Retroactive stock link")
        linked = post_entry(store, "update", dict(form, instrument_uid=instrument_uid),
                            actor, True, now)
        require(inv.instrument_event(linked, instrument_uid)
                and linked["before"].get("instrument_uid") is None,
                "Incorrect stock link audit")
        issued = post_entry(store, "issue", dict(code="QA-BALANCE", amount="1"),
                            actor, True, now)
        require(inv.instrument_event(issued, instrument_uid), "Link lost on movement")
        require(created["after"]["test_status"] == "NOK"
                and issued["after"]["test_status"] == "OK"
                and issued["after"]["reference"] == "QA-REF-1"
                and issued["after"]["test_function"] == "Pesage",
                "Equipment status history changed")
        require(store["items"]["QA-BALANCE"]["instrument_uid"] == instrument_uid,
                "Link not persisted in item")
        from senaite.trimeta.samplefields.browser.inventory import instrument_details
        instrument.getField("Model").set(instrument, "QA-MODELE")
        instrument.getField("SerialNo").set(instrument, "QA-SERIE")
        instrument.getField("AssetNumber").set(instrument, "QA-ASSET")
        facts = instrument_details(site, store["items"]["QA-BALANCE"])
        require(facts["url"] == instrument.absolute_url()
                and facts["life_url"] == instrument.absolute_url() + "/@@trimeta-equipment-life"
                and set(("QA-MODELE", "QA-SERIE", "QA-ASSET")).issubset(
                    set(f["value"] for f in facts["facts"])),
                "Native equipment characteristics not projected")
        instrument.getField("Model").set(instrument, "QA-MODELE-2")
        require("QA-MODELE-2" in [f["value"] for f in
                instrument_details(site, store["items"]["QA-BALANCE"])["facts"]],
                "Equipment characteristics duplicated or stale")
        require(not instrument_details(site, created["after"]),
                "Unlinked stock disclosed an instrument")
        require(not instrument_details(site, dict(created["after"], kind="supply",
                                                   instrument_uid=instrument_uid)),
                "Supply disclosed instrument characteristics")
        foreign = site.acl_users.getUserById("qa_client")
        newSecurityManager(request, foreign.__of__(site.acl_users))
        try:
            require(not instrument_details(site, store["items"]["QA-BALANCE"]),
                    "External client disclosed instrument characteristics")
        finally:
            newSecurityManager(None, admin.__of__(app.acl_users))
        print("PASS linked equipment native characteristics, live values and external denial")
        from senaite.trimeta.samplefields.browser.equipment_life import EquipmentTimelineView
        previous_method = request.get("REQUEST_METHOD")
        request.set("REQUEST_METHOD", "GET")
        try:
            timeline = queryMultiAdapter((instrument, request), name="trimeta-equipment-timeline")
            require(isinstance(timeline, EquipmentTimelineView), "Combined timeline not registered")
            revision = store["revision"]
            rows = timeline.collect()
            native = [row for row in rows if row["source"] == "native"]
            stock_rows = [row for row in rows if row["source"] == "stock"]
            require(len(native) == 3 and len(stock_rows) == 2,
                    "Unexpected combined timeline scope")
            require(all(row["title"] == "QA-BALANCE" for row in stock_rows),
                    "Foreign stock event in combined timeline")
            require([row["key"] for row in stock_rows] ==
                    ["%012d" % issued["number"], "%012d" % linked["number"]],
                    "Timeline lost stock attribution or ordering")
            require(stock_rows[0]["condition_after"] == "Bon"
                    and stock_rows[0]["actor"] == actor, "Timeline lost movement evidence")
            require([row["date"] for row in rows] == sorted(
                    [row["date"] for row in rows], reverse=True),
                    "Timeline order inconsistent")
            require(store["revision"] == revision, "Timeline changed stock")
            newSecurityManager(request, foreign.__of__(site.acl_users))
            try:
                timeline.collect()
            except Unauthorized:
                pass
            else:
                raise AssertionError("External client allowed combined timeline")
        finally:
            newSecurityManager(None, admin.__of__(app.acl_users))
            request.set("REQUEST_METHOD", previous_method)
        print("PASS combined equipment timeline: native interventions, scoped stock, order and external denial")
        require(sum(inv.instrument_event(event, instrument_uid) for event in
                    store["journal"].values()) == 2, "Wrong linked history scope")
        before = store["revision"]
        try:
            post_entry(store, "update", dict(form, instrument_uid=""),
                       actor, True, now)
        except inv.Refused:
            pass
        else:
            raise AssertionError("Equipment unlink allowed")
        require(store["revision"] == before, "Rejected unlink changed revision")
        require("trimeta_equipment_stock" in [action.getId() for action in
                site.portal_types.Instrument.listActions()], "Stock tab missing")
    finally:
        checkpoint.rollback()
    print("PASS explicit equipment stock linkage, immutable audit and scoped movements")
    from senaite.trimeta.samplefields.browser.inventory import presentation
    from copy import deepcopy
    for code in ("PIP-001", "QA-ETH-001"):
        legacy = dict(store["items"][code])
        legacy.pop("acquired", None)
        legacy.pop("manufactured", None)
        before = deepcopy(legacy)
        display = presentation(legacy, "2026-12-17")
        require(display["acquired"] == "" and display["manufactured"] == "",
                "Legacy optional dates not rendered safely")
        require(legacy == before, "Legacy presentation changed stock")
    print("PASS legacy stock cards render missing optional dates without mutation")
    from senaite.trimeta.samplefields.browser.reminders import RemindersView
    from senaite.trimeta.samplefields.browser.inventory import access
    checkpoint = transaction.savepoint(optimistic=True)
    previous_method = request.get("REQUEST_METHOD")
    try:
        request.set("REQUEST_METHOD", "GET")
        labmanager = site.acl_users.getUserById("qa_labmanager")
        newSecurityManager(request, labmanager.__of__(site.acl_users))
        require(access(site) == "manage", "Reminder manager missing")
        view = queryMultiAdapter((site, request), name="trimeta-reminders")
        require(isinstance(view, RemindersView), "Reminder view missing")
        revision = store["revision"]
        due_field = instrument.getField("TrimetaNextVerification")
        require(due_field is not None, "Verification date missing")
        due_field.set(instrument, DateTime())
        stock_rows, expiry_rows = view.collect(DateTime().asdatetime().date(), 30)
        require(store["revision"] == revision, "Reminder mutated stock")
        require(any(row["category"] == "verification" and row["state_code"] == "due"
                    and row["reference"] == instrument_uid for row in expiry_rows),
                "Missing explicit instrument deadline")
        # A native instrument without a usable visible certificate is not OK.
        require(any(row["url"] == instrument.absolute_url() and row["kind"] == "Certificat"
                    for row in expiry_rows), "Missing instrument certificate reminder")
        external = site.acl_users.getUserById("qa_client")
        newSecurityManager(request, external.__of__(site.acl_users))
        try:
            view.collect(DateTime().asdatetime().date(), 30)
        except Unauthorized:
            pass
        else:
            raise AssertionError("Client allowed reminder dashboard")
    finally:
        newSecurityManager(None, admin.__of__(app.acl_users))
        request.set("REQUEST_METHOD", previous_method)
        checkpoint.rollback()
    print("PASS read-only reminder collection and external denial")
    from senaite.trimeta.samplefields.browser.audit import AuditView, STORE as AUDIT_STORE
    from plone.protect import createToken
    audit_store = IAnnotations(site)[AUDIT_STORE]
    require(audit_store["revision"] == 4, "Unexpected audit seed")
    checkpoint = transaction.savepoint(optimistic=True)
    previous_method = request.get("REQUEST_METHOD")
    try:
        manager = site.acl_users.getUserById("qa_labmanager")
        newSecurityManager(request, manager.__of__(site.acl_users))
        request.set("REQUEST_METHOD", "POST")
        request.form.clear()
        row = audit_store["items"]["AUD-00000001"]
        from senaite.trimeta.samplefields.audit import FIELDS
        payload = dict((key, row[key]) for key in FIELDS)
        payload.update(operation="update", id=row["id"], revision="4",
                       finding="QA corrected via POST", _authenticator=createToken())
        request.form.update(payload)
        view = queryMultiAdapter((site, request), name="trimeta-audit")
        require(isinstance(view, AuditView), "Audit view missing")
        view()
        require(audit_store["revision"] == 5 and
                audit_store["journal"][5]["actor"] == "qa_labmanager",
                "Audit POST did not record actor")
        view()
        require(audit_store["revision"] == 5, "Stale audit write accepted")
        analyst = site.acl_users.getUserById("qa_analyst")
        newSecurityManager(request, analyst.__of__(site.acl_users))
        try:
            view()
        except Unauthorized:
            pass
        else:
            raise AssertionError("Analyst wrote audit")
        external = site.acl_users.getUserById("qa_client")
        newSecurityManager(request, external.__of__(site.acl_users))
        request.set("REQUEST_METHOD", "GET")
        try:
            view()
        except Unauthorized:
            pass
        else:
            raise AssertionError("Client read audit")
    finally:
        newSecurityManager(None, admin.__of__(app.acl_users))
        request.form.clear()
        request.set("REQUEST_METHOD", previous_method)
        checkpoint.rollback()
    print("PASS audit POST, actor, stale revision and role denial")
    from senaite.trimeta.samplefields.browser.corrective import CorrectiveView, STORE as ACTION_STORE
    from senaite.trimeta.samplefields.corrective import FIELDS as ACTION_FIELDS
    action_store = IAnnotations(site)[ACTION_STORE]
    checkpoint = transaction.savepoint(optimistic=True)
    previous_method = request.get("REQUEST_METHOD")
    try:
        manager = site.acl_users.getUserById("qa_labmanager")
        newSecurityManager(request, manager.__of__(site.acl_users))
        request.set("REQUEST_METHOD", "POST")
        request.form.clear()
        row = action_store["items"]["ACT-00000001"]
        payload = dict((key, row[key]) for key in ACTION_FIELDS)
        payload.update(operation="update", id=row["id"], audit_id=row["audit_id"],
                       revision="4", progress="100", evidence="QA evidence",
                       _authenticator=createToken())
        request.form.update(payload)
        view = queryMultiAdapter((site, request), name="trimeta-corrective")
        require(isinstance(view, CorrectiveView), "Corrective view missing")
        view()
        require(action_store["revision"] == 5 and
                action_store["journal"][5]["actor"] == "qa_labmanager" and
                action_store["items"][row["id"]]["progress"] == 100,
                "Corrective POST failed")
        view()
        require(action_store["revision"] == 5, "Stale corrective write accepted")
        analyst = site.acl_users.getUserById("qa_analyst")
        newSecurityManager(request, analyst.__of__(site.acl_users))
        try:
            view()
        except Unauthorized:
            pass
        else:
            raise AssertionError("Analyst wrote corrective action")
        external = site.acl_users.getUserById("qa_client")
        newSecurityManager(request, external.__of__(site.acl_users))
        request.set("REQUEST_METHOD", "GET")
        try:
            view()
        except Unauthorized:
            pass
        else:
            raise AssertionError("Client read corrective action")
    finally:
        newSecurityManager(None, admin.__of__(app.acl_users))
        request.form.clear()
        request.set("REQUEST_METHOD", previous_method)
        checkpoint.rollback()
    print("PASS corrective POST, audit link, history, stale revision and role denial")
    # Run actual registered views with authenticated synthetic POST requests.
    checkpoint = transaction.savepoint(optimistic=True)
    previous_method = request.get("REQUEST_METHOD")
    try:
        manager = site.acl_users.getUserById("qa_labmanager")
        reviewer = site.acl_users.getUserById("qa_labmanager2")
        def audit_post(name, user, data):
            newSecurityManager(request, user.__of__(site.acl_users))
            request.set("REQUEST_METHOD", "POST")
            request.form.clear()
            request.form.update(data)
            request.form["_authenticator"] = createToken()
            return queryMultiAdapter((site, request), name=name)()
        row = action_store["items"]["ACT-00000001"]
        parent = row["audit_id"]
        payload = dict((key, row[key]) for key in ACTION_FIELDS)
        payload.update(operation="update", id=row["id"], audit_id=parent,
                       revision="4", progress="100", evidence="QA final")
        audit_post("trimeta-corrective", manager, payload)
        require(action_store["revision"] == 5, "Completion POST failed")
        decision = dict(operation="verify", id=row["id"], audit_id=parent,
                        revision="5", outcome="effective", reason="QA verification")
        closure = dict(operation="close", id=parent, revision="4",
                       action_revision="5", reason="QA closure")
        audit_post("trimeta-corrective", manager, decision)
        require(action_store["revision"] == 5, "Self verification accepted")
        audit_post("trimeta-audit", reviewer, closure)
        require(audit_store["revision"] == 4, "Premature closure accepted")
        audit_post("trimeta-corrective", reviewer, decision)
        require(action_store["revision"] == 6 and
                action_store["items"][row["id"]]["verification"]["actor"] == "qa_labmanager2",
                "Independent verification failed")
        audit_post("trimeta-audit", reviewer, closure)
        require(audit_store["revision"] == 4, "Stale action revision accepted")
        closure["action_revision"] = "6"
        audit_post("trimeta-audit", reviewer, closure)
        require(audit_store["revision"] == 5 and
                audit_store["items"][parent]["closure"]["actions"] == ((row["id"], 6),),
                "Closure did not retain exact verified action")
        payload.update(revision="6", progress="90")
        audit_post("trimeta-corrective", manager, payload)
        require(action_store["revision"] == 6, "Closed action changed")
        payload.update(operation="create", id="")
        audit_post("trimeta-corrective", manager, payload)
        require(action_store["revision"] == 6, "New action on closed audit accepted")
        audit_row = audit_store["items"][parent]
        edit = dict((key, audit_row[key]) for key in FIELDS)
        edit.update(operation="update", id=parent, revision="5", finding="Changed")
        audit_post("trimeta-audit", manager, edit)
        require(audit_store["revision"] == 5, "Closed audit changed")
    finally:
        newSecurityManager(None, admin.__of__(app.acl_users))
        request.form.clear()
        request.set("REQUEST_METHOD", previous_method)
        checkpoint.rollback()
    print("PASS effectiveness and closure HTTP: self denial, stale revision, exact decision, closed write denial")
    previous_method = request.get("REQUEST_METHOD")
    try:
        from datetime import date
        from senaite.trimeta.samplefields.browser.reminders import RemindersView
        from senaite.trimeta.samplefields.notifications import prepare_digest
        newSecurityManager(request, manager.__of__(site.acl_users))
        request.set("REQUEST_METHOD", "GET")
        view = RemindersView(site, request)
        today = date(2027, 1, 18)
        stock_rows, instruments = view.collect(today, 30)
        quality = view.quality(today, 30)
        require(any(r["reference"] == "AUD-00000001" and r["state_code"] == "overdue"
                    for r in quality), "Missing audit reminder")
        require(any(r["reference"] == "ACT-00000001" and r["state_code"] == "overdue"
                    for r in quality), "Missing corrective reminder")
        require(not any(r["reference"] == "ACT-00000003" for r in quality),
                "Closed corrective action included")
        candidates = stock_rows + instruments + quality
        digest = prepare_digest(candidates + candidates, today)
        keys = [r["key"] for r in digest]
        require(len(keys) == len(set(keys)) and
                not prepare_digest(candidates, today, keys), "Digest deduplication failed")
        require(audit_store["revision"] == 4 and action_store["revision"] == 4,
                "Simulation mutated audit data")
    finally:
        newSecurityManager(None, admin.__of__(app.acl_users))
        request.set("REQUEST_METHOD", previous_method)
    print("PASS notification simulation, overdue quality alerts and repeat suppression")
    # Independent ZODB connections: no concurrent duplicate claims may commit.
    from ZODB import DB
    from ZODB.MappingStorage import MappingStorage
    from ZODB.POSException import ConflictError
    from senaite.trimeta.samplefields import notification_queue as nq
    from senaite.trimeta.samplefields.notification_storage import fresh as queue_fresh
    db = DB(MappingStorage())
    tm1, tm2 = transaction.TransactionManager(), transaction.TransactionManager()
    c1, c2 = db.open(transaction_manager=tm1), db.open(transaction_manager=tm2)
    try:
        tm1.begin()
        c1.root()["queue"] = queue_fresh()
        alert = dict(category="stock", reference="QA-CONCURRENT", state_code="low", date="")
        row = nq.enqueue(c1.root()["queue"], alert, "2026-12-17", "qa_sink", 0, "qa", "now")
        key = row["id"]
        tm1.commit()
        tm1.begin()
        tm2.begin()
        first, second = c1.root()["queue"], c2.root()["queue"]
        nq.claim(first, key, 1, "c"*32, 3, "qa1", "now")
        nq.claim(second, key, 1, "d"*32, 3, "qa2", "now")
        tm1.commit()
        try:
            tm2.commit()
        except ConflictError:
            tm2.abort()
        else:
            raise AssertionError("Concurrent claim committed")
        tm2.begin()
        current = c2.root()["queue"]
        require(current["revision"] == 2 and current["items"][key]["token"] == "c"*32,
                "Duplicate claim changed persistent state")
    finally:
        tm1.abort()
        tm2.abort()
        c1.close()
        c2.close()
        db.close()
    print("PASS concurrent ZODB notification claims serialize; no duplicate committed claim")
    # Native Python 2.7 SMTP protocol and durable reservation tests.
    import unittest
    from senaite.trimeta.samplefields.tests.test_notification_transport import test_suite as smtp_suite
    from senaite.trimeta.samplefields.tests.test_notification_worker import test_suite as worker_suite
    from senaite.trimeta.samplefields.tests.test_notification_scheduler import test_suite as scheduler_suite
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(
        [smtp_suite(), worker_suite(), scheduler_suite()]))
    require(result.wasSuccessful(), "Native SMTP/worker qualification failed")
    print("PASS native SMTP and transactional worker on dedicated ZODB")
    from senaite.trimeta.samplefields.tests.test_audit_concurrency import test_suite as audit_concurrency_suite
    result = unittest.TextTestRunner(verbosity=2).run(audit_concurrency_suite())
    require(result.wasSuccessful(), "Audit closure concurrency failed")
    print("PASS concurrent audit closure and corrective updates, including first action creation")

    from senaite.trimeta.samplefields.browser.notification_config import (
        STORE as CONFIG_STORE, NotificationConfigView)
    config = IAnnotations(site)[CONFIG_STORE]
    checkpoint = transaction.savepoint(optimistic=True)
    previous_method = request.get("REQUEST_METHOD")
    try:
        manager = site.acl_users.getUserById("qa_labmanager")
        newSecurityManager(request, manager.__of__(site.acl_users))
        request.set("REQUEST_METHOD", "POST")
        request.form.clear()
        request.form.update(dict(revision="1", hour="10", minute="0", window_minutes="15",
                                 horizon="30", max_attempts="3", day_0="1", cat_stock="1",
                                 reason="QA change", _authenticator=createToken()))
        view = queryMultiAdapter((site, request), name="trimeta-notification-config")
        require(isinstance(view, NotificationConfigView), "Configuration view missing")
        view()
        require(config["revision"] == 2 and config["config"]["hour"] == 10
                and not config["config"]["enabled"], "Configuration POST failed")
        view()
        require(config["revision"] == 2, "Stale configuration POST accepted")
        request.form.update(revision="2", route="real")
        view()
        require(config["revision"] == 2, "Real route accepted")
        analyst = site.acl_users.getUserById("qa_analyst")
        newSecurityManager(request, analyst.__of__(site.acl_users))
        for method in ("POST", "GET"):
            request.set("REQUEST_METHOD", method)
            try:
                view()
            except Unauthorized:
                pass
            else:
                raise AssertionError("Analyst accessed configuration")
    finally:
        newSecurityManager(None, admin.__of__(app.acl_users))
        request.form.clear()
        request.set("REQUEST_METHOD", previous_method)
        checkpoint.rollback()
    print("PASS configuration HTTP, role denial, stale revision and route protection")
    from senaite.trimeta.samplefields.browser.notification_config import preview
    from senaite.trimeta.samplefields.notification_storage import STORE as QUEUE_STORE
    import datetime
    previous_method = request.get("REQUEST_METHOD")
    try:
        newSecurityManager(request, manager.__of__(site.acl_users))
        request.set("REQUEST_METHOD", "GET")
        before = (config["revision"], IAnnotations(site)[QUEUE_STORE]["revision"],
                  audit_store["revision"], action_store["revision"])
        clock = datetime.datetime(2027,1,18,5,0)
        result = preview(site, request, config["config"], clock)
        require(result["total"] == 0 and not result["scheduled"], "Disabled preview planned alerts")
        active = dict(config["config"], enabled=True, hour=8, categories=("audit",))
        result = preview(site, request, active, clock)
        require(result["day"] == "2027-01-18" and result["total"] == 2
                and all(row["category"] == "audit" and row["state_code"] == "overdue"
                        for row in result["rows"]), "Incorrect projected audit alerts")
        require(before == (config["revision"], IAnnotations(site)[QUEUE_STORE]["revision"],
                           audit_store["revision"], action_store["revision"]),
                "Preview mutated persistent state")
        newSecurityManager(request, analyst.__of__(site.acl_users))
        try:
            preview(site, request, active, clock)
        except Unauthorized:
            pass
        else:
            raise AssertionError("Analyst accessed policy preview")
    finally:
        newSecurityManager(None, admin.__of__(app.acl_users))
        request.set("REQUEST_METHOD", previous_method)
    print("PASS configured preview, exact local slot, category restriction and no mutation")







    client = site.clients["client-1"]
    require(client.getId() == "client-1" and len(client.objectIds("AnalysisRequest")) == 2,
            "Unexpected sample fixture")
    # Independently reopen the original synthetic volume after restoration qualification.
    from senaite.trimeta.samplefields.browser.reagent_links import history_for
    from senaite.trimeta.samplefields.inventory import active_reagent_links
    persisted_stock = IAnnotations(site)[STORE]
    methanol = persisted_stock["items"]["QA-METH-001"]
    require(methanol["lot"] == "QA-METH-B" and methanol["balance"] == Decimal("2"),
            "Reagent stock readback mismatch")
    require((methanol["manufactured"], methanol["acquired"], methanol["expiry"]) ==
            ("2026-01-01", "2026-02-01", "2027-01-01"), "Stock dates readback mismatch")
    require(persisted_stock["items"]["PIP-001"]["acquired"] == "2026-03-01",
            "Equipment acquisition readback mismatch")
    links = history_for(client["QAT-0001"])
    require(len(links) == 3 and tuple(r["action"] for r in links) ==
            ("link", "link", "revoke"), "Reagent link history readback mismatch")
    require(links[0]["evidence"]["lot"] == "QA-METH-A" and
            links[1]["evidence"]["lot"] == "QA-METH-B" and
            links[2]["target"] == 1 and links[2]["reason"] == "Correction recette QA",
            "Historical reagent evidence changed")
    for entry in links[:2]:
        evidence = entry["evidence"]
        recorded = inv.reagent_evidence(persisted_stock["journal"][evidence["stock_revision"]])
        require(recorded == evidence and entry["actor"] == "qa_labmanager" and
                entry["used_on"] == "2026-12-15", "Reagent evidence does not match journal")
    require(len(active_reagent_links(links)) == 1 and
            active_reagent_links(links)[0]["evidence"]["lot"] == "QA-METH-B" and
            not history_for(client["QAT-0002"]), "Reagent sample scope readback mismatch")
    print("PASS persisted reagent associations and stock dates on original volume")
    baseline = []
    for sample_id, origin, result, count in (
            ("QAT-0001", "Recette CI A", "1.75", 2),
            ("QAT-0002", "Recette CI B", "2.50", 1)):
        sample = client[sample_id]
        analyses = resolve_sample_analyses(sample)
        require(len(analyses) == 1, "Unexpected scientific scope")
        analysis = analyses[0]
        uid = object_uid(analysis)
        worksheet = analysis.getWorksheet()
        require(sample.getField("Origin").get(sample) == origin, "Origin readback mismatch")
        stored = analysis.getField("Result").get(analysis)
        require(Decimal(str(stored).replace(",", ".")) == Decimal(result),
                "Stored result mismatch")
        require(worksheet is not None and worksheet.getId() == "WS-001"
                and api.get_workflow_status_of(worksheet) == "open"
                and api.get_workflow_status_of(analysis) == "assigned",
                "Import unexpectedly changed workflow or assignment")
        require(analysis.getAnalyst() == "qa_analyst", "Assignment changed")
        record = read_ledger(sample)
        current = protected_scientific_snapshot(sample)
        require(record["snapshot"][0] == current[0] and current[1] == (uid,)
                and record["snapshot"][2] == current[2], "Scientific fingerprint mismatch")
        require("qa_analyst" in (contributors_from_ledger(record, current[0]) or ()),
                "Scientific contributor missing")
        events = tuple(event for event in record["revisions"]
                       if event["actor_id"] == "qa_analyst" and event["reason"] == "data_change")
        require(len(events) == count, "Unexpected number of scientific writes")
        for event in events:
            require(any(item == uid and ("stored_result" in fields or "result" in fields)
                        for item, fields in event.get("changes", ())),
                    "Result change absent from revision evidence")
        require(current_approval(sample) is None and not record.get("technical_verifications"),
                "Draft import generated approval or verification")
        baseline.append((sample, record, api.get_workflow_status_of(sample)))
        print("PASS persisted result, scientific revision and assignment: " + sample_id)

    publisher = site.acl_users.getUserById("qa_publisher")
    require(publisher is not None, "Missing publisher")
    newSecurityManager(None, publisher.__of__(site.acl_users))
    for sample, record, state in baseline:
        guard = WorkflowGuard(sample, resolve_context)
        for action in ("prepublish", "publish", "republish"):
            require(not guard.guard(action), "Draft publication authorized")
        require(read_ledger(sample) == record and api.get_workflow_status_of(sample) == state,
                "Read-only guard altered sample")
    print("PASS draft publication denied for both persisted samples")

    # Exercise actual native transitions on the persisted first sample.
    # New optional field is readable on existing sample schema, with civil date validation.
    from senaite.trimeta.samplefields.qualitydata.chronology import sample_error
    from DateTime import DateTime
    for sample, _, _ in baseline:
        field = sample.getField("ExtractionEndDate")
        require(field is not None and not field.required,
                "New extraction end date not optional")
        require(sample_error(sample) is None, "Persisted extraction chronology invalid")
        from senaite.trimeta.samplefields.qualitydata.chronology import civil
        if sample.getId() == "QAT-0001":
            require(str(civil(field.get(sample))) == "2026-12-16", "Imported extraction end missing")
        else:
            require(not field.get(sample), "Rejected row acquired extraction end")
        require(sample_error(sample, {"ExtractionDate": None, "ExtractionEndDate": DateTime("2026/12/17")}) is not None,
                "Extraction end accepted without start")
        require(sample_error(sample, {"ExtractionDate": DateTime("2026/12/17"),
                                      "ExtractionEndDate": DateTime("2026/12/16")}) is not None,
                "Extraction end before start accepted")
        require(sample_error(sample, {"ExtractionDate": DateTime("2026/12/17"),
                                      "ExtractionEndDate": DateTime("2026/12/17")}) is None,
                "Same-day extraction rejected")
    print("PASS optional extraction end field and native civil chronology")

    # The second sample stays a draft. All mutations below are aborted.
    import json
    from AccessControl import Unauthorized, getSecurityManager
    from zExceptions import Forbidden
    from plone.protect import createToken
    from zope.component import queryMultiAdapter
    from senaite.trimeta.samplefields.browser.final_approval import approval_form
    from senaite.trimeta.samplefields.security.http import ScientificListingMixin

    sample, original, state = baseline[0]
    other, other_record, other_state = baseline[1]
    analysis = resolve_sample_analyses(sample)[0]
    worksheet = analysis.getWorksheet()
    uid = api.get_uid(analysis)

    def login(role):
        user = site.acl_users.getUserById("qa_" + role.lower())
        require(user is not None, "Missing synthetic actor")
        newSecurityManager(request, user.__of__(site.acl_users))
        active = getSecurityManager().getUser()
        roles = active.getRolesInContext(sample)
        require(active.getId() == user.getId() and role in roles
                and "Manager" not in roles and "Site Administrator" not in roles,
                "Unexpected effective identity")
        return active.getId()

    def prepare(method="POST", token=None):
        request.form.clear()
        request.other.pop("_authenticator", None)
        request.other.pop("HTTP_X_CSRF_TOKEN", None)
        request.environ.pop("HTTP_X_CSRF_TOKEN", None)
        request.environ["REQUEST_METHOD"] = method
        request.set("REQUEST_METHOD", method)
        request.environ["CONTENT_TYPE"] = "application/json"
        request.response.setStatus(200)
        if token is not None:
            request.environ["HTTP_X_CSRF_TOKEN"] = token
            request.form["_authenticator"] = token

    def transition(action, role):
        login(role)
        prepare(token=createToken())
        request.set("BODY", json.dumps({"uids": [uid], "transition": action,
                                        "chained_uids": [uid]}))
        view = queryMultiAdapter((worksheet, request), name="analyses_classic_view")
        require(isinstance(view, ScientificListingMixin), "Native scientific listing missing")
        view.publishTraverse(request, "do_action_for")
        response = json.loads(view())
        require(response.get("errors") == {}, "Native transition returned errors")

    def capture():
        return (read_ledger(sample), api.get_workflow_status_of(sample),
                api.get_workflow_status_of(analysis), analysis.getResult(),
                protected_scientific_snapshot(sample))

    def foreign_unchanged():
        require(read_ledger(other) == other_record
                and api.get_workflow_status_of(other) == other_state
                and api.get_workflow_status_of(resolve_sample_analyses(other)[0]) == "assigned",
                "Unrelated draft modified")

    def deny(callback):
        before = capture()
        try:
            callback()
        except (Unauthorized, Forbidden):
            pass
        else:
            raise AssertionError("Unauthorized operation accepted")
        require(capture() == before, "Denied operation modified scientific evidence")
        foreign_unchanged()

    # Reagent traceability must not acquire or lose associations through an
    # unauthorized POST, including after an actual native verification.
    from copy import deepcopy
    from senaite.trimeta.samplefields.browser.reagent_links import (
        ReagentLinksView, visible as reagent_visible, editable as reagent_editable)
    reagent_history = deepcopy(history_for(sample))
    reagent_stock_revision = persisted_stock["revision"]
    reagent_stock_number = reagent_history[1]["evidence"]["stock_revision"]

    def reagent_unchanged():
        require(history_for(sample) == reagent_history and not history_for(other),
                "Denied reagent request altered sample history")
        require(persisted_stock["revision"] == reagent_stock_revision,
                "Denied reagent request altered stock journal")

    def reagent_proof():
        view = ReagentLinksView(sample, request)
        view.history = history_for(sample)
        view.store = persisted_stock
        return createToken(extra=view.signature())

    def reagent_request(operation, token, proof):
        prepare(token=token)
        request.form.update(operation=operation,
                            proof=proof,
                            number=str(reagent_stock_number if operation == "link" else 2),
                            used_on="2026-12-15",
                            reason="QA forbidden correction")
        view = queryMultiAdapter((sample, request), name="trimeta-reagent-links")
        require(isinstance(view, ReagentLinksView), "Reagent traceability view missing")
        return view()

    login("LabManager")
    require(reagent_visible(sample) and reagent_editable(sample),
            "Lab manager cannot edit eligible draft reagent history")
    draft_proof = reagent_proof()
    deny(lambda: reagent_request("revoke", None, draft_proof))
    reagent_unchanged()
    for role in ("Verifier", "Publisher", "Client"):
        login(role)
        require(not reagent_visible(sample), "Excluded role can read reagent history")
        # Valid session CSRF for each user, with a forged/cross-user proof.
        for operation in ("link", "revoke"):
            deny(lambda: reagent_request(operation, createToken(), draft_proof))
            reagent_unchanged()
    print("PASS reagent POST: missing CSRF and excluded roles refused without mutation")

    transition("submit", "Analyst")
    require(api.get_workflow_status_of(analysis) == "to_be_verified",
            "Native submission did not transition")
    require(read_ledger(sample)["snapshot"] == original["snapshot"],
            "Submission changed scientific revision")
    login("Analyst")
    require(not WorkflowGuard(analysis, resolve_context).guard("verify"),
            "Contributor allowed to verify own measurement")
    require(approval_form(sample) is None, "Contributor allowed to approve")
    foreign_unchanged()

    transition("verify", "Verifier")
    require(api.get_workflow_status_of(analysis) == "verified"
            and api.get_workflow_status_of(sample) == "verified", "Native verification failed")
    verified = read_ledger(sample)
    require(verified["snapshot"] == original["snapshot"]
            and protected_scientific_snapshot(sample)[2] == original["snapshot"][2],
            "Verification modified measurement or fingerprint")
    events = verified.get("technical_verifications", ())
    require(len(events) == 1 and events[0]["actor_id"] == "qa_verifier"
            and events[0]["analysis_uid"] == uid and events[0]["snapshot"] == original["snapshot"],
            "Verification evidence mismatch")
    foreign_unchanged()
    print("PASS native submission and independent technical verification")

    login("LabManager")
    require(reagent_visible(sample) and not reagent_editable(sample),
            "Verified reagent history must remain readable but locked")
    # Both a previously valid form and a newly signed proof must be denied.
    for proof in (draft_proof, reagent_proof()):
        for operation in ("link", "revoke"):
            deny(lambda: reagent_request(operation, createToken(), proof))
            reagent_unchanged()
    print("PASS reagent POST: verified sample locked even for lab manager")

    login("Publisher")
    deny(lambda: site.portal_workflow.doActionFor(sample, "publish"))
    login("Verifier")
    require(approval_form(sample) is None, "Verifier can approve")
    login("LabManager")
    order_field = sample.getField("ClientOrderNumber")
    require(order_field.get(sample) == "QA-PO-001", "Native order readback mismatch")
    decision = approval_form(sample)
    require(decision is not None, "Independent lab manager cannot approve")
    require(decision["fingerprint"] == original["snapshot"][2], "Approval form fingerprint mismatch")

    def approval_request(method="POST", token=None, revision=None):
        prepare(method, token)
        for key in ("uid", "revision", "fingerprint", "coa_metadata"):
            request.form[key] = decision[key]
        if revision is not None:
            request.form["revision"] = revision
        view = queryMultiAdapter((sample, request), name="trimeta-final-approval")
        require(view is not None, "Approval view missing")
        return view()

    login("Verifier")
    deny(lambda: approval_request(token=createToken()))
    login("LabManager")
    deny(lambda: approval_request(method="GET", token=createToken()))
    deny(lambda: approval_request())
    deny(lambda: approval_request(token=decision["token"], revision="0"))
    require(current_approval(sample) is None, "Denied approval persisted")
    point = transaction.savepoint(optimistic=True)
    try:
        sample.getField("Designation").set(sample, "QA changed before approval")
        deny(lambda: approval_request(token=decision["token"]))
        require(current_approval(sample) is None, "Stale metadata approval accepted")
    finally:
        point.rollback()
    approval_request(token=decision["token"])
    approved = current_approval(sample)
    require(approved.get("coa_metadata_schema") == "trimeta-coa-metadata-v4",
            "Unexpected order metadata schema")
    require(approved.get("coa_metadata_digest") == decision["coa_metadata"],
            "COA metadata not bound to approval")
    require(approved and approved["actor_id"] == "qa_labmanager"
            and approved["snapshot"] == original["snapshot"]
            and approved["technical_verifiers"] == ("qa_verifier",)
            and "qa_analyst" in approved["contributors"],
            "Final approval evidence mismatch")
    require(api.get_workflow_status_of(sample) == "verified", "Approval published the sample")
    deny(lambda: approval_request(token=decision["token"]))
    print("PASS version-bound independent final approval, CSRF and stale request denial")
    require(reagent_visible(sample) and not reagent_editable(sample),
            "Approved reagent history is not read-only")
    for operation in ("link", "revoke"):
        deny(lambda: reagent_request(operation, createToken(), reagent_proof()))
        reagent_unchanged()
    print("PASS reagent POST: final approval preserves immutable associations")

    # Even a matching digest with a superseded schema requires review.
    from senaite.trimeta.samplefields.security.ledger import ATTRIBUTE
    from senaite.trimeta.samplefields.coa.metadata import require_approved_metadata
    point = transaction.savepoint(optimistic=True)
    try:
        record = read_ledger(sample)
        old = dict(record["approvals"][-1], coa_metadata_schema="trimeta-coa-metadata-v3")
        record["approvals"] = record["approvals"][:-1] + (old,)
        setattr(sample, ATTRIBUTE, record)
        deny(lambda: require_approved_metadata(sample))
        require(approval_form(sample)["review"], "v3 review unavailable")
    finally:
        point.rollback()

    # Simulate a legacy approval only in an aborted savepoint.
    point = transaction.savepoint(optimistic=True)
    try:
        record = read_ledger(sample)
        old = dict(record["approvals"][-1])
        old.pop("coa_metadata_schema")
        old.pop("coa_metadata_digest")
        record["approvals"] = record["approvals"][:-1] + (old,)
        setattr(sample, ATTRIBUTE, record)
        login("LabManager")
        renewal = approval_form(sample)
        require(renewal and renewal["review"], "Legacy review unavailable")

        def review_request(reason="QA documented metadata review", token=True, previous=None):
            prepare(token=createToken() if token else None)
            for key in ("uid", "revision", "fingerprint", "coa_metadata", "previous_approval"):
                request.form[key] = renewal[key]
            if previous is not None:
                request.form["previous_approval"] = previous
            request.form.update(decision="metadata_review", reason=reason)
            return queryMultiAdapter((sample, request), name="trimeta-final-approval")()

        login("Verifier")
        deny(review_request)
        login("LabManager")
        deny(lambda: review_request(token=False))
        deny(lambda: review_request(reason=""))
        deny(lambda: review_request(previous="0"*64))
        review_request()
        latest = current_approval(sample)
        history = read_ledger(sample)["approvals"]
        require(history[:-1] == record["approvals"] and latest["decision"] == "coa_metadata_review"
                and latest["snapshot"] == old["snapshot"] and latest["actor_id"] == "qa_labmanager"
                and latest["previous_approval_digest"] == renewal["previous_approval"]
                and require_approved_metadata(sample) == latest["coa_metadata_digest"],
                "Legacy review evidence mismatch")
        deny(review_request)
    finally:
        point.rollback()
    require(current_approval(sample) == approved, "Legacy simulation changed approval")
    print("PASS legacy metadata review, append-only evidence, independence and replay denial")
    from senaite.trimeta.samplefields.tests.test_coa_metadata_concurrency import test_suite as metadata_concurrency_suite
    result = unittest.TextTestRunner(verbosity=2).run(metadata_concurrency_suite())
    require(result.wasSuccessful(), "Metadata concurrency qualification failed")
    print("PASS concurrent metadata decisions, exactly one committed approval")

    from senaite.trimeta.samplefields.tests.test_evidence_concurrency import test_suite as evidence_suite
    result = unittest.TextTestRunner(verbosity=2).run(evidence_suite())
    require(result.wasSuccessful(), "Lot and V5 concurrency qualification failed")
    print("PASS concurrent stock revisions, duplicate associations and competing V5")

    # Real PDF generation and storage, never SMTP or a production database.
    import hashlib
    from senaite.impress.interfaces import IPdfReportStorage
    from senaite.trimeta.samplefields.coa.preview import InternalPreview, require_internal_preview
    from senaite.trimeta.samplefields.coa.storage import TEMPLATES, require_current_attachment
    from senaite.trimeta.samplefields.coa.download import readable_report_pdf
    from senaite.trimeta.samplefields.coa.filename import get_report_filename
    from senaite.trimeta.samplefields.coa.pdf import get_pdf

    def denied_report(callback):
        try:
            callback()
        except (Unauthorized, Forbidden):
            return
        raise AssertionError("Forbidden report operation accepted")

    def report_ids(obj):
        return sorted(obj.objectIds("ARReport"))

    def save_pdf(filename, binary, source_sample):
        require(binary.startswith(b"%PDF-"), "Missing PDF signature")
        import re
        objects = [obj.split(b"stream", 1)[0] for obj in binary.split(b"endobj")
                   if re.search(br"/Subtype\s*/Image\b", obj.split(b"stream", 1)[0])]
        require(any(re.search(br"/Width\s+137\b", obj) and re.search(br"/Height\s+37\b", obj)
                    for obj in objects), "Missing department signature raster in " + filename)
        print("PASS embedded manager signature", filename)
        dest = "/evidence/" + filename
        with open(dest, "wb") as stream:
            stream.write(binary)
        os.chmod(dest, 0o644)
        # Independent expected value for the image decoder; not uploaded.
        with open(dest + ".url", "wb") as stream:
            stream.write(source_sample.absolute_url().encode("utf-8"))
        # The isolated container uses umask 077 and a different UID from CI.
        # As for the synthetic PDF, permit the host decoder to read the fixture.
        os.chmod(dest + ".url", 0o644)

    before = report_ids(other)
    login("Client")
    denied_report(lambda: require_internal_preview(other))
    login("LabManager")
    prepare("GET")
    require_internal_preview(other)
    for lang, template in zip(("fr", "en"), TEMPLATES):
        view = InternalPreview(other, request)
        wrappers = view.generate_reports_for(
            [api.get_uid(other)], template=template, report_options={"provisional": True})
        require(len(wrappers) == 1 and wrappers[0].get_uids() == [api.get_uid(other)],
                "Unexpected preview scope")
        save_pdf("draft-" + lang + ".pdf", wrappers[0].pdf, other)
    require(report_ids(other) == before, "Preview created a stored report")
    foreign_unchanged()

    login("Publisher")
    prepare(token=createToken())
    adapter = queryMultiAdapter((sample, request), IPdfReportStorage)
    require(adapter is not None, "Final PDF storage adapter missing")
    forged = b"%PDF-1.4 untrusted client content"
    denied_report(lambda: adapter.store(forged, "untrusted", [api.get_uid(other)],
                                       metadata={"template": TEMPLATES[0]}))
    denied_report(lambda: adapter.store(forged, "untrusted", [api.get_uid(sample)],
                                       metadata={"template": "unsupported"}))
    require(report_ids(other) == before, "Denied draft storage created a report")
    foreign_unchanged()

    point = transaction.savepoint(optimistic=True)
    try:
        sample.getField("Designation").set(sample, "QA changed after approval")
        denied_report(lambda: adapter.store(forged, "untrusted", [api.get_uid(sample)],
                                             metadata={"template": TEMPLATES[0]}))
    finally:
        point.rollback()
    reports = []
    from senaite.trimeta.samplefields.coa.publication import generation_label
    initial_reports = report_ids(sample)
    for lang, template in zip(("fr", "en"), TEMPLATES):
        generated = adapter.store(forged, "untrusted", [api.get_uid(sample)],
                                  metadata={"template": template})
        require(len(generated) == 1, "Unexpected number of reports")
        report = generated[0]
        binary = get_pdf(report).data
        require(binary != forged and binary.startswith(b"%PDF-"), "Client PDF accepted")
        require(generation_label(report) == lang.upper() + "-1", "Initial generation mismatch")
        proof = report._trimeta_final_evidence
        require(proof == (approved["snapshot"], hashlib.sha256(binary).hexdigest()),
                "Final PDF evidence mismatch")
        require(require_current_attachment(report)[2] == proof, "Attachment evidence mismatch")
        require(get_report_filename(report) == "RECETTE-001.pdf", "Unexpected report filename")
        save_pdf("final-" + lang + ".pdf", binary, sample)
        point = transaction.savepoint(optimistic=True)
        try:
            report._trimeta_final_evidence = (proof[0], "0" * 64)
            denied_report(lambda: require_current_attachment(report))
        finally:
            point.rollback()
        require(require_current_attachment(report)[2] == proof, "Evidence rollback failed")
        reports.append(report)
    require(len(report_ids(sample)) == len(initial_reports) + 2, "Stored report count mismatch")
    require(current_approval(sample) == approved, "Report generation changed approval")
    point = transaction.savepoint(optimistic=True)
    try:
        sample.getField("Designation").set(sample, "QA changed before sending")
        denied_report(lambda: require_current_attachment(reports[0]))
    finally:
        point.rollback()
    require(require_current_attachment(reports[0])[2] == reports[0]._trimeta_final_evidence,
            "Metadata rollback did not restore attachment")
    print("PASS approved COA metadata drift denied before generation and sending")
    # A change in an independently stored reference must also invalidate
    # the metadata binding while preserving the scientific graph.
    from senaite.trimeta.samplefields.coa.metadata import metadata_digest
    client_code = sample.getField("ClientAssignedSampleCode")
    require(client_code.get(sample) == "CLI-0007" and sample.getClientSampleID() == "LOT-FICTIF-1",
            "Client sample code confused with lot")
    for replacement in ("CLI-OTHER", ""):
        point = transaction.savepoint(optimistic=True)
        try:
            client_code.set(sample, replacement)
            require(metadata_digest(sample) != approved["coa_metadata_digest"],
                    "Client code change not detected")
            require(protected_scientific_snapshot(sample)[2] == approved["snapshot"][2],
                    "Client code changed scientific graph")
            denied_report(lambda: require_current_attachment(reports[0]))
            denied_report(lambda: adapter.store(forged, "untrusted", [api.get_uid(sample)],
                                                 metadata={"template": TEMPLATES[0]}))
        finally:
            point.rollback()
        require(metadata_digest(sample) == approved["coa_metadata_digest"],
                "Client code rollback failed")
    print("PASS separate client code, lot, approval and rollback")
    point = transaction.savepoint(optimistic=True)
    try:
        order_field.set(sample, "QA-PO-002")
        require(metadata_digest(sample) != approved["coa_metadata_digest"],
                "Order change not detected")
        require(protected_scientific_snapshot(sample)[2] == approved["snapshot"][2],
                "Order changed scientific graph")
        denied_report(lambda: require_current_attachment(reports[0]))
        denied_report(lambda: adapter.store(forged, "untrusted", [api.get_uid(sample)],
                                             metadata={"template": TEMPLATES[0]}))
    finally:
        point.rollback()
    require(metadata_digest(sample) == approved["coa_metadata_digest"],
            "Order rollback did not restore digest")
    print("PASS order drift denies generation and attachment, v3 requires review")
    point = transaction.savepoint(optimistic=True)
    try:
        owner = sample.getClient()
        name_field = owner.getField("Name")
        require(name_field is not None, "Native client name missing")
        name_field.set(owner, "QA changed client name")
        require(metadata_digest(sample) != approved["coa_metadata_digest"],
                "Client metadata change not detected")
        require(protected_scientific_snapshot(sample)[2] == approved["snapshot"][2],
                "Client name changed scientific graph")
        denied_report(lambda: require_current_attachment(reports[0]))
        denied_report(lambda: adapter.store(forged, "untrusted", [api.get_uid(sample)],
                                             metadata={"template": TEMPLATES[0]}))
    finally:
        point.rollback()
    require(metadata_digest(sample) == approved["coa_metadata_digest"],
            "Reference rollback did not restore digest")
    print("PASS indirect client reference drift denied without scientific graph change")
    from senaite.trimeta.samplefields.coa.metadata import signature_digest
    import base64
    point = transaction.savepoint(optimistic=True)
    try:
        signatory = sample.getField("FinalValidator").get(sample)
        require(signatory is not None, "Synthetic signatory missing")
        original_signature = signature_digest(signatory)
        require(original_signature is not None, "Synthetic signature missing")
        changed = base64.b64decode("R0lGODlhAQABAIAAAP8AAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")
        signatory.getField("Signature").set(signatory, changed)
        require(signature_digest(signatory) != original_signature,
                "Signature bytes did not change")
        require(metadata_digest(sample) != approved["coa_metadata_digest"],
                "Signature change not detected")
        require(protected_scientific_snapshot(sample)[2] == approved["snapshot"][2],
                "Signature changed scientific graph")
        denied_report(lambda: require_current_attachment(reports[0]))
        denied_report(lambda: adapter.store(forged, "untrusted", [api.get_uid(sample)],
                                             metadata={"template": TEMPLATES[0]}))
    finally:
        point.rollback()
    require(signature_digest(signatory) == original_signature
            and metadata_digest(sample) == approved["coa_metadata_digest"],
            "Signature rollback did not restore approval binding")
    print("PASS synthetic signature drift denied without scientific graph change")
    departments = sample.getDepartments()
    require(len(departments) == 1, "Synthetic department not resolved")
    department = departments[0]
    manager = department.getManager()
    require(manager is not None and api.get_uid(manager) != api.get_uid(signatory),
            "Distinct department manager missing")
    original_manager_signature = signature_digest(manager)
    require(original_manager_signature is not None, "Department signature missing")
    point = transaction.savepoint(optimistic=True)
    try:
        manager.getField("Signature").set(manager, changed)
        require(signature_digest(manager) != original_manager_signature
                and metadata_digest(sample) != approved["coa_metadata_digest"],
                "Department signature drift not detected")
        denied_report(lambda: require_current_attachment(reports[0]))
        denied_report(lambda: adapter.store(forged, "untrusted", [api.get_uid(sample)],
                                             metadata={"template": TEMPLATES[0]}))
    finally:
        point.rollback()
    require(signature_digest(manager) == original_manager_signature
            and metadata_digest(sample) == approved["coa_metadata_digest"],
            "Department signature rollback failed")
    point = transaction.savepoint(optimistic=True)
    try:
        department.setManager(api.get_uid(signatory))
        require(metadata_digest(sample) != approved["coa_metadata_digest"],
                "Department manager substitution not detected")
        denied_report(lambda: require_current_attachment(reports[0]))
    finally:
        point.rollback()
    require(metadata_digest(sample) == approved["coa_metadata_digest"],
            "Department manager rollback failed")
    print("PASS department manager signature and reference substitution denied")
    login("Client")
    for report in reports:
        denied_report(lambda: readable_report_pdf(report))
    login("LabManager")
    for report in reports:
        require(readable_report_pdf(report).data == get_pdf(report).data,
                "Internal report readback mismatch")
    foreign_unchanged()
    print("PASS real bilingual PDFs, draft separation, server regeneration, digest and client denial")

    # Exercise the native email publication preparation, without SMTP.
    from senaite.trimeta.samplefields.coa.email import TrimetaEmailView
    login("Publisher")

    def email_view(selected, method="POST", csrf=True):
        # The offline runner reuses HTTPRequest across simulated requests.
        # Reset only the request-local view memoization, as a new HTTP request does.
        from zope.annotation.interfaces import IAnnotations
        from plone.memoize.view import ViewMemo
        IAnnotations(request, {}).pop(ViewMemo.key, None)
        prepare(method=method, token=createToken() if csrf else None)
        request.form["uids"] = [api.get_uid(report) for report in selected]
        view = queryMultiAdapter((sample, request), name="email")
        require(isinstance(view, TrimetaEmailView), "Incorrect email publication view")
        require([api.get_uid(report) for report in view.reports] ==
                [api.get_uid(report) for report in selected], "Unexpected report selection")
        return view

    deny(lambda: email_view(reports, method="GET").publish_samples())
    deny(lambda: email_view(reports, csrf=False).publish_samples())
    deny(lambda: email_view([]).publish_samples())
    deny(lambda: email_view([other]).publish_samples())
    require(all(not getattr(report, "_trimeta_published_evidence", None)
                for report in reports), "Denied request released a PDF")
    print("PASS email publication rejects GET, missing CSRF, empty and invalid selections")

    # Real MIME construction must preserve both stored binaries and unique filenames.
    mail = email_view(reports)
    attachments = mail.email_attachments
    require(len(attachments) == 2, "Missing MIME attachments")
    require([part.get_filename() for part in attachments] ==
            ["RECETTE-001.pdf", "RECETTE-001-2.pdf"], "MIME filename collision")
    require([part.get_payload(decode=True) for part in attachments] ==
            [get_pdf(report).data for report in reports], "MIME payload differs from stored PDF")
    require(all(part.get_content_type() == "application/pdf" for part in attachments),
            "Incorrect MIME type")
    point = transaction.savepoint(optimistic=True)
    try:
        proof = reports[1]._trimeta_final_evidence
        reports[1]._trimeta_final_evidence = (proof[0], "0" * 64)
        deny(lambda: email_view(reports).publish_samples())
        require(all(not getattr(report, "_trimeta_published_evidence", None)
                    for report in reports), "Invalid batch released a report")
    finally:
        point.rollback()
    print("PASS MIME filenames and bytes, tampered batch refused before publication")

    login("Publisher")
    for action in ("publish", "republish"):
        require(WorkflowGuard(sample, resolve_context).guard(action),
                "Approved revision not publishable")
        point = transaction.savepoint(optimistic=True)
        try:
            # Deliberate scientific drift only in the disposable transaction.
            analysis.getField("Result").set(analysis, "99.7")
            require(not WorkflowGuard(sample, resolve_context).guard(action),
                    "Changed fingerprint still publishable")
            deny(lambda: site.portal_workflow.doActionFor(sample, action))
        finally:
            point.rollback()
        require(protected_scientific_snapshot(sample)[2] == original["snapshot"][2],
                "Synthetic drift rollback failed")
        if action == "publish":
            # This is a real commit on the disposable CI volume, after all guards.
            # The second PDF is deliberately NOT selected for publication.
            email_view([reports[0]]).publish_samples()
        else:
            site.portal_workflow.doActionFor(sample, action)
        require(api.get_workflow_status_of(sample) == "published"
                and current_approval(sample) == approved
                and protected_scientific_snapshot(sample)[2] == original["snapshot"][2],
                "Native publication altered approved evidence")
        foreign_unchanged()
        print("PASS native " + action + " and denial of scientific drift")
    print("PASS complete scientific role separation")

    login("Publisher")
    released, withheld = reports
    proof = require_current_attachment(released)
    require(released._trimeta_published_evidence == proof,
            "Selected report lacks publication evidence")
    require(not getattr(withheld, "_trimeta_published_evidence", None),
            "Unselected report released")
    archived = get_pdf(released).data
    login("Client")
    owner = api.get_current_client()
    require(owner is not None, "Native current client not resolved")
    require(api.get_uid(owner) == api.get_uid(client), "Wrong native current client")
    require(getSecurityManager().checkPermission("View", sample),
            "Native sample View denied to owner")
    require(getSecurityManager().checkPermission("View", released),
            "Native report View denied to owner")
    require(readable_report_pdf(released).data == archived,
            "Client cannot read the exact published PDF")
    denied_report(lambda: readable_report_pdf(withheld))

    # Historical PDF access is separate from authorization to send it again.
    login("Publisher")
    point = transaction.savepoint(optimistic=True)
    try:
        analysis.getField("Result").set(analysis, "99.7")
        denied_report(lambda: require_current_attachment(released))
        login("Client")
        require(readable_report_pdf(released).data == archived,
                "Historical published bytes changed")
        denied_report(lambda: readable_report_pdf(withheld))
    finally:
        login("Publisher")
        point.rollback()
    require(require_current_attachment(released) == proof,
            "Scientific rollback did not restore attachment eligibility")

    point = transaction.savepoint(optimistic=True)
    try:
        released._trimeta_published_evidence = (proof[0], "wrong-client", proof[2])
        login("Client")
        denied_report(lambda: readable_report_pdf(released))
    finally:
        login("Publisher")
        point.rollback()
    login("Client")
    require(readable_report_pdf(released).data == archived, "Historical readback changed")
    foreign_unchanged()
    print("PASS selected report release, historical PDF readback and tampered evidence denial")

    # Generate a fresh server-side report AFTER publication, without changing
    # the sample's native permissions or releasing any unselected report.
    login("Publisher")
    before_ids = report_ids(sample)
    parent_permission = getSecurityManager().checkPermission("Add portal content", sample)
    require(not parent_permission, "Fixture no longer exercises published add restriction")

    def reissue(context, method="POST", csrf=True, language_index=0):
        prepare(method=method, token=createToken() if csrf else None)
        current = queryMultiAdapter((context, request), IPdfReportStorage)
        return current.store(forged, "untrusted", [api.get_uid(sample)],
                             metadata={"template": TEMPLATES[language_index]})

    denied_report(lambda: reissue(sample, method="GET"))
    denied_report(lambda: reissue(sample, csrf=False))
    denied_report(lambda: reissue(other))
    login("Verifier")
    denied_report(lambda: reissue(sample))
    login("Publisher")
    require(report_ids(sample) == before_ids, "Denied reissue created report")
    point = transaction.savepoint(optimistic=True)
    try:
        analysis.getField("Result").set(analysis, "99.7")
        denied_report(lambda: reissue(sample))
        require(report_ids(sample) == before_ids, "Scientific drift created report")
    finally:
        point.rollback()
    generated = reissue(sample)
    require(len(generated) == 1, "Wrong reissue count")
    reissued = generated[0]
    require(generation_label(reissued) == "FR-2" and generation_label(released) == "FR-1",
            "Denied attempts consumed a generation or changed history")
    require(reissued.getId().startswith("arreport-reissue-")
            and len(report_ids(sample)) == len(before_ids)+1,
            "Reissued report not stored with independent ID")
    require(not getSecurityManager().checkPermission("Add portal content", sample)
            and api.get_workflow_status_of(sample) == "published"
            and current_approval(sample) == approved,
            "Reissue changed permissions or scientific state")
    reissued_binary = get_pdf(reissued).data
    require(reissued_binary.startswith(b"%PDF-") and reissued_binary != forged
            and require_current_attachment(reissued)[2] ==
                (approved["snapshot"], hashlib.sha256(reissued_binary).hexdigest()),
            "Reissued evidence mismatch")
    login("Client")
    denied_report(lambda: readable_report_pdf(reissued))
    require(readable_report_pdf(released).data == archived, "Archived PDF changed")
    login("Publisher")
    email_view([reissued]).publish_samples()
    login("Client")
    require(readable_report_pdf(reissued).data == reissued_binary
            and readable_report_pdf(released).data == archived,
            "Reissued or original PDF unavailable after selected publication")
    denied_report(lambda: readable_report_pdf(withheld))
    foreign_unchanged()
    print("PASS published COA reissue, native permission unchanged, selected release and archived PDF intact")

    # Published metadata correction is exercised without committing any
    # new report or sending mail. Old released bytes must remain readable.
    login("LabManager")
    point = transaction.savepoint(optimistic=True)
    try:
        original_order = order_field.get(sample)
        order_field.set(sample, "QA-PO-003")
        renewal = approval_form(sample)
        require(renewal and renewal["review"], "Published metadata review unavailable")
        previous_history = read_ledger(sample)["approvals"]
        previous_ids = report_ids(sample)
        login("Publisher")
        denied_report(lambda: require_current_attachment(released))
        denied_report(lambda: reissue(sample))
        login("Client")
        require(readable_report_pdf(released).data == archived,
                "Historical PDF lost after metadata drift")
        login("LabManager")
        review_request(reason="QA published correction")
        latest = current_approval(sample)
        require(read_ledger(sample)["approvals"][:-1] == previous_history
                and latest["snapshot"] == approved["snapshot"]
                and api.get_workflow_status_of(sample) == "published"
                and report_ids(sample) == previous_ids,
                "Published metadata review changed history or workflow")
        login("Publisher")
        denied_report(lambda: require_current_attachment(released))
        new_reports = reissue(sample)
        require(len(new_reports) == 1 and len(report_ids(sample)) == len(previous_ids)+1,
                "Corrected metadata report missing")
        require(require_current_attachment(new_reports[0])[2][0] == approved["snapshot"],
                "Corrected COA scientific evidence changed")
        login("Client")
        denied_report(lambda: readable_report_pdf(new_reports[0]))
        require(readable_report_pdf(released).data == archived,
                "Old published bytes changed after renewed approval")

        # A -> B -> A: equal metadata is not equal approval evidence.
        login("LabManager")
        order_field.set(sample, original_order)
        renewal = approval_form(sample)
        require(renewal and renewal["review"], "Return to original metadata not reviewable")
        require(renewal["coa_metadata"] == approved["coa_metadata_digest"],
                "Fixture did not restore original metadata values")
        review_request(reason="QA review after restoring original values")
        restored_approval = current_approval(sample)
        require(restored_approval["coa_metadata_digest"] == approved["coa_metadata_digest"]
                and restored_approval != approved,
                "Distinct approval required for identical metadata")
        login("Publisher")
        denied_report(lambda: require_current_attachment(released))
        denied_report(lambda: require_current_attachment(reissued))
        denied_report(lambda: require_current_attachment(new_reports[0]))
        latest_reports = reissue(sample)
        require(len(latest_reports) == 1, "Missing current-decision report")
        require_current_attachment(latest_reports[0])
        require(generation_label(new_reports[0]) == "FR-3"
                and generation_label(latest_reports[0]) == "FR-4", "Reissue numbering mismatch")
        fifth = reissue(sample)[0]
        require(generation_label(fifth) == "FR-5", "Missing V5")
        fifth_bytes = get_pdf(fifth).data
        at_limit = report_ids(sample)
        denied_report(lambda: reissue(sample))
        denied_report(lambda: reissue(sample, language_index=1))
        require(sample._trimeta_generations["en"] == 1, "Cross-language limit bypass")
        require(report_ids(sample) == at_limit and get_pdf(fifth).data == fifth_bytes
                and sample._trimeta_generations["fr"] == 5, "V5 changed after refused V6")
        print("PASS V5 preserved and V6 denied across FR and EN")
        login("Client")
        require(readable_report_pdf(released).data == archived,
                "Historical PDF lost after A-B-A review")
        print("PASS identical metadata values cannot reactivate a superseded COA decision")
    finally:
        login("Publisher")
        point.rollback()
    require(current_approval(sample) == approved and report_ids(sample) == previous_ids,
            "Published review rollback incomplete")
    require(sample._trimeta_generations == {"fr": 2, "en": 1}, "Generation rollback failed")
    print("PASS published metadata review, old attachment refused and archived bytes preserved")

    # Separate client and mixed-role actors, created only in the isolated fixture.
    from senaite.trimeta.samplefields.tests import utils
    from senaite.trimeta.samplefields.security.native import read_native_facts
    from senaite.trimeta.samplefields.security.permissions import PUBLISH_COA

    def login_id(actor_id):
        user = site.acl_users.getUserById(actor_id)
        require(user is not None, "Missing synthetic isolation actor")
        newSecurityManager(request, user.__of__(site.acl_users))
        require(getSecurityManager().getUser().getId() == actor_id,
                "Unexpected synthetic isolation identity")

    def add_actor(actor_id, roles):
        require(site.acl_users.getUserById(actor_id) is None,
                "Synthetic isolation identity already exists")
        site.portal_membership.addMember(
            actor_id, os.urandom(24).encode("hex"), roles, [])
        require(site.acl_users.getUserById(actor_id) is not None,
                "Synthetic isolation actor not created")

    newSecurityManager(request, admin.__of__(app.acl_users))
    point = transaction.savepoint(optimistic=True)
    try:
        second_client = utils.create_client(site, "RECETTE - Second client fictif", "QADEMO2")
        foreign_uid = api.get_uid(second_client)
        require(foreign_uid != api.get_uid(client), "Second client not distinct")
        add_actor("qa_foreign_client", ["Client"])
        second_contact = utils.create_contact(second_client, "Contact", "Second")
        require(second_contact.setUser("qa_foreign_client"),
                "Native foreign client linkage failed")
        second_contact.reindexObject()
        second_client.reindexObjectSecurity()

        add_actor("qa_mixed_client_publisher", ["Client", "Publisher"])
        mixed_contact = utils.create_contact(second_client, "Contact", "Mixte")
        require(mixed_contact.setUser("qa_mixed_client_publisher"),
                "Native mixed client linkage failed")
        mixed_contact.reindexObject()
        second_client.reindexObjectSecurity()
        add_actor("qa_mixed_manager_publisher", ["Manager", "Publisher"])

        for actor in ("qa_foreign_client", "qa_mixed_client_publisher"):
            login_id(actor)
            require(api.get_uid(api.get_current_client()) == foreign_uid,
                    "Wrong second client identity")
            require(getSecurityManager().checkPermission("View", second_client),
                    "Second client lacks own scope")
            denied_report(lambda: readable_report_pdf(released))
            denied_report(lambda: readable_report_pdf(withheld))
            require(not WorkflowGuard(sample, resolve_context).guard("republish"),
                    "External actor allowed to republish")
        print("PASS second-client scope and mixed external publisher denial")

        login_id("qa_mixed_manager_publisher")
        facts = read_native_facts(getSecurityManager(), sample, "publish", "republish")
        require(not facts["authenticated"] and not facts["capabilities"],
                "Administrative role received scientific publication capability")
        require(not WorkflowGuard(sample, resolve_context).guard("republish"),
                "Administrative role bypassed scientific gate")
        login("Publisher")
        require(getSecurityManager().checkPermission(PUBLISH_COA, sample)
                and WorkflowGuard(sample, resolve_context).guard("republish"),
                "Legitimate publisher lost capability")
        print("PASS administrative exclusion and legitimate publisher control")
    finally:
        newSecurityManager(request, admin.__of__(app.acl_users))
        point.rollback()
    login("Client")
    require(readable_report_pdf(released).data == archived,
            "Isolation checks altered published bytes")
    denied_report(lambda: readable_report_pdf(withheld))
    foreign_unchanged()
    # Visual-only specimen: isolated from the scientific regression samples.
    # No final approval, report storage, publication or SMTP for this specimen.
    newSecurityManager(request, admin.__of__(app.acl_users))
    point = transaction.savepoint(optimistic=True)
    try:
        from DateTime import DateTime
        from bika.lims.utils.analysisrequest import create_analysisrequest, receive_sample
        from bika.lims.interfaces import IWorksheetFolder
        prepare("GET")
        # Populate official native fields only within this aborted demo savepoint.
        # No real address, phone, email or website is asserted.
        laboratory = site.bika_setup.laboratory
        lab_fields = {
            "Name": "QA - Laboratoire fictif",
            "PhysicalAddress": {"address": "Adresse fictive QA", "zip": "000",
                                "city": "Ville fictive", "country": "Madagascar"},
            "Phone": "000 000 000",
            "EmailAddress": "laboratoire@example.invalid",
            "LabURL": "https://laboratoire.example.invalid",
        }
        for name, value in lab_fields.items():
            field = laboratory.getField(name)
            require(field is not None, "Missing native laboratory field: " + name)
            field.set(laboratory, value)
        laboratory.reindexObject()
        demo_categories = utils.get_setup_folder(site, "analysiscategories")
        demo_services = utils.get_setup_folder(site, "analysisservices")
        definitions = (
            (u"Analyses chimiques - HPLC", (
                (u"Vanilline", "QAVAN", "%", "2.58"),
                (u"Gluco-vanilline", "QAGLU", "%", "0.50"),
                (u"Acide vanillique", "QAAV", "%", "0.12"),
                (u"PHB", "QAPHB", "%", "0.05"),
                (u"Acide PHB", "QAAPHB", "%", "0.03"))),
            (u"Analyses physico-chimiques", (
                (u"Taux d'humidité", "QATH", "%", "28.00"),
                (u"Activité de l'eau", "QAAW", "", "0.62"))),
        )
        demo_uids = []
        values_by_service = {}
        demo_department = sample.getDepartments()[0]
        demo_manager = demo_department.getManager()
        demo_manager.getField("JobTitle").set(demo_manager, "QA RESPONSABLE")
        demo_manager.reindexObject()
        for title, entries in definitions:
            category = api.create(demo_categories, "AnalysisCategory", title=title)
            category.setDepartment(api.get_uid(demo_department))
            category.reindexObject()
            for label, keyword, unit, result in entries:
                service = api.create(demo_services, "AnalysisService",
                                     title=label, Keyword=keyword,
                                     Category=category, Price="10.00")
                service.getField("Unit").set(service, unit)
                service.getField("Department").set(service, api.get_uid(demo_department))
                service.reindexObject()
                service_uid = api.get_uid(service)
                demo_uids.append(service_uid)
                values_by_service[service_uid] = result
        # Exercise native SENAITE calculations on exact, unit-compatible
        # synthetic operands. All objects are rolled back with this fixture.
        from senaite.trimeta.samplefields.coa.ratios import build_plan, configure_ratios, check_catalog
        from senaite.trimeta.samplefields.security.ajax import validate_calculated_result
        mapping = dict(vanilline="QAVAN", phb="QAPHB", acide_vanillique="QAAV",
                               acide_phb="QAAPHB", J32="QAR32", J33="QAR33", J34="QAR34",
                               J35="QAR35", J36="QAR36")
        plan = build_plan(mapping)
        sources = {"QAVAN": "12", "QAPHB": "2", "QAAV": "6", "QAAPHB": "4"}
        service_map = {api.get_object_by_uid(key).getKeyword(): key for key in demo_uids}
        ratio_uids = [service_map[key] for key in sorted(sources)]
        from senaite.trimeta.samplefields.defaults import get_setup_folder
        calc_folder = get_setup_folder(site, "calculations")
        for spec in plan:
            derived = api.create(demo_services, "AnalysisService",
                                 title="QA ratio " + spec["cell"], Keyword=spec["keyword"],
                                 Category=api.get_object_by_uid(service_map["QAVAN"]).getCategory(),
                                 Price="10.00")
            derived.getField("Unit").set(derived, "")
            derived.reindexObject()
            ratio_uids.append(api.get_uid(derived))
        require(set(check_catalog(mapping, demo_services).values()) == {"unconfigured"},
                "Preflight missed unconfigured targets")
        configure_ratios(mapping, demo_services, calc_folder)
        require(set(check_catalog(mapping, demo_services).values()) == {"configured"},
                "Preflight missed configured targets")
        print("PASS native catalogue read-only checks before and after configuration")
        try:
            configure_ratios(mapping, demo_services, calc_folder)
        except ValueError:
            pass
        else:
            raise AssertionError("Existing ratio configuration overwritten")
        ratio_sample = create_analysisrequest(client, request, {
            "Client": client, "Contact": other.getContact(), "SampleType": other.getSampleType(),
            "DateSampled": DateTime("2026/12/14 09:00:00"), "SampleCode": "QA-RATIOS"},
            ratio_uids)
        receive_sample(ratio_sample)
        by_key = {a.getKeyword(): a for a in resolve_sample_analyses(ratio_sample)}
        require(len(by_key) == 9, "Ratio graph size mismatch")
        for key, value in sources.items():
            by_key[key].getField("Result").set(by_key[key], value)
        for spec, expected in zip(plan, (6, 3, 2, 2, 3)):
            analysis = by_key[spec["keyword"]]
            require(set(dep.getKeyword() for dep in analysis.getDependencies()) ==
                    {spec["numerator"], spec["denominator"]}, "Ratio input mismatch")
            success = analysis.calculateResult(override=True, cascade=False)
            validate_calculated_result(analysis, success=bool(success))
            require(Decimal(str(analysis.getResult())) == expected, "Wrong " + spec["cell"])
        require(not current_approval(ratio_sample) and not report_ids(ratio_sample),
                "Ratio fixture must not publish")
        print("PASS J32-J36 five native calculations and exact dependency pairs")
        from senaite.trimeta.samplefields.coa.ratios import validate_ratio
        changed = by_key["QAR32"]
        changed.getField("Result").set(changed, "6.01")
        try:
            validate_ratio(changed)
        except ValueError:
            pass
        else:
            raise AssertionError("Wrong positive ratio accepted")
        success = changed.calculateResult(override=True, cascade=False)
        validate_calculated_result(changed, success=bool(success))
        require(Decimal(str(changed.getResult())) == 6, "Native ratio recovery failed")
        print("PASS wrong positive ratio refused and native recalculation verified")
        demo = create_analysisrequest(client, request, {
            "Client": client, "Contact": other.getContact(),
            "SampleType": other.getSampleType(),
            "DateSampled": DateTime("2026/12/14 09:00:00"),
            "SampleCode": "DEMO-COA-001", "ClientSampleID": "LOT-DEMO-FICTIF"},
            demo_uids)
        for name in ("CodeArticle", "ReceptionWeight", "QuantityReceived",
                     "QuantityUnderAnalysis", "TechSampleWeight",
                     "ReceptionTemperature", "SampleCondition", "PackagingCondition",
                     "Origin", "SupplierCustomerDetail", "Contract", "EntryVoucher",
                     "Texture", "Color", "Aroma"):
            demo.getField(name).set(demo, other.getField(name).get(other))
        for name in ("Receptionist", "FinalValidator"):
            demo.getField(name).set(demo, other.getField(name).getRaw(other))
        for key, value in (("C4C5Conformity", "OK"), ("HPLCGeneralCheck", "NOK"),
                           ("TransmittedReportVersion", "5"), ("AnalysisRemarkType", "HPLC"),
                           ("AnalysisRemarkDetail", "QA detail")):
            field = demo.getField(key)
            field.set(demo, value)
            require(field.get(demo) == value, "Quality data mismatch: " + key)
        version_field = demo.getField("TransmittedReportVersion")
        for replacement in ("", "1", "4"):
            try:
                version_field.set(demo, replacement)
            except ValueError:
                pass
            else:
                raise AssertionError("Declared V5 downgraded")
            require(version_field.get(demo) == "5", "Declared V5 lost")
        demo.getField("C4C5AssayDate").set(demo, DateTime("2026/12/15"))
        require(str(civil(demo.getField("C4C5AssayDate").get(demo))) == "2026-12-15",
                "C4/C5 date mismatch")
        demo.getField("TransmissionOperator").set(demo, demo.getField("FinalValidator").getRaw(demo))
        require(demo.getField("TransmissionOperator").getRaw(demo)
                == demo.getField("FinalValidator").getRaw(demo), "Transmission contact mismatch")
        demo.getField("Designation").set(demo, u"Vanille fictive - démonstration")
        demo.getField("AnalysisSheetNumber").set(demo, "DEMO-FICHE-001")
        receive_sample(demo, date_received=DateTime("2026/12/14 10:00:00"))
        demo.reindexObject()
        demo_analyses = resolve_sample_analyses(demo)
        require(len(demo_analyses) == 7, "Incomplete visual specimen")
        folders = [o for o in site.objectValues() if IWorksheetFolder.providedBy(o)]
        require(len(folders) == 1, "Worksheet folder missing")
        ws_demo = api.create(folders[0], "Worksheet")
        request["ws_uid"] = api.get_uid(ws_demo)
        ws_demo.addAnalyses(demo_analyses)
        for item in demo_analyses:
            item.setAnalyst("qa_analyst")
            # Fixture-only values, not workflow verification or final evidence.
            item.getField("Result").set(item, values_by_service[api.get_uid(item.getAnalysisService())])
            item.reindexObject()
        require(current_approval(demo) is None and not report_ids(demo),
                "Visual specimen must remain unapproved")
        login("LabManager")
        prepare("GET")
        for lang, template in zip(("fr", "en"), TEMPLATES):
            wrappers = InternalPreview(demo, request).generate_reports_for(
                [api.get_uid(demo)], template=template, report_options={"provisional": True})
            require(len(wrappers) == 1 and wrappers[0].get_uids() == [api.get_uid(demo)],
                    "Unexpected visual specimen scope")
            save_pdf("demo-" + lang + ".pdf", wrappers[0].pdf, demo)
        require(current_approval(demo) is None and not report_ids(demo),
                "Visual preview changed approval or stored reports")
    finally:
        newSecurityManager(request, admin.__of__(app.acl_users))
        point.rollback()
    print("PASS isolated seven-analysis bilingual provisional COA visual specimen")
    print("PASS no SMTP invocation; remaining uncommitted test changes will be aborted")
finally:
    transaction.abort()
    setRequest(None)
    setSite(None)
    app.REQUEST.close()

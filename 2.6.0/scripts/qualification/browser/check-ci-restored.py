# -*- coding: utf-8 -*-
"""Read-only functional verification of a restored, disposable CI database."""
import os
from decimal import Decimal
import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from bika.lims import api
from zope.annotation.interfaces import IAnnotations
from zope.component.hooks import setSite
from zope.globalrequest import setRequest
from zope.interface import alsoProvides
from senaite.trimeta.samplefields.interfaces import ISenaiteTrimetaLayer
from senaite.trimeta.samplefields.browser.inventory import STORE
from senaite.trimeta.samplefields.security.ledger import read_ledger, current_approval
from senaite.trimeta.samplefields.security.revision import protected_scientific_snapshot
from senaite.trimeta.samplefields.security.scientific_scope import resolve_sample_analyses


def require(value, message):
    if not value:
        raise AssertionError(message)


require(os.environ.get("QA_RESTORE") == "recette" and all(
    os.path.isfile("/data/" + marker) for marker in (".recette", ".ready", ".seeded")),
    "Dedicated restored fixture required")
require(not os.path.lexists("/data/.trimeta-restore-in-progress"),
        "Incomplete restoration marker")
app = makerequest(app)
site = app["senaite"]
setSite(site)
request = site.REQUEST
setRequest(request)
alsoProvides(request, ISenaiteTrimetaLayer)
try:
    admin = app.acl_users.getUserById("admin")
    require(admin is not None, "Missing qualification administrator")
    newSecurityManager(None, admin.__of__(app.acl_users))
    site.setupCurrentSkin(request)
    require(getattr(site, "_trimeta_qa_seed", False), "Synthetic site required")
    from senaite.core.workflow import SAMPLE_WORKFLOW
    for package, folder, kind in (("senaite.databox", "databoxes", "DataBoxFolder"),
                                  ("senaite.storage", "senaite_storage", "StorageRootFolder")):
        require(site.portal_quickinstaller.isProductInstalled(package), package)
        require(site[folder].portal_type == kind, folder)
    workflow = site.portal_workflow.getWorkflowById(SAMPLE_WORKFLOW)
    require(all(workflow.transitions.get(key) is not None for key in ("store", "recover")),
            "Missing restored storage transitions")
    print("PASS restored DataBox and Storage")
    stock = IAnnotations(site)[STORE]
    expected = {"QA-ETH-001": "11.5", "PIP-001": "1",
                "QA-PAGE-001": "11", "QA-PAGE-0010": "2", "QA-METH-001": "2"}
    require(set(stock["items"].keys()) == set(expected), "Wrong stock scope")
    for code, amount in expected.items():
        require(stock["items"][code]["balance"] == Decimal(amount), "Wrong restored balance")
    journal = stock["journal"]
    revision = stock["revision"]
    require(revision == 63 and list(journal.keys()) == list(range(1, revision + 1)),
            "Missing or unexpected journal events")
    history = {}
    for number in range(1, revision + 1):
        event = journal[number]
        code = event["identifier"]
        require(event["number"] == number and code in expected, "Unexpected journal event")
        require(event["before"] == history.get(code), "Broken journal chain")
        history[code] = event["after"]
    for code in expected:
        require(history[code] == stock["items"][code], "Journal does not match stock")
    last = journal[revision]
    require(last["actor"] == "qa_analyst" and last["identifier"] == "QA-ETH-001"
            and last["before"]["balance"] == Decimal("12.5")
            and last["after"]["balance"] == Decimal("11.5"), "Wrong final movement")
    print("PASS restored inventory: 5 articles, 63 consecutive events and complete before/after chain")

    client = site.clients["client-1"]
    require(set(client.objectIds("AnalysisRequest")) == {"QAT-0001", "QAT-0002"},
            "Wrong restored sample scope")
    # Verify the browser-created evidence on the distinct restored volume.
    from senaite.trimeta.samplefields.browser.reagent_links import history_for
    from senaite.trimeta.samplefields import inventory as inv
    from senaite.trimeta.samplefields.inventory import active_reagent_links
    persisted_stock = stock
    methanol = persisted_stock["items"]["QA-METH-001"]
    require(methanol["lot"] == "QA-METH-B" and methanol["balance"] == Decimal("2"),
            "Reagent stock readback mismatch")
    require((methanol["manufactured"], methanol["acquired"], methanol["expiry"]) ==
            ("2026-01-01", "2026-02-01", "2027-01-01"), "Stock dates readback mismatch")
    require(persisted_stock["items"]["PIP-001"]["acquired"] == "2026-03-01",
            "Equipment acquisition readback mismatch")
    # Force a cold persistent-object read on the independent restored volume.
    # Reading must activate the object without writing or using acquired data.
    from Acquisition import aq_base
    cold = aq_base(client["QAT-0001"])
    require(not cold._p_changed, "Restored sample already modified")
    cold._p_deactivate()
    require(cold._p_state == -1, "Cold ZODB sample not established")
    links = history_for(cold)
    print("QA restored reagent history length:", len(links))
    require(not cold._p_changed, "Reagent history read modified persistent object")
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
    # A caller must not be able to mutate the persisted evidence by editing
    # a returned dictionary.
    links[0]["evidence"]["lot"] = "QA-LOCAL-COPY"
    require(history_for(cold)[0]["evidence"]["lot"] == "QA-METH-A",
            "History reader returned a mutable persistent alias")
    print("PASS persisted reagent associations and stock dates after restore")
    for key, origin, value, count in (("QAT-0001", "Recette CI A", "1.75", 2),
                                      ("QAT-0002", "Recette CI B", "2.50", 1)):
        sample = client[key]
        analyses = resolve_sample_analyses(sample)
        require(len(analyses) == 1, "Wrong restored analysis scope")
        analysis = analyses[0]
        require(sample.getField("Origin").get(sample) == origin, "Wrong restored provenance")
        from senaite.trimeta.samplefields.qualitydata.chronology import civil
        start, end = [civil(sample.getField(name).get(sample)) for name in ("ExtractionDate", "ExtractionEndDate")]
        filtration = civil(sample.getField("FiltrationDilutionDate").get(sample))
        operator = sample.getField("FiltrationDilutionOperator").getRaw(sample)
        if key == "QAT-0001":
            require(str(start) == "2026-12-15" and str(end) == "2026-12-16",
                    "Restored extraction dates differ")
            require(str(filtration) == "2026-12-16"
                    and operator and operator == sample.getField("FinalValidator").getRaw(sample),
                    "Restored filtration date/operator mismatch")
        else:
            require(start is None and end is None, "Rejected second row persisted dates")
            require(filtration is None and not operator, "Unexpected filtration data")
        for prefix in ("Ethanol", "Acetonitrile", "HPLCWater", "Isopropanol"):
            lot = sample.getField(prefix + "Lot").get(sample)
            made = civil(sample.getField(prefix + "ManufactureDate").get(sample))
            expires = civil(sample.getField(prefix + "ExpiryDate").get(sample))
            if key == "QAT-0001":
                require(lot == "QA-" + prefix and str(made) == "2026-01-01"
                        and str(expires) == "2027-01-01", "Restored solvent lot/dates differ")
            else:
                require(not lot and made is None and expires is None, "Unexpected solvent values")
        require(Decimal(str(analysis.getResult()).replace(",", ".")) == Decimal(value),
                "Wrong restored measurement")
        require(analysis.getWorksheet().getId() == "WS-001"
                and analysis.getAnalyst() == "qa_analyst"
                and api.get_workflow_status_of(analysis) == "assigned", "Wrong restored assignment")
        record = read_ledger(sample)
        snapshot = protected_scientific_snapshot(sample)
        require(record["snapshot"][0] == snapshot[0] and record["snapshot"][2] == snapshot[2],
                "Restored scientific fingerprint mismatch")
        require(len([e for e in record["revisions"] if e["actor_id"] == "qa_analyst"
                     and e["reason"] == "data_change"]) == count, "Wrong restored revisions")
        require(current_approval(sample) is None and not record.get("technical_verifications"),
                "Unexpected scientific decision after restoration")
    print("PASS restored scientific records and fingerprints")
    with site._trimeta_qa_recovery_blob.open("r") as stream:
        require(stream.read() == b"Trimeta synthetic recovery fixture v1\n",
                "Restored binary payload mismatch")
    print("PASS restored persistent binary blob")
    from senaite.trimeta.samplefields.metrology_fields import calibration_assessment
    instrument_uid, records = site._trimeta_qa_metrology
    instrument = api.get_object_by_uid(instrument_uid)
    require(instrument is not None and len(instrument.getCalibrations()) == 3,
            "Restored instrument scope mismatch")
    for uid, expected, measured in records:
        calibration = api.get_object_by_uid(uid)
        require(api.get_uid(calibration.getInstrument()) == instrument_uid,
                "Restored calibration link mismatch")
        require(calibration.getField("TrimetaMeasured").get(calibration) == measured,
                "Restored raw measurement mismatch")
        require(calibration_assessment(calibration) == expected,
                "Restored metrology assessment mismatch")
    print("PASS restored native metrology fields and instrument links")
    from senaite.trimeta.samplefields.browser.audit import STORE as AUDIT_STORE
    audit_store = IAnnotations(site)[AUDIT_STORE]
    require(audit_store["revision"] == 4 and len(audit_store["items"]) == 2
            and list(audit_store["journal"].keys()) == [1, 2, 3, 4], "Wrong restored audit scope")
    first, second = audit_store["journal"][1], audit_store["journal"][2]
    require(first["before"] is None and second["before"] == first["after"]
            and second["after"] == audit_store["items"]["AUD-00000001"]
            and first["after"]["finding"] == "QA gap"
            and second["after"]["finding"] == "QA gap revised",
            "Restored audit chain mismatch")
    print("PASS restored audit and complete before/after history")
    from senaite.trimeta.samplefields.browser.corrective import STORE as ACTION_STORE
    actions = IAnnotations(site)[ACTION_STORE]
    require(actions["revision"] == 4 and len(actions["items"]) == 2
            and list(actions["journal"].keys()) == [1, 2, 3, 4], "Wrong restored corrective scope")
    first, second = actions["journal"][1], actions["journal"][2]
    require(first["before"] is None and second["before"] == first["after"]
            and second["after"] == actions["items"]["ACT-00000001"]
            and second["after"]["audit_id"] == "AUD-00000001"
            and first["after"]["progress"] == 0 and second["after"]["progress"] == 25,
            "Restored corrective chain mismatch")
    print("PASS restored corrective action and linked audit history")
    closed = audit_store["items"]["AUD-00000003"]
    action = actions["items"]["ACT-00000003"]
    require(audit_store["journal"][4]["before"] == audit_store["journal"][3]["after"]
            and audit_store["journal"][4]["after"] == closed
            and actions["journal"][4]["before"] == actions["journal"][3]["after"]
            and actions["journal"][4]["after"] == action,
            "Restored decision chain mismatch")
    require(action["verification"]["actor"] == "qa_labmanager2"
            and action["verification"]["source_revision"] == 3
            and action["verification"]["reason"] == "QA independent evidence"
            and action["verification"]["outcome"] == "effective"
            and closed["closure"]["actions"] == (("ACT-00000003", 4),)
            and closed["closure"]["reason"] == "QA closure evidence"
            and closed["closure"]["actor"] == "qa_labmanager2",
            "Restored effectiveness and closure mismatch")
    print("PASS restored effectiveness decision and closed audit with exact action revision")
    from senaite.trimeta.samplefields.notification_storage import STORE as QUEUE_STORE
    queue = IAnnotations(site)[QUEUE_STORE]
    require(queue["mode"] == "simulation" and queue["revision"] == 5
            and list(queue["journal"].keys()) == [1, 2, 3, 4, 5]
            and len(queue["items"]) == 1, "Restored notification scope mismatch")
    previous = None
    states = []
    for entry in queue["journal"].values():
        require(entry["before"] == previous, "Restored notification history discontinuity")
        previous = entry["after"]
        states.append(previous["state"])
    require(states == ["queued", "in_flight", "failed_before_send", "in_flight",
                       "simulated_success"] and previous["attempts"] == 2
            and queue["items"][previous["id"]] == previous,
            "Restored notification attempt chain mismatch")
    print("PASS restored simulation queue and complete attempt history")
    from senaite.trimeta.samplefields.browser.notification_config import STORE as CONFIG_STORE
    config = IAnnotations(site)[CONFIG_STORE]
    require(config["revision"] == 1 and not config["config"]["enabled"]
            and config["config"]["hour"] == 9
            and config["journal"][1]["before"]["hour"] == 8
            and config["journal"][1]["after"] == config["config"]
            and config["journal"][1]["actor"] == "qa_labmanager",
            "Restored configuration history mismatch")
    print("PASS restored disabled notification policy and history")
finally:
    transaction.abort()
    setRequest(None)
    setSite(None)
    app.REQUEST.close()

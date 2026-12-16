# -*- coding: utf-8 -*-
"""Run only on the synthetic D16 qualification site."""
import transaction

from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest

from zope.component import queryMultiAdapter
from zope.component.hooks import setSite
from zope.interface import alsoProvides
from zope.globalrequest import setRequest


from senaite.trimeta.samplefields.interfaces import (
    ISenaiteTrimetaLayer,
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


try:
    if getattr(app, "REQUEST", None) is None:
        app = makerequest(app)

    site = app["d16-qualification"]
    setSite(site)

    request = site.REQUEST
    setRequest(request)
    alsoProvides(request, ISenaiteTrimetaLayer)

    admin = app.acl_users.getUserById("d16_admin")

    require(admin is not None, "Missing qualification user")

    newSecurityManager(
        None,
        admin.__of__(app.acl_users),
    )

    site.setupCurrentSkin(request)
    from plone.protect import createToken
    from senaite.trimeta.samplefields.browser.inventory import STORE, IAnnotations
    from senaite.trimeta.samplefields.browser.sample_book import read_book, write_book
    from io import BytesIO

    def page(method="GET", **values):
        request.form.clear()
        request.form.update(values)
        request.set("REQUEST_METHOD", method)
        request.environ["REQUEST_METHOD"] = method
        request.response.setStatus(200)
        view = queryMultiAdapter((site, request), name="trimeta-inventory")
        require(view is not None, "No stock view")
        response = view()
        return view, response

    def post(proof=None, **values):
        if not proof:
            op = values['operation']
            tab = {'create': values.get('kind'), 'update': 'edit', 'location': 'places',
                   'remove': 'places', 'export': 'list', 'import': 'list'}.get(op, 'move')
            target = values['place'] if op == 'remove' else ''
            proof = page(tab=tab, code=values.get('code', ''), edit_place=target)[0].proof
        return page("POST", _authenticator=createToken(), proof=proof, **values)[1]

    require(STORE not in IAnnotations(site), "Need empty stock fixture")
    for tab in ("list", "places", "supply", "equipment", "journal"):
        view, html = page(tab=tab)
        require("trimeta-stock" in html, "Page failed " + tab)
    require(STORE not in IAnnotations(site), "GET mutated site")
    print("[PASS] Native stock pages and read-only GET")
    from senaite.trimeta.samplefields.dashboard.viewlets import DashboardScriptViewlet
    from Products.Five.browser import BrowserView
    import json

    def stock_link():
        menu = DashboardScriptViewlet(site, request, BrowserView(site, request), None)
        menu.get_portal_url = site.absolute_url
        return json.loads(menu.get_config_json())["inventory"]

    require(stock_link().endswith("/@@trimeta-inventory"), "Missing manager link")
    original = page(tab="supply")[0].proof
    data = dict(code="FICT-001", name="Fictif", kind="supply", category="Liquid",
                condition="Excellent", unit="L", place="Placard 1", level="required",
                amount="10,5", operation="create", note="synthetic")
    post(original, **data)

    def current():
        return IAnnotations(site)[STORE]

    require(current()["revision"] == 1, "Creation failed")
    for tab in ("list", "places", "journal", "edit", "move"):
        page(tab=tab, code=data["code"])
    post(original, **data)
    require(current()["revision"] == 1, "Stale write")
    post(operation="use", code=data["code"], amount="1.8")
    require(current()["items"][data["code"]]["balance"] == 8.5, "Balance")
    require(current()["journal"][2]["raw"] == "1.8", "Missing raw")
    print("[PASS] Create, consume half-litre rounding, audit and stale guard")
    data.update(code="FICT-002", kind="equipment", category="Balance", unit="pieces",
                amount="2", place="Placard 2")
    post(**data)
    post(operation="issue", code=data["code"], amount="1")
    post(operation="return", code=data["code"], amount="1")
    require(current()["revision"] == 5, "Equipment")
    proof = page(tab="move", code="FICT-001")[0].proof
    post(proof, operation="issue", code="FICT-002", amount="1")
    require(current()["revision"] == 5, "Forged code")
    print("[PASS] Equipment issued and returned, foreign code denied")
    from openpyxl import load_workbook

    def check_export(manager):
        payload = post(operation="export")
        ws = load_workbook(BytesIO(payload)).active
        from senaite.trimeta.samplefields.browser.sample_book import parts, NS
        xml = parts(payload)['xl/worksheets/sheet1.xml']
        validations = xml.findall('.//' + NS + 'dataValidation')
        require(len(validations) == 2, "Missing stock validations")
        manager_choices = u",Entrée,Inventaire physique,Réforme / rebut" if manager else u""
        for addr, choices in (("G3", u"Consommation"), ("G4", u"Mise à disposition,Retour")):
            rule = next(v for v in validations if addr == v.get("sqref"))
            require(rule.get("type") == "list" and rule.findtext(NS + "formula1") == '"' + choices + manager_choices + '"'
                    and rule.get("showDropDown") == "0" and rule.get("showErrorMessage") == "1"
                    and rule.get("allowBlank") == "1",
                    "Wrong stock dropdown " + repr((rule.attrib, rule.findtext(NS + "formula1"))))
            require(not ws[addr].protection.locked and ws['A3'].protection.locked,
                    "Wrong protection")
        return read_book(payload)

    sheet = check_export(True)
    sheet[3][6:9] = [u"Consommation", "1", ""]
    post(operation="import", book=BytesIO(write_book(sheet, [[], []])))
    require(current()["revision"] == 5, "Consumption of equipment")
    print("[PASS] Manager lists and rejection of bypassed validation")
    sheet[2][6:9] = ["use", "1,5", "synthetic"]
    sheet[3][6:9] = ["issue", "9", ""]
    post(operation="import", book=BytesIO(write_book(sheet, [[], []])))
    require(current()["revision"] == 5 and current()["items"]["FICT-001"]["balance"] == 8.5,
            "Partial import")
    sheet[2][6] = u"Consommation"
    sheet[3][6:9] = [u"Mise à disposition", "1", ""]
    filedata = write_book(sheet, [[], []])
    post(operation="import", book=BytesIO(filedata))
    require(current()["revision"] == 7 and current()["items"]["FICT-001"]["balance"] == 7,
            "Excel import")
    post(operation="import", book=BytesIO(filedata))
    require(current()["revision"] == 7, "Excel replay")
    print("[PASS] Stock Excel rollback, success and replay refusal")
    post(operation="location", place="Placard 13", occupancy="Vide", note="new")
    post(operation="remove", place="Placard 2", note="forbidden")
    require(current()["revision"] == 8, "Assigned location removal")
    post(operation="remove", place="Placard 13", note="unused")
    require(current()["revision"] == 9, "Unused location not removed")
    post(operation="count", code="FICT-001", amount="1.25")
    require(current()["items"]["FICT-001"]["balance"] == 1.5, "Half up count")
    require(current()["journal"][10]["raw"] == "1.25", "Lost raw count")
    print("[PASS] Location removal guard and physical count half up")
    from AccessControl import Unauthorized
    from AccessControl.User import SimpleUser

    def login(*roles):
        actor = SimpleUser("synthetic-stock", "", ["Authenticated"] + list(roles), [])
        newSecurityManager(None, actor.__of__(site.acl_users))

    login("Analyst")
    require(stock_link().endswith("/@@trimeta-inventory"), "Missing analyst link")
    print("[PASS] Inventory navigation for authorized staff")
    analyst = check_export(False)
    analyst[2][6:9] = [u"Entrée", "1", ""]
    post(operation="import", book=BytesIO(write_book(analyst, [[], []])))
    require(current()["revision"] == 10, "Analyst receipt")
    analyst[0][6] = "Code mouvement"
    analyst[2][6:9] = ["use", "1.2", "usage"]
    post(operation="import", book=BytesIO(write_book(analyst, [[], []])))
    print("[PASS] Analyst lists, receipt refused, legacy code accepted")
    require(current()["items"]["FICT-001"]["balance"] == 0.5, "Analyst issue")
    require(current()["journal"][11]["actor"] == "synthetic-stock", "Missing actor")
    try:
        post(operation="count", code="FICT-001", amount="10")
    except Unauthorized:
        pass
    else:
        raise AssertionError("Analyst count")
    for roles in (("Client",), ("Analyst", "Client"), ("Publisher",)):
        login(*roles)
        require(not stock_link(), "Menu exposed")
        try:
            page()
        except Unauthorized:
            pass
        else:
            raise AssertionError("External access")
    require(current()["revision"] == 11, "Unauthorized mutation")
    print("[PASS] Analyst use only, mixed and external roles denied")
    # Persistence and conflict checks use only an in-memory DB with independent managers.
    from ZODB import DB
    from ZODB.MappingStorage import MappingStorage
    from ZODB.POSException import ConflictError
    from senaite.trimeta.samplefields.browser.inventory import fresh, post_entry
    db = DB(MappingStorage())
    one, two = transaction.TransactionManager(), transaction.TransactionManager()
    a, b = db.open(transaction_manager=one), db.open(transaction_manager=two)
    try:
        state = a.root()["inventory"] = fresh()
        now = "2026-12-15 12:00:00"
        post_entry(state, "create", data, "manager", True, now)
        one.commit()
        b.sync()
        second = b.root()["inventory"]
        require(second["items"]["FICT-002"]["balance"] == 2, "Missing initial stock")
        for store, actor in [(state, "first"), (second, "second")]:
            post_entry(store, "issue", dict(code="FICT-002", amount="2"), actor, False, now)
        one.commit()
        try:
            two.commit()
        except ConflictError:
            two.abort()
        else:
            raise AssertionError("Concurrent overdraw")
        b.sync()
        saved = b.root()["inventory"]
        require(saved["items"]["FICT-002"]["balance"] == 0 and
                saved["journal"][2]["actor"] == "first" and
                saved["journal"][2]["before"]["balance"] == 2 and
                len(saved["journal"]) == saved["revision"] == 2,
                "Ledger and stock disagree")
        print("[PASS] In-memory ZODB persistence and competing stock writes")
    finally:
        one.abort()
        two.abort()
        a.close()
        b.close()
        db.close()
finally:
    transaction.abort()
    setSite(None)
    print("[INFO] Synthetic stock aborted")

"""Run with an authenticated Playwright Page on the synthetic QA site only."""

from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect


def check_article_history(page, base):
    """Exercise the recovered history UI without submitting stock movements."""
    code = "QA-ETH-001"
    assert page.goto(base + "@@trimeta-inventory?tab=list&search=" + code).status == 200
    stock = page.locator("#trimeta-stock")
    article = stock.locator(".stock-items > tbody.stock-record").filter(
        has=page.get_by_text(code, exact=True))
    assert article.count() == 1
    assert article.locator("td[data-label=Code]").inner_text() == code
    balance = article.locator("td.stock-amount strong").inner_text()
    link = article.get_by_role("link", name="Historique", exact=True)
    with page.expect_navigation(wait_until="domcontentloaded") as navigation:
        link.click()
    assert navigation.value.status == 200
    expect(stock.get_by_text("Historique de l’article", exact=False)).to_be_visible()
    expect(stock.locator(".stock-log")).to_be_visible()

    def query():
        return parse_qs(urlsplit(page.url).query)

    def identifiers():
        return [value.strip() for value in stock.locator(
            '.stock-log tbody.stock-record td[data-label="Article ou lieu"] strong'
        ).all_inner_texts()]

    assert query().get("exact") == ["1"]
    assert query().get("search") == [code]
    expect(stock.locator(".stock-log tbody.stock-record").first).to_be_visible()
    codes = identifiers()
    assert codes and set(codes) == {code}, ("Exact history identifiers", codes, page.url)
    record = stock.locator(".stock-log > tbody.stock-record").first
    assert record.locator("[data-label=Après]").inner_text() == balance
    assert stock.locator(".stock-log > thead th").count() == 9
    record.locator(".stock-toggle").click()
    panel = record.locator(".stock-panel")
    assert panel.is_visible()
    assert panel.locator("td[colspan='9']").count() == 1
    assert panel.locator("h3").all_inner_texts() == [
        "Fiche au moment de l’opération", "Quantités et seuil"]
    available = panel.locator(".stock-numbers tbody tr").first
    assert available.locator("th").inner_text() == "Disponible"
    assert available.locator("td").nth(0).inner_text() == record.locator("[data-label=Avant]").inner_text()
    assert available.locator("td").nth(1).inner_text() == balance
    delta = record.locator("[data-label=Variation] strong")
    assert available.locator("td").nth(2).inner_text() == delta.inner_text()
    value = delta.inner_text()
    expected = "stock-up" if value.startswith("+") else "stock-down" if value.startswith("-") else "stock-neutral"
    assert delta.get_attribute("class") == expected

    next_page = stock.get_by_role("button", name="Suivant", exact=True)
    if next_page.count():
        with page.expect_navigation(wait_until="domcontentloaded") as navigation:
            next_page.click()
        assert navigation.value.status == 200
        expect(stock.locator(".stock-log tbody.stock-record").first).to_be_visible()
        assert query().get("exact") == ["1"]
        assert query().get("search") == [code]
        assert query().get("page") == ["2"]
        codes = identifiers()
        assert codes and set(codes) == {code}, ("Exact pagination identifiers", codes)

    # An incomplete code must not match this article in exact mode.
    prefix = "QA-ETH"
    assert page.goto(base + "@@trimeta-inventory?tab=journal&exact=1&search=" + prefix).status == 200
    # At mobile widths the empty table has no visible rows or header.
    # Verify its presence and the actual empty-state message instead.
    expect(stock.locator(".stock-log")).to_be_attached()
    codes = identifiers()
    assert not codes, ("Exact prefix returned unexpected identifiers", codes)
    expect(stock.locator(".stock-log tbody.stock-record")).to_have_count(0)
    expect(stock.get_by_text("Aucune opération.", exact=True)).to_be_visible()
    # The ordinary search form intentionally returns to partial matching.
    stock.locator(".stock-filters input[name=search]").fill(prefix)
    with page.expect_navigation(wait_until="domcontentloaded") as navigation:
        stock.get_by_role("button", name="Filtrer", exact=True).click()
    assert navigation.value.status == 200
    expect(stock.locator(".stock-log tbody.stock-record").first).to_be_visible()
    assert "exact" not in query()
    assert query().get("search") == [prefix]
    codes = identifiers()
    assert code in codes and all(prefix in value for value in codes), ("Partial identifiers", codes)
    print("OK article history")


def check_admin_configuration(page, base):
    """Exercise Plone and SENAITE settings with the disposable QA administrator."""
    import os
    from pathlib import Path
    from base64 import b64encode
    qa = Path.home() / "lims-phase2-recette"
    assert base == "http://127.0.0.1:18081/senaite/"
    assert (qa / "source-revision").read_text().strip() == os.environ["GITHUB_SHA"]
    secret = (qa / "private/access").read_text().strip()
    auth = b64encode(("admin:" + secret).encode()).decode()
    isolated = page.context.browser.new_context(locale="fr-FR")
    try:
        for route in ("@@overview-controlpanel", "setup/sampletypes",
                      "bika_setup/bika_analysisservices", "bika_setup/bika_labcontacts"):
            response = isolated.request.get(base + route, max_redirects=0,
                                            headers={"Authorization": "Basic " + auth})
            body = response.text()
            if response.status != 200 or "Traceback (innermost last)" in body:
                import re
                errors = re.findall(r"([A-Za-z]+(?:Error|Exception)):", body)
                raise AssertionError((route, response.status, errors[-3:], "view/pil" in body))
            assert 'name="__ac_password"' not in body, route
            print("PASS admin configuration", route, flush=True)
    finally:
        isolated.close()


def check_inventory(page):
    if not page.url.startswith("http://127.0.0.1:18081/senaite/"):
        raise ValueError("Local QA tunnel required")
    if not page.get_by_text("Recette · données fictives", exact=True).count():
        raise ValueError("Open the synthetic QA dashboard first")
    base = "http://127.0.0.1:18081/senaite/"
    check_admin_configuration(page, base)
    for folder, scope in (("trimeta-dashboard", "selection"), ("batches", "batches"),
                          ("clients", "list_clientsfolder")):
        assert page.goto(base + folder).status == 200
        page.wait_for_timeout(1400)
        print("Bulk controls", folder, page.locator("script[data-kinds]").evaluate_all(
            "els => els.map(e => e.dataset.kinds)"), page.locator("[data-form_id]").evaluate_all(
            "els => els.map(e => [e.dataset.form_id, e.querySelector('.pagination-controls')?.innerText])"), flush=True)
        export = page.locator(".trimeta-export[data-scope=" + scope + "]").first
        expect(export).to_be_visible()
        assert export.evaluate("e => e.nextElementSibling.classList.contains('trimeta-import')")
        export.click()
        dialog = page.locator("dialog[open]")
        assert not dialog.locator('input[name=excel_page]').count()
        assert "0 = vierge" not in dialog.inner_text()
        if scope == "list_clientsfolder":
            picker = dialog.locator("select[name=excel_page]")
            expect(picker).to_have_value("1")
            picker.select_option("0")
            with page.expect_download() as blank:
                dialog.get_by_text("Gabarit à remplir", exact=True).click()
            assert blank.value.suggested_filename == "Trimeta-list_clientsfolder.xlsx"
            picker.select_option("1")
        if scope == "selection":
            with page.expect_download() as event:
                dialog.get_by_text("Tableau Excel", exact=True).click()
            assert event.value.suggested_filename == "Tableau.xlsx"
            export.click()
            dialog.get_by_text("Gabarit à remplir", exact=True).click()
            expect(dialog.locator("form[data-kind=selection]")).to_be_visible()
            expect(dialog.locator("form[data-kind=samples]")).to_be_visible()
            with page.expect_download() as event:
                dialog.locator("form[data-kind=samples] button[value=export]").click()
            assert event.value.suggested_filename == "Trimeta-samples.xlsx"
        else:
            with page.expect_download() as event:
                dialog.get_by_text("Gabarit à remplir", exact=True).click()
            assert event.value.suggested_filename == "Trimeta-" + scope + ".xlsx"
        page.keyboard.press("Escape")
    token = page.locator("script[data-bulk-token]").first.get_attribute("data-bulk-token")
    response = page.goto(base + "samples/ar_add?ar_count=1&_authenticator=" + token)
    form = page.locator("#analysisrequest_add_form")
    print("Bulk controls reception", response.status, urlsplit(page.url).path, form.count(),
          page.locator("script[data-kinds]").evaluate_all("els => els.map(e => e.dataset.kinds)"), flush=True)
    assert response.status == 200
    bar = form.locator(".trimeta-reception")
    expect(bar).to_have_count(1)
    manual = form.locator('tr[fieldname="Aroma"] input:not([type=hidden]):visible').first
    manual.fill("Vanille QA")
    bar.locator(".trimeta-export").click()
    dialog = page.locator("dialog[open]")
    template = dialog.get_by_text("Gabarit à remplir", exact=True)
    with page.expect_download() as blank:
        template.click()
    assert blank.value.suggested_filename == "Trimeta-samples.xlsx"
    dialog.locator("[name=sample_mode]").select_option("existing")
    client = dialog.locator("[name=sample_client]")
    expect(client.locator("option").nth(1)).to_be_attached()
    if not client.input_value():
        client.select_option(index=1)
    expect(template).to_be_enabled()
    with page.expect_download() as populated:
        template.click()
    assert populated.value.suggested_filename == "Trimeta-samples-edit.xlsx"
    with page.expect_download() as report:
        dialog.get_by_text("Tableau Excel", exact=True).click()
    assert report.value.suggested_filename == "Tableau.xlsx"
    from zipfile import ZipFile
    with ZipFile(report.value.path()) as archive:
        assert any(b"Vanille QA" in archive.read(n) for n in archive.namelist() if n.endswith(".xml"))
    expect(manual).to_have_value("Vanille QA")
    bar.locator(".trimeta-import").click()
    expect(form.locator("form[data-kind=samples]")).to_have_count(0)
    dialog.locator("input[type=file]").set_input_files({
        "name": "reception.xlsx", "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "buffer": blank.value.path().read_bytes()})
    page.once("dialog", lambda prompt: prompt.dismiss())
    dialog.locator("button[value=import]").click()
    expect(manual).to_have_value("Vanille QA")
    page.once("dialog", lambda prompt: prompt.accept())
    with page.expect_navigation(wait_until="domcontentloaded"):
        dialog.locator("button[value=import]").click()
    expect(page.get_by_text("Aucune écriture.", exact=False).first).to_be_visible()
    assert page.goto(base + "@@trimeta-inventory?tab=list&search=QA-NO-ARTICLE-EXCEL").status == 200
    stock = page.locator("#trimeta-stock")
    stock.locator(".trimeta-export[data-scope=stock]").click()
    dialog = stock.locator("dialog[open]")
    dialog.get_by_text("Gabarit à remplir", exact=True).click()
    assert not dialog.locator("button[name=operation]").count()
    for kind in ("supply", "equipment"):
        with page.expect_download() as event:
            dialog.locator("form[data-kind=" + kind + "] button[value=export]").click()
        assert event.value.suggested_filename == "Trimeta-" + kind + ".xlsx"
    page.keyboard.press("Escape")
    stock.locator(".trimeta-import[data-scope=stock]").click()
    assert dialog.locator("input[type=file]:visible").count() == 2
    page.keyboard.press("Escape")
    for folder in ("databoxes", "senaite_storage"):
        response = page.goto(base + folder)
        assert response.status == 200 and urlsplit(page.url).path.rstrip("/") == "/senaite/" + folder, page.url
        assert not page.locator('input[name="__ac_password"]').count(), folder
        assert page.locator("body").inner_text().strip(), folder
        print("PASS LabManager folder", folder, flush=True)
    for tab in ("list", "supply", "equipment", "edit&code=QA-ETH-001",
                "move&code=QA-ETH-001", "places", "journal"):
        response = page.goto(base + "@@trimeta-inventory?tab=" + tab)
        assert response.status == 200, tab
        stock = page.locator("#trimeta-stock")
        assert stock.count() == 1
        page.set_viewport_size({"width": 1840, "height": 960})
        assert not stock.locator("input[list]").count()
        assert not stock.locator("form:not([enctype]):not([autocomplete=off])").count()
        for field in stock.locator("input[data-stock-list]").all():
            field.click()
            menu = page.locator(".trimeta-suggest-dropdown:visible")
            menu.wait_for()
            assert menu.inner_text().upper().startswith("SUGGESTIONS")
            assert menu.evaluate("el => getComputedStyle(el).backgroundColor") == "rgb(255, 255, 255)"
            field.press("Escape")
            assert not menu.count()
        if tab == "places":
            assert stock.locator("legend").inner_text() == "Nouvel emplacement"
            assert not stock.locator("button[value=remove]").count()
            stock.locator("button[value='Placard 1']").click()
            assert stock.locator("input[name=place]").input_value() == "Placard 1"
            assert stock.locator("input[name=place]").is_editable() is False
            assert stock.locator("input[name=occupancy]").input_value()
            assert not stock.locator("button[value=remove]").count()
        if tab == "supply":
            code = stock.locator("input[name=code]")
            code.click()
            assert code.get_attribute("autocomplete") == "off"
            assert not page.locator(".trimeta-suggest-dropdown").count()
            name, first, second = "pack", "Emballage", "Flacon"
            field = stock.locator("input[data-stock-list][name=" + name + "]")
            field.click()
            menu = page.locator(".trimeta-suggest-dropdown:visible")
            menu.wait_for()
            assert menu.bounding_box()["width"] == field.bounding_box()["width"] == 250
            assert field.bounding_box()["height"] == 31
            field.press("ArrowDown")
            field.press("Enter")
            assert field.input_value() == first
            field.fill("Essai fictif libre")
            field.press("Tab")
            assert field.input_value() == "Essai fictif libre"
            field.fill("")
            field.click()
            menu.locator(".trimeta-suggest-item").nth(1).click()
            assert field.input_value() == second
        if tab == "list":
            summary = stock.locator(".stock-summary")
            total, critical, low, empty = map(int, summary.locator("strong").all_inner_texts())
            supply, equipment, optional, at_limit, below, critical_empty = map(
                int, summary.locator("b").all_inner_texts())
            assert total == supply + equipment == critical + optional
            assert low == at_limit + below
            assert critical_empty <= min(critical, empty) and low + empty <= total
            assert stock.locator("input[name=search]:visible").bounding_box()["width"] == 250
            assert stock.locator("select[name=family]").bounding_box()["width"] == 200
            assert stock.locator(".stock-items thead th").count() == 9
            stock.locator(".trimeta-import[data-scope=stock]").click()
            assert stock.locator("#trimeta-import-stock button[value=import]").is_visible()
            page.keyboard.press("Escape")
            eth = stock.locator(".stock-record").filter(has_text="QA-ETH-001").first
            balance = eth.locator("td.stock-amount strong").inner_text()
            assert balance.endswith(" L")
        if tab in ("list", "journal"):
            record = stock.locator(".stock-record").filter(has_text="QA-ETH-001").first
            panel = record.locator(".stock-panel")
            row = record.locator("tr").first
            assert not panel.is_visible()
            height = row.bounding_box()["height"]
            record.locator(".stock-toggle").click()
            assert panel.is_visible()
            assert abs(row.bounding_box()["height"] - height) < 2
            if tab == "list":
                assert "Stock initial" in panel.inner_text()
                assert "En service" not in panel.inner_text()
            else:
                assert record.locator("[data-label=Après]").inner_text() == balance
                assert record.locator(".stock-toggle").evaluate(
                    "el=>getComputedStyle(el,'::before').content") == '""'
                creation = stock.locator(".stock-record").filter(has_text="Création").first
                assert creation.locator("[data-label=Avant]").inner_text() == "—"
        if tab in ("supply", "equipment"):
            assert stock.locator("legend").all_inner_texts() == [
                "Identification", "État et stockage", "Quantités"]
            names = stock.locator("[required]").evaluate_all("els => els.map(e => e.name)")
            assert sorted(names) == sorted(["amount", "name", "category", "condition",
                                            "place", "level", "unit", "code"])
        if tab.startswith("move"):
            assert stock.locator("select[name=operation]").is_visible()
            assert "Quantité (L)" in stock.inner_text()
        for width in (1840, 1440, 1024, 901, 727, 390):
            page.set_viewport_size({"width": width, "height": 940})
            assert stock.evaluate("el => el.scrollWidth <= el.clientWidth"), (tab, width)
        print("OK", tab)
    check_article_history(page, base)
    page.set_viewport_size({"width": 1440, "height": 900})
    for path, selector, content in (
        ("@@trimeta-reminders", "#trimeta-reminders", "Réapprovisionnement"),
        ("@@trimeta-notification-config", "#trimeta-notification-config", "Configuration des notifications"),
        ("@@trimeta-audit", "#trimeta-audit", "AUD-00000001"),
        ("@@trimeta-audit?id=AUD-00000003", "#trimeta-audit", "Audit clôturé"),
        ("@@trimeta-corrective?audit_id=AUD-00000001&window=2026-12-17",
         "#trimeta-corrective", "QA action"),
        ("@@trimeta-corrective?audit_id=AUD-00000003&id=ACT-00000003",
         "#trimeta-corrective", "QA independent evidence"),
    ):
        response = page.goto(base + path)
        assert response.status == 200, (path, response.status)
        expect(page.locator(selector)).to_be_visible()
        assert content in page.locator(selector).inner_text(), path
        if "window=" in path:
            bar = page.locator(selector + " .bg-info")
            expect(bar).to_be_visible()
            assert bar.bounding_box()["width"] > 0
        if path == "@@trimeta-notification-config":
            preview = page.locator("#trimeta-config-preview")
            expect(preview).to_be_visible()
            assert "Politique désactivée" in preview.inner_text()
        if path == "@@trimeta-reminders":
            expect(page.locator("#trimeta-notification-preview")).to_be_visible()
            assert "Simulation des notifications" in page.locator(selector).inner_text()
        print("OK rendered", path)

    page.set_viewport_size({"width": 1440, "height": 900})
    assert page.goto(base + "clients/client-1/QAT-0001").status == 200
    for scope in ("lab", "field", "samples"):
        panel = page.locator("#trimeta-import-" + scope)
        trigger = page.locator(".trimeta-import[data-scope=" + scope + "]").first
        if scope == "field" and not trigger.count():
            assert not panel.is_visible()
        else:
            trigger.click()
            assert panel.is_visible()
            page.keyboard.press("Escape")
        assert panel.locator("p").count() == 0
        formats = [".xlsx"] if scope == "samples" else [".csv", ".xlsx"]
        assert panel.locator("input[type=file]").evaluate_all(
            "els => els.map(e => e.accept)") == formats
        for action in ("import", "export"):
            assert panel.locator("button[value=" + action + "]").count() == len(formats)
        print("OK", scope)

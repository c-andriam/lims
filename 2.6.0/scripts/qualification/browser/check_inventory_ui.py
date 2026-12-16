"""Run with an authenticated Playwright Page on the synthetic QA site only."""


def check_inventory(page):
    if not page.url.startswith("http://127.0.0.1:18081/senaite/"):
        raise ValueError("Local QA tunnel required")
    if not page.get_by_text("Recette · données fictives", exact=True).count():
        raise ValueError("Open the synthetic QA dashboard first")
    base = "http://127.0.0.1:18081/senaite/"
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
            stock.locator("summary").first.click()
            assert stock.locator("button[value=import]").is_visible()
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
    page.set_viewport_size({"width": 1440, "height": 900})
    assert page.goto(base + "clients/client-1/QAT-0001").status == 200
    for scope in ("lab", "field", "samples"):
        panel = page.locator("#trimeta-import-" + scope)
        panel.locator("summary").click()
        assert panel.locator("p").count() == 0
        formats = [".xlsx"] if scope == "samples" else [".csv", ".xlsx"]
        assert panel.locator("input[type=file]").evaluate_all(
            "els => els.map(e => e.accept)") == formats
        for action in ("import", "export"):
            assert panel.locator("button[value=" + action + "]").count() == len(formats)
        print("OK", scope)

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
        if tab in ("places", "supply"):
            name, first, second = (("place", "Paillasse", "Placard 1") if tab == "places"
                                   else ("pack", "Emballage", "Flacon"))
            field = stock.locator("input.stock-combo[name=" + name + "]")
            field.click()
            menu = page.locator(".trimeta-stock-options:visible")
            menu.wait_for()
            assert menu.bounding_box()["width"] == field.bounding_box()["width"] == 250
            assert field.bounding_box()["height"] == 31
            field.press("ArrowDown")
            field.press("Enter")
            assert field.input_value() == first
            field.fill("Essai fictif libre")
            field.press("Tab")
            assert field.input_value() == "Essai fictif libre"
            field.click()
            menu.locator("li").nth(1).click()
            assert field.input_value() == second
        if tab == "list":
            assert stock.locator("input[name=search]:visible").bounding_box()["width"] == 250
            assert stock.locator("select[name=family]").bounding_box()["width"] == 200
            assert stock.locator(".stock-items thead th").count() == 9
            stock.locator("summary").first.click()
            assert stock.locator("button[value=import]").is_visible()
            assert "8,5 L" in stock.inner_text()
            for summary in stock.locator(".stock-details summary").all():
                summary.click()
            assert "Stock initial" in stock.inner_text()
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

import os
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

BASE=os.getenv("FLOATCHAT_TEST_URL","http://127.0.0.1:8050")


@pytest.mark.browser
@pytest.mark.parametrize("size",[(1440,900),(1024,768),(390,844)])
def test_workspace(size):
    with sync_playwright() as p:
        options={"headless":True}
        if exe:=os.getenv("CHROME_EXECUTABLE"):
            options["executable_path"]=exe
        browser=p.chromium.launch(**options)
        page=browser.new_page(viewport={"width":size[0],"height":size[1]},accept_downloads=True)
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.goto(BASE+"#workspace",wait_until="domcontentloaded")
        expect(page.locator("#result-title")).to_have_text("Temperature",timeout=20000)
        assert page.locator("body").evaluate("e=>e.scrollWidth")<=size[0]
        expect(page.get_by_role("button",name="↓ Export")).to_be_enabled()
        if size[0] == 1440:
            page.get_by_role("button",name=re.compile(r"February 2019.*75–100 m")).click()
            expect(page.get_by_role("heading",name="75–100 m · 3 profiles")).to_be_visible()
        if size[0]<720:
            page.locator('#mobile-nav button[data-mobile="ask"]').click()
        field=page.get_by_role("textbox",name="Ask about the ocean")
        field.fill("Now show salinity for the same area")
        field.press("Enter")
        expect(page.locator("#result-title")).to_have_text("Practical salinity",timeout=20000)
        page.get_by_role("tab",name="Table").click()
        expect(page.get_by_role("table")).to_be_visible()
        page.get_by_role("button",name="Next",exact=True).click()
        expect(page.get_by_text("13–24 of",exact=False)).to_be_visible()
        page.get_by_role("button",name="↓ Export").click()
        with page.expect_download() as download:
            page.get_by_role("button",name="NetCDF subset",exact=True).click()
        assert Path(download.value.path()).read_bytes().startswith(b"CDF")
        page.get_by_role("button",name="Close dialog").click()
        page.get_by_role("button",name="Coordinates",exact=True).click()
        expect(page.get_by_role("dialog")).to_be_visible()
        for label,value in [("West longitude","76"),("South latitude","20"),("East longitude","79"),("North latitude","22")]:
            page.get_by_label(label).fill(value)
        page.get_by_role("button",name="Preview bounds").click()
        page.get_by_role("button",name="Apply area").click()
        expect(page.get_by_text("No observations for these filters")).to_be_visible(timeout=20000)
        page.get_by_role("button",name="Restore previous").click()
        expect(page.locator("#result-title")).to_have_text("Practical salinity")
        assert not errors
        browser.close()


@pytest.mark.browser
def test_readable_results():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROME_EXECUTABLE"))
        page = browser.new_page()
        page.goto(BASE+"#workspace")
        expect(page.locator(".reading-stats select")).to_be_visible(timeout=20000)
        page.locator(".reading-stats select").select_option("3")
        expect(page.locator(".evidence h3")).to_contain_text("75–100 m")
        page.get_by_text("Clear depth highlight").click()
        page.locator('[data-tab="profile"]').click()
        page.locator(".evidence select").select_option("5")
        expect(page.locator(".picked-reading")).to_have_count(1)
        page.locator('[data-tab="time"]').click()
        cell = page.locator(".chart rect[role=button]").first
        day = cell.get_attribute("aria-label")[:10]
        cell.press("Enter")
        page.get_by_text("View these rows").click()
        expect(page.locator("tbody tr")).not_to_have_count(0)
        from datetime import date
        stamp = date.fromisoformat(day).strftime("%d %b %Y").lstrip("0")
        for row in page.locator("tbody tr").all():
            expect(row.locator("td").nth(1)).to_contain_text(stamp)
        page.locator('[data-tab="sources"]').click()
        expect(page.locator("#result-body")).to_contain_text("How the readings were checked")
        browser.close()


@pytest.mark.browser
def test_saved_theme_and_chart_state():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROME_EXECUTABLE"))
        page = browser.new_page(color_scheme="dark")
        page.goto(BASE+"#workspace")
        toggle = page.get_by_role("button", name="Dark mode")
        expect(toggle).to_have_attribute("aria-pressed", "true")
        expect(page.locator(".reading-stats select")).to_be_visible(timeout=20000)
        page.locator('[data-tab="table"]').click()
        expect(page.locator("tbody")).to_be_visible()
        first = page.locator("tbody tr").first.inner_text()
        toggle.press("Enter")
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        assert page.locator("tbody tr").first.inner_text() == first
        page.reload()
        expect(toggle).to_have_attribute("aria-pressed", "false")
        page.set_viewport_size({"width": 390, "height": 844})
        toggle.click()
        page.reload()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        assert page.evaluate("document.body.scrollWidth") <= 390
        browser.close()


@pytest.mark.browser
@pytest.mark.parametrize("width", [1440, 390])
def test_guided_workspace(width):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROME_EXECUTABLE"))
        page = browser.new_page(viewport={"width":width, "height":844})
        page.goto(BASE+"#workspace")
        expect(page.locator("#start-tour")).to_be_enabled(timeout=20000)
        page.locator("#focus-map").press("Enter")
        expect(page.locator("#map-wrap")).to_have_css("height","844px")
        page.keyboard.press("Escape")
        expect(page.locator("#focus-map")).to_have_attribute("aria-pressed","false")
        page.locator("#help").click()
        page.get_by_text("Start guided tour",exact=True).click()
        for marker in [".comparison", ".r3d-point", ".lab-values", ".lab-detail h3", ".prose"]:
            expect(page.locator("#result-body "+marker).first).to_be_visible()
            assert page.evaluate("document.body.scrollWidth") <= width
            page.locator("#walkthrough .primary").click()
        expect(page.locator("#walkthrough")).to_be_hidden()
        browser.close()

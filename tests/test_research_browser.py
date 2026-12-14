import os

import pytest
from playwright.sync_api import expect, sync_playwright


@pytest.mark.browser
def test_research_browser(tmp_path):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROME_EXECUTABLE"))
        page = browser.new_page()
        page.goto(os.getenv("FLOATCHAT_TEST_URL", "http://127.0.0.1:8050")+"#workspace")
        expect(page.locator("#export")).to_be_enabled(timeout=30000)
        page.locator('[data-tab="research"]').click()
        lab = page.locator(".research-lab")
        expect(lab.locator(".lab-values")).to_be_visible()
        lab.get_by_text("Temperature × salt").click()
        slider = lab.get_by_label("Water sample depth")
        slider.press("Home")
        first = lab.locator("output").inner_text()
        slider.press("End")
        expect(lab.locator("output")).not_to_have_text(first)
        expect(lab.locator(".lab-values")).to_contain_text("PSS-78")
        with page.expect_download() as download:
            lab.get_by_text("Download profile CSV").click()
        download.value.save_as(tmp_path / "profile.csv")
        content = (tmp_path / "profile.csv").read_text()
        assert '"TEMP"' in content and '"PSAL"' in content
        lab.get_by_text("Seabed core").click()
        lab.get_by_role("button", name="Unit III", exact=True).click()
        expect(lab.locator("h3")).to_have_text("Claystone and chalk")
        expect(lab.locator("select")).to_be_hidden()
        page.locator('[data-tab="compare"]').click()
        expect(page.locator("#export")).to_be_visible()
        browser.close()

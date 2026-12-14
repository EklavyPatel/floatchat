import json
import os
from pathlib import Path

import pytest


def test_context_grids_are_bounded():
    grids = json.loads(Path("apps/web/assets/noaa.json").read_text())
    for key, item in grids.items():
        assert len(key) == 24 and len(item["grid"]) == 121
        assert all(-12000 < x < 9000 for x in item["grid"])
        sst = item["sst"]
        if sst:
            assert -3 < sst["value"] < 45
            for i, name in enumerate(("lat", "lon")):
                assert abs(sst[name] - (item["origin"][i]+1)) < .14


@pytest.mark.browser
def test_expedition(tmp_path):
    from playwright.sync_api import sync_playwright, expect
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROME_EXECUTABLE"))
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(os.getenv("FLOATCHAT_TEST_URL", "http://127.0.0.1:8050")+"#workspace")
        page.locator("#dive-launch").click(timeout=60000)
        expect(page.locator("#deep-scene")).to_be_visible()
        page.locator("#cast-type").select_option("PSAL")
        expect(page.locator("#readout")).to_contain_text("PSS-78")
        old = page.locator("#depth-now").inner_text()
        page.locator("#dive-slider").press("End")
        expect(page.locator("#depth-now")).not_to_have_text(old)
        page.locator("#extent-dive").click()
        expect(page.locator("#dive-foot")).to_contain_text("ETOPO1")
        page.locator("#present-x").click()
        page.locator("#brief-tab").click()
        expect(page.locator("#band-summary")).to_contain_text("depth bands assessed")
        expect(page.locator("#band-check option").nth(1)).to_be_attached()
        page.locator("#band-check").select_option(index=1)
        expect(page.locator("#screen-value")).to_contain_text("25–50 m")
        page.locator("#brief-language").select_option("gu-IN")
        expect(page.locator("#findings")).to_contain_text("તાપમાન")
        page.locator("#brief-language").select_option("ta-IN")
        expect(page.locator("#findings")).to_contain_text("வெப்பநிலை")
        page.locator("#brief-language").select_option("hi-IN")
        expect(page.locator("#findings")).to_contain_text("तापमान")
        with page.expect_download(timeout=60000) as result:
            page.locator("#report-pdf").click()
        result.value.save_as(tmp_path / "research.pdf")
        assert (tmp_path / "research.pdf").read_bytes().startswith(b"%PDF")
        page.set_viewport_size({"width":390, "height":844})
        assert page.locator("#expedition").evaluate("el => el.scrollWidth <= el.clientWidth")
        page.keyboard.press("Escape")
        expect(page.locator("#expedition")).not_to_be_visible()
        browser.close()

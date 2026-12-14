import os
from contextlib import contextmanager

import pytest
from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("FLOATCHAT_TEST_URL", "http://127.0.0.1:8050")


@contextmanager
def launch_page(size):
    with sync_playwright() as p:
        options = {"headless": True}
        if exe := os.getenv("CHROME_EXECUTABLE"):
            options["executable_path"] = exe
        browser = p.chromium.launch(**options)
        page = browser.new_page(viewport={"width": size[0], "height": size[1]})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            yield page, errors
        finally:
            browser.close()


def apply_coordinates(page, west, south, east, north):
    page.get_by_role("button", name="Coordinates", exact=True).click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_be_visible()
    for label, value in [
        ("West longitude", west),
        ("South latitude", south),
        ("East longitude", east),
        ("North latitude", north),
    ]:
        dialog.get_by_label(label).fill(str(value))
    dialog.get_by_role("button", name="Preview bounds").click()
    expect(dialog).to_be_hidden()
    page.get_by_role("button", name="Apply area").click()


@pytest.mark.browser
@pytest.mark.parametrize("size", [(1440, 900), (390, 844)], ids=["desktop", "mobile"])
def test_3d_globe_and_region_workflow(size):
    with launch_page(size) as (page, errors):
        page.goto(BASE+"#workspace", wait_until="domcontentloaded")
        expect(page.locator("#result-title")).to_have_text("Temperature", timeout=20000)
        if size[0] >= 720:
            expect(page.locator("#dataset-title")).to_have_text("Argo GDAC archive")
        assert page.locator("body").evaluate("e => e.scrollWidth") <= size[0]

        globe_btn = page.get_by_role("button", name="3D Globe", exact=True)
        flat_btn = page.get_by_role("button", name="2D Map", exact=True)
        world_btn = page.get_by_role("button", name="Show whole Earth", exact=True)
        map_wrap = page.locator("#map-wrap")
        globe_canvas = page.locator("#globe-imagery")

        expect(globe_btn).to_be_enabled(timeout=15000)
        expect(globe_btn).to_have_attribute("aria-pressed", "true")
        expect(flat_btn).to_have_attribute("aria-pressed", "false")
        expect(map_wrap).to_have_attribute("data-projection", "globe")
        expect(globe_canvas).to_be_visible()
        expect(world_btn).to_be_visible()
        expect(page.locator("#map-attribution")).to_contain_text("NASA Blue Marble")

        flat_btn.click()
        expect(flat_btn).to_have_attribute("aria-pressed", "true")
        expect(globe_btn).to_have_attribute("aria-pressed", "false")
        expect(map_wrap).to_have_attribute("data-projection", "map")
        expect(globe_canvas).to_be_hidden()
        expect(world_btn).to_be_hidden()
        expect(page.locator("#map-attribution")).to_contain_text("Natural Earth")

        globe_btn.click()
        expect(globe_btn).to_have_attribute("aria-pressed", "true")
        expect(map_wrap).to_have_attribute("data-projection", "globe")
        expect(globe_canvas).to_be_visible()
        expect(world_btn).to_be_visible()

        camera_pos = page.locator("#camera-position")
        expect(camera_pos).not_to_have_text("")
        initial_camera = camera_pos.inner_text()

        map_svg = page.locator("#map")
        box = map_svg.bounding_box()
        assert box is not None
        cx = box["x"] + box["width"] / 2
        cy = box["y"] + box["height"] / 2
        page.mouse.move(cx, cy)
        page.mouse.down()
        page.mouse.move(cx + 80, cy - 35, steps=6)
        page.mouse.up()
        expect(camera_pos).not_to_have_text(initial_camera)

        grid_path = page.locator("#map path.globe-grid.equator")
        before_zoom_d = grid_path.get_attribute("d")
        assert before_zoom_d
        page.get_by_role("button", name="Zoom in", exact=True).click()
        expect(grid_path).not_to_have_attribute("d", before_zoom_d)

        after_zoom_d = grid_path.get_attribute("d")
        world_btn.click()
        expect(camera_pos).to_have_text(initial_camera)
        expect(grid_path).not_to_have_attribute("d", after_zoom_d)

        page.get_by_role("button", name="Reset map extent", exact=True).click()
        expect(camera_pos).to_have_text(initial_camera)

        apply_coordinates(page, 52, 8, 76, 25)
        expect(page.get_by_role("button", name="Clear selection")).to_be_visible(timeout=20000)

        page.get_by_role("tab", name="◇ 3D Region").click()
        region = page.get_by_role("region", name="3D regional cutaway")
        expect(region).to_be_visible(timeout=15000)
        expect(region.locator(".r3d-subtitle")).to_contain_text("Selected area")
        expect(region.locator(".r3d-scene")).to_be_visible()

        top_view = region.get_by_role("button", name="Top view", exact=True)
        reset_angle = region.get_by_role("button", name="Reset angle", exact=True)
        expect(top_view).to_have_attribute("aria-pressed", "false")
        top_view.click()
        expect(top_view).to_have_attribute("aria-pressed", "true")
        reset_angle.click()
        expect(top_view).to_have_attribute("aria-pressed", "false")

        status = region.locator(".r3d-status")
        expect(status).not_to_have_text("Loading slice evidence…", timeout=15000)
        expect(status).to_contain_text("reading", timeout=15000)
        expect(region.locator(".r3d-point").first).to_be_visible()
        expect(region.locator(".r3d-ramp")).to_be_visible()

        depth_output = region.locator(".r3d-depth-output")
        initial_depth = depth_output.inner_text()
        slider = region.get_by_role("slider", name="Depth slice")
        expect(slider).to_be_enabled()
        slider.fill("2")
        expect(depth_output).not_to_have_text(initial_depth)
        expect(status).not_to_have_text("Loading slice evidence…", timeout=15000)

        # Ensure a slice with readings is selected before inspecting profile evidence
        if region.locator(".r3d-point").count() == 0:
            slider.fill("0")
            expect(status).not_to_have_text("Loading slice evidence…", timeout=15000)
            expect(region.locator(".r3d-point").first).to_be_visible(timeout=15000)

        reading_select = region.get_by_label("Inspect a reading")
        expect(reading_select).to_be_visible()
        reading_select.select_option(index=1)
        expect(region.locator(".r3d-selected-value")).to_be_visible()
        region.get_by_role("button", name="Open float profile", exact=True).click()

        inspector = page.get_by_role("region", name="Profile inspector")
        expect(inspector).to_be_visible(timeout=15000)
        expect(inspector).to_contain_text("WMO")
        assert page.locator("body").evaluate("e => e.scrollWidth") <= size[0]

        apply_coordinates(page, 76, 20, 79, 22)
        expect(page.get_by_text("No observations for these filters")).to_be_visible(timeout=20000)
        page.get_by_role("button", name="Restore previous").click()
        expect(page.locator("#result-title")).to_have_text("Temperature", timeout=20000)

        assert not errors

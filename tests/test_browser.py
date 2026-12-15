"""Run the packaged web app over HTTP, including a subdirectory like GitHub Pages."""

import os
import shutil
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import pytest
from playwright.sync_api import expect, sync_playwright
from threadpoolctl import threadpool_limits

from deposit.data import FEATURES, ROOT, load_data
from deposit.model import pipeline, splits

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    parent = tmp_path_factory.mktemp("site")
    shutil.copytree(ROOT / "docs", parent / "term-deposit-prediction")
    handler = partial(SimpleHTTPRequestHandler, directory=str(parent))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/term-deposit-prediction/"
        finally:
            server.shutdown()
            worker.join()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        engine = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        yield engine
        engine.close()


@pytest.fixture
def page(browser, site):
    page = browser.new_page()
    errors = []
    requests = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: requests.append(request.url))
    page.on(
        "response", lambda response: errors.append(response.url) if response.status >= 400 else None
    )
    page.goto(site)
    expect(page.locator("#probability")).to_have_text("53.7%")
    yield page
    page.close()
    assert not errors
    assert all(url.startswith(site) and "?" not in url for url in requests)


def test_browser_matches_sklearn(page):
    """Check every in-domain record against an independent refit, including boundary values."""
    data = load_data()
    x, y = data[FEATURES], data.y.eq("yes")
    train, _ = next(splits(x, y))
    dev = x.iloc[train]
    sample = x[x.euribor3m.between(dev.euribor3m.min(), dev.euribor3m.max())]
    with threadpool_limits(limits=1):
        expected = pipeline().fit(dev, y.iloc[train]).predict_proba(sample)[:, 1]
    observed = page.evaluate(
        """async rows => {
            const {score} = await import('./score.js');
            const {model} = await (await fetch('model.json')).json();
            return rows.map(row => score(model, row).probability);
        }""",
        sample.to_dict("records"),
    )
    np.testing.assert_allclose(observed, expected, rtol=0, atol=1e-7)


def test_compare_edit_and_reset(page):
    page.click("#pin")
    page.click("#examples")
    page.click('[data-preset="2"]')
    expect(page.locator("#probability")).to_have_text("1.0%")
    expect(page.locator("#difference")).to_contain_text("below")
    page.click("#expand")
    expect(page.locator(".driver")).to_have_count(6)
    page.click("#increase")
    expect(page.locator("#attempt")).to_have_value("4")
    page.click("#decrease")
    expect(page.locator("#attempt")).to_have_value("3")
    page.locator('[name="month"]').select_option("apr")
    expect(page.locator("#warning")).to_be_visible()
    page.locator("#rate-slider").press("Home")
    expect(page.locator("#rate")).to_have_value("0.634")
    page.click("#clear")
    expect(page.locator("#comparison")).to_be_hidden()
    page.click("#reset")
    expect(page.locator("#probability")).to_have_text("53.7%")
    expect(page.locator("#warning")).to_be_hidden()
    page.get_by_text("Telephone", exact=True).first.click()
    expect(page.locator("#probability")).not_to_have_text("53.7%")


def test_invalid_input_never_shows_a_stale_prediction(page):
    for selector, value in [
        ("#rate", ""),
        ("#rate", "5.01"),
        ("#rate", "1.2345"),
        ("#attempt", "1.5"),
        ("#attempt", "0"),
        ("#attempt", "57"),
    ]:
        page.fill(selector, value)
        expect(page.locator("#error")).to_be_visible()
        expect(page.locator("#probability")).to_have_text("—")
        expect(page.locator("#pin")).to_be_disabled()
        page.click("#reset")
        expect(page.locator("#error")).to_be_hidden()


def test_reports_and_thresholds(page):
    page.click('nav a[href="#insights"]')
    expect(page.locator("#historical")).to_contain_text("41,176")
    page.select_option("#filter", "telephone")
    page.select_option("#group", "poutcome")
    expect(page.locator("#segments tr")).to_have_count(3)
    expect(page.locator("#historical")).not_to_contain_text("41,176")
    page.click('nav a[href="#report"]')
    # The report is pre-rendered while hidden. Wait for the hash change before typing.
    threshold = page.locator("#threshold")
    expect(threshold).to_be_visible()
    expect(page.locator("#returns")).to_contain_text("346 of 933")
    threshold.focus()
    expect(threshold).to_be_focused()
    threshold.press("End")
    expect(threshold).to_have_value("100")
    expect(page.locator("#returns")).to_contain_text("0 of 933")
    expect(page.locator("#returns")).not_to_contain_text("NaN")
    with page.expect_download() as info:
        page.click("a[download]")
    assert info.value.suggested_filename == "model.json"
    page.go_back()
    expect(page.locator("#insights")).to_be_visible()


def test_responsive_navigation_and_theme(page):
    page.keyboard.press("Tab")
    expect(page.locator(".skip")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("main")).to_be_focused()
    page.click("#theme")
    expect(page.locator("body")).to_have_class("dark")
    for width in (320, 390, 768, 860, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 860})
        for route in ["predictor", "insights", "report"]:
            page.click(f'nav a[href="#{route}"]')
            expect(page.locator("#" + route)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth") <= width, (width, route)


def test_model_load_failure(browser, site):
    page = browser.new_page()
    page.route("**/model.json", lambda route: route.abort())
    page.goto(site)
    expect(page.locator("#loading")).to_contain_text("Could not load")
    expect(page.locator("#predictor")).to_be_hidden()
    page.close()

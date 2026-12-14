from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    page.goto("http://127.0.0.1:8000/")
    expect(page.locator("#overview")).to_be_visible()
    assert page.locator(".sidebar").bounding_box()["x"] > page.locator("main").bounding_box()["x"]
    page.locator("#overviewSample").click()
    expect(page.locator("#results")).to_be_visible(timeout=20000)
    expect(page.locator("#analytics .riskrow")).to_have_count(3)
    page.locator(".riskfilter").select_option("High")
    for card in page.locator("#findings .finding:visible").all():
        expect(card.locator(".severity")).to_have_text("High")
    page.locator(".nav[data-page=overview]").click()
    expect(page.locator("#overviewAnalytics .stat")).to_have_count(4)
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator(".nav[data-page=compare]").click()
    expect(page.locator("#compare")).to_be_visible()
    browser.close()

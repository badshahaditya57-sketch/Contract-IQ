from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    page.goto("http://127.0.0.1:8000/")
    expect(page.locator("#overview")).to_be_visible()
    # Outer page scrollbar is hidden, without disabling page scrolling.
    assert page.evaluate("getComputedStyle(document.documentElement).scrollbarWidth") == "none"
    assert page.evaluate("document.documentElement.scrollHeight > innerHeight")
    page.evaluate("window.scrollTo(0, 400)")
    assert page.evaluate("window.scrollY") > 0
    page.evaluate("window.scrollTo(0, 0)")
    # Sidebar navigation remains a separate, scrollable region.
    assert page.locator(".sidebar nav").evaluate("e => getComputedStyle(e).overflowY") in ("auto", "scroll")

    assert page.locator(".sidebar").bounding_box()["x"] > page.locator("main").bounding_box()["x"]
    assert page.locator(".sidefoot").count() == 0
    assert page.locator(".sidebar .nav").count() == 8
    assert page.locator(".sidebar .nav").last.bounding_box()["y"] > page.locator(".sidebar .nav").first.bounding_box()["y"] + 325
    # The expanded homepage must use actual, explicitly labeled demo API data.
    expect(page.locator("#ovDataLabel")).to_have_text("FICTIONAL SAMPLE")
    expect(page.locator("#ovMetricGrid .ov-metric")).to_have_count(4, timeout=20000)
    expect(page.locator("#ovPriorityQueue .ov-priority-item").first).to_be_visible()
    expect(page.locator("#ovCommercialTerms .ov-commercial-item")).to_have_count(3)
    expect(page.locator(".ov-step")).to_have_count(4)
    # A dashboard shortcut must activate a real screen and its dataset.
    page.locator("#ovOpenFinance").click()
    expect(page.locator("#financeContent .stat")).to_have_count(3, timeout=20000)
    page.locator(".nav[data-page=overview]").click()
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

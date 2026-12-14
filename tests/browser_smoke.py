from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    page.goto("http://127.0.0.1:8000/")
    expect(page.locator("#overview")).to_be_visible()
    # Restore the NORMAL browser/page scrollbar on the far right.
    assert page.evaluate("getComputedStyle(document.documentElement).overflowY") == "auto"
    assert page.evaluate("getComputedStyle(document.documentElement).scrollbarWidth") == "auto"
    assert page.evaluate("document.documentElement.scrollHeight > innerHeight")
    assert page.evaluate("window.innerWidth - document.documentElement.clientWidth >= 0")
    page.evaluate("window.scrollTo(0, 420)")
    assert page.evaluate("window.scrollY") > 0
    assert page.locator("main").evaluate("e => getComputedStyle(e).overflowY") == "visible"
    page.evaluate("window.scrollTo(0, 0)")

    # No forced or visible scrollbar in the tab sidebar at standard desktop size.
    assert page.locator(".sidebar nav").evaluate("e => getComputedStyle(e).overflowY") == "auto"
    assert page.locator(".sidebar nav").evaluate("e => getComputedStyle(e).scrollbarWidth") == "none"
    assert page.locator(".sidebar nav").evaluate("e => getComputedStyle(e).scrollbarGutter") == "auto"
    assert page.locator(".sidebar nav").evaluate("e => e.scrollHeight <= e.clientHeight + 1")
    assert page.locator(".sidebar .nav").last.bounding_box()["y"] + page.locator(".sidebar .nav").last.bounding_box()["height"] <= 900

    # Short screens still allow the tab list to scroll without a visible track.
    page.set_viewport_size({"width": 1280, "height": 560})
    assert page.locator(".sidebar nav").evaluate("e => e.scrollHeight > e.clientHeight")
    page.locator(".sidebar nav").evaluate("e => e.scrollTop = e.scrollHeight")
    assert page.locator(".sidebar nav").evaluate("e => e.scrollTop > 0")
    page.locator(".sidebar nav").evaluate("e => e.scrollTop = 0")
    page.set_viewport_size({"width": 1440, "height": 900})
    page.locator(".nav[data-page=overview]").click()
    assert page.evaluate("window.scrollY") == 0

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
    expect(page.locator("#ciOcrLanguage")).to_be_visible()
    expect(page.locator("#ciOcrQuality")).to_be_hidden()
    assert page.locator("#ciOcrLanguage option").count() == 3
    expect(page.locator("#ciLegalSearch")).to_be_visible()
    assert page.locator("#ciLegalQuery").input_value() == ""
    page.locator("#ciLegalQuery").fill("indemnity")
    page.locator("#ciLegalSearch").click()
    expect(page.locator("#ciLegalResults .ci-law-entry").first).to_be_visible(timeout=12000)
    expect(page.locator("#ciLegalResults")).to_contain_text("India Code")
    expect(page.locator("#ciRagCoverage")).to_contain_text("sections", timeout=10000)
    page.locator("#ciLegalQuery").fill("What does section 74 say about contractual penalties?")
    page.locator("#ciRagAsk").click()
    expect(page.locator("#ciRagAnswer")).to_contain_text("Section 74", timeout=15000)
    expect(page.locator("#ciRagAnswer")).not_to_contain_text("Section 147")
    expect(page.locator("#ciRagAnswer .ci-law-entry").first).to_be_visible()
    expect(page.locator("#ciRagAnswer")).to_contain_text("India Code")
    expect(page.locator("#ciAiConsent")).not_to_be_checked()
    assert page.locator("#ciExplain").is_disabled()
    expect(page.locator("#ciOcrAvailability")).not_to_contain_text("Checking", timeout=12000)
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

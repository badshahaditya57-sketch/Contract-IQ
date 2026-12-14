from pathlib import Path
from playwright.sync_api import sync_playwright, expect

out = Path("browser-preview")
out.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
    page.goto("http://127.0.0.1:8000/")
    video = page.locator("#heroVideo")
    page.wait_for_function("document.querySelector('#heroVideo').readyState >= 2 && document.querySelector('#heroVideo').currentTime > 0.2", timeout=20000)
    assert video.evaluate("v => v.muted && v.loop && !v.paused && v.videoWidth > 0")
    page.screenshot(path=str(out / "01-homepage.png"))
    page.locator("#videoToggle").click()
    assert video.evaluate("v => v.paused")
    page.locator("#videoToggle").click()
    page.wait_for_function("!document.querySelector('#heroVideo').paused")
    page.locator("#overviewSample").click()
    expect(page.locator("#results")).to_be_visible(timeout=20000)
    page.wait_for_timeout(600)
    page.screenshot(path=str(out / "02-analytics.png"))
    page.locator("#results").screenshot(path=str(out / "03-full-analysis.png"))
    page.locator(".nav[data-page=overview]").click()
    page.screenshot(path=str(out / "04-overview-after-analysis.png"), full_page=True)
    (out / "verification.txt").write_text("MP4 decoded; muted autoplay, loop flag, pause and resume verified. Sample analysis rendered.\n")
    assert page.locator(".nav").count() == 8
    assert page.locator("#riskDashboard").count() == 0
    for section in ["risk", "finance", "reports", "settings", "compare", "guide"]:
        page.locator(f'.nav[data-page="{section}"]').click()
        expect(page.locator(f"#{section}")).to_be_visible()
        if section == "risk":
            page.locator("#riskContent details summary").first.click()
            expect(page.locator("#riskContent details").first).to_have_attribute("open", "")
        if section == "finance":
            expect(page.locator("#financeContent .stat")).to_have_count(3)
        if section == "reports":
            with page.expect_download() as download:
                page.get_by_role("button", name="Download analysis summary").click()
            assert download.value.suggested_filename == "contractiq-analysis.json"
        if section == "settings":
            page.locator("#compactMode").check()
            assert page.locator("body").evaluate("b => b.classList.contains('compact-workspace')")
        page.screenshot(path=str(out / f"section-{section}.png"))
    browser.close()

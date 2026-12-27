"""Optional local synthetic demo capture. Use a fresh temporary server on 8912."""
from pathlib import Path
from tempfile import gettempdir
from playwright.sync_api import sync_playwright

with sync_playwright() as engine:
    browser = engine.chromium.launch(channel="msedge", slow_mo=500)
    out = Path(gettempdir()) / "veyra-signal-demo"
    page = browser.new_page(record_video_dir=out, viewport=dict(width=1280, height=850),
                            record_video_size=dict(width=1280,height=850))
    external = []
    def local_only(route):
        if route.request.url.startswith("http://127.0.0.1:8912/"):
            route.continue_()
        else:
            external.append(route.request.resource_type)
            route.abort()
    page.route("**/*", local_only)
    page.goto("http://127.0.0.1:8912/")
    page.click("#guided")
    page.click("#quick-tour")
    page.select_option("#scenario-select","metadata_substitution")
    for action in [None,"#run-scenario",None,".demo-reveal","#mode-select","#run-monitor",
                   None,None,"#export-evidence","#verify-export",None]:
        if action == "#mode-select":
            page.select_option(action,"degraded_quality")
        elif action:
            page.click(action)
        page.click("#tour-next")
    page.click("#tamper-export")
    page.wait_for_selector('#global-status:text("Altered copy rejected")')
    page.locator("#global-status").scroll_into_view_if_needed()
    assert not external, external
    page.context.close()
    print(page.video.path())
    browser.close()

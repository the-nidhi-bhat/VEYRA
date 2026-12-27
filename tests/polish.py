"""Use a temporary synthetic server on port 8924."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

out = Path("docs/polish")
out.mkdir(exist_ok=True)
before = "before" in sys.argv
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = b.new_page(reduced_motion="reduce")
    p.set_default_timeout(9000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda m: errors.append(m.text) if m.type=="error" else None)
    p.on("requestfailed", lambda r: errors.append(r.url))
    p.on("response", lambda r: errors.append(r.status) if r.status>=400 else None)
    p.goto("http://127.0.0.1:8924/",wait_until="networkidle")
    click = p.click
    def shot(name):
        p.screenshot(path=out/(("before-" if before else "")+name+".jpg"),quality=83)
    for width in ([1440] if before else [1440,360,390,768,1024,1920]):
        p.set_viewport_size(dict(width=width,height=960))
        for theme in ("dark","light"):
            if p.get_attribute("html","data-theme")!=theme:
                click("#theme")
            click(".brand")
            assert p.evaluate("""() => {
                const css=getComputedStyle(document.documentElement);
                const luminance = key => {
                  const probe=document.createElement("div");
                  probe.style.color=css.getPropertyValue(key);
                  document.body.append(probe);
                  const rgb=getComputedStyle(probe).color.match(/[0-9]+/g).map(Number);
                  probe.remove();
                  return [0,2,4].reduce((sum,i)=>{
                    const v=rgb[i/2]/255;
                    return sum+[.2126,.7152,.0722][i/2]*(v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
                  },0);
                };
                return ["--muted","--teal","--ink"].every(fg=>
                  ["--surface-soft","--surface","--surface-raised","--canvas"].every(bg=>{
                    const a=luminance(fg),b=luminance(bg);
                    return (Math.max(a,b)+.05)/(Math.min(a,b)+.05)>=4.5;
                  }));
            }""")
            if width in (1440,360):
                shot(f"{theme}-{width}-hero")
            click(".tools [data-go=overview]")
            for panel in ("monitoring","overview","investigation","evidence","judge-demo"):
                click(f"[data-panel={panel}]")
                p.wait_for_selector("#"+panel)
                if not before and width==1440 and panel=="monitoring":
                    assert p.is_hidden("#model-name")
                    click("#advanced summary")
                    p.fill("#model-name"," ")
                    assert p.get_attribute("#model-name","aria-invalid")=="true"
                    p.fill("#model-name","DEMO-MOCK")
                    click("#advanced summary")
                if width==1440 and panel=="monitoring":
                    for mode in ("normal","degraded_quality"):
                        p.select_option("#mode-select",mode)
                        click("#run-monitor")
                        p.wait_for_selector("#run-monitor:enabled")
                    p.wait_for_selector("#alert-list .alert-card",state="attached")
                if width==1440 and panel=="evidence":
                    click("#export-evidence")
                    click("#verify-export")
                    p.wait_for_selector('#global-status:text("Signed evidence verifies")')
                    if not before:
                        for code, label in [("SIGNATURE_INVALID","Invalid signature"),("CHAIN_INVALID","Chain integrity failed")]:
                            p.route("**/api/evidence/verify",lambda route:route.fulfill(json={"verified":False,"code":code}))
                            click("#verify-export")
                            p.get_by_text(label,exact=False).first.wait_for()
                            assert p.locator("#integrity.rejected").count()==1
                            p.unroute("**/api/evidence/verify")
                        click("#verify-export")
                        p.wait_for_selector("#integrity.verified")
                    click("#tamper-export")
                    p.wait_for_selector('#global-status:text("Altered copy rejected")')
                if width==1440 and panel=="judge-demo":
                    p.select_option("#scenario-select","metadata_substitution")
                    click("#run-scenario")
                    p.wait_for_selector(".demo-reveal")
                    click(".demo-reveal")
                    p.wait_for_selector("#demo-result a")
                    p.locator(".finding").scroll_into_view_if_needed()
                assert p.evaluate("document.documentElement.scrollWidth")<=width,(panel,width)
                if panel=="overview" and not before:
                    assert "flagged" in p.inner_text("#headline")
                    assert " s" in p.inner_text("#timeline")
                    click("#timeline button")
                    p.wait_for_selector("#drawer")
                    p.keyboard.press("Escape")
                if panel=="judge-demo" and width==1440 and not before:
                    assert p.locator(".demo-bars .sample").count()==8
                if panel!="judge-demo":
                    p.evaluate("scrollTo(0,0)")
                if width in (1440,360):
                    shot(f"{theme}-{width}-{panel}")
    click(".brand")
    p.locator("#guided").focus()
    p.keyboard.press("Enter")
    p.click("#quick-tour")
    p.wait_for_selector("#tour-spotlight")
    p.keyboard.press("Escape")
    assert p.evaluate("document.activeElement.id")=="help"  # Hero is hidden in workspace.
    initial = p.evaluate("innerWidth")
    for _ in range(5):
        p.keyboard.press("Control+Equal")
    print("Zoom viewport",initial,p.evaluate("innerWidth"))
    assert not errors,errors
    print("Polish checks passed")

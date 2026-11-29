# Takes the screenshots of docs/images with Playwright (see make.sh). Arguments: the shots to take.
import os
import sys

from playwright.sync_api import sync_playwright

URL = f"http://127.0.0.1:{os.environ.get('PORT', '8189')}/"
WORK = os.environ["WORK"]
OUT = f"{WORK}/out"
PANEL_WIDTH = 440  # CSS px, screenshots at 2x


def start(p, height=1100, width=1500):
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                              color_scheme="dark", locale="en-US")
    page = ctx.new_page()
    page.goto(URL, wait_until="networkidle")
    page.wait_for_timeout(2500)
    # Any dialog left open (release notes...) would intercept the clicks.
    for _ in range(3):
        if not page.locator("[data-testid=dialog-overlay]").count():
            break
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
    return browser, page


def open_panel(page):
    """Opens the Profiles tab and widens the sidebar to PANEL_WIDTH."""
    page.locator("button[aria-label^='Usage profiles']").first.click()
    try:
        page.wait_for_selector(".cprof", timeout=15000)
    except Exception:
        page.screenshot(path=f"{WORK}/failed.png")
        raise
    page.wait_for_timeout(1500)
    box = page.locator(".cprof").first.bounding_box()
    x, y = box["x"] + box["width"] + 2, 400  # splitter gutter
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(box["x"] + PANEL_WIDTH + 8, y, steps=10)
    page.mouse.up()
    page.wait_for_timeout(500)
    return page.locator(".cprof").first


def card(page, name):
    return page.locator(".cprof .profile").filter(has=page.locator("label.name", has_text=name)).first


def tick(page, name, variant=None):
    card(page, name).locator("label.name input").check()
    if variant:
        card(page, name).locator("label", has_text=variant).first.click()


def shot(locator, name):
    locator.screenshot(path=f"{OUT}/{name}.png")
    print("->", name)


def shot_from(page, panel, top, name):
    """Panel from the top of `top` to its bottom."""
    p, t = panel.bounding_box(), top.bounding_box()
    page.screenshot(path=f"{OUT}/{name}.png",
                    clip={"x": p["x"], "y": t["y"] - 8, "width": p["width"], "height": p["y"] + p["height"] - t["y"] + 8})
    print("->", name)


def load_workflow(page, name):
    data = open(f"{WORK}/{name}").read()
    page.evaluate("async (d) => { await window.app.loadGraphData(JSON.parse(d)); }", data)
    page.wait_for_timeout(2500)


what = set(sys.argv[1:])
with sync_playwright() as p:
    if "overview" in what:
        b, page = start(p, height=2000)
        panel = open_panel(page)
        tick(page, "krea2-styles", "int8")
        page.get_by_role("button", name="Dry-run", exact=True).click()
        page.wait_for_timeout(6000)
        shot(panel, "panel-overview")
        page.get_by_role("button", name="Show the log").click()
        page.wait_for_timeout(500)
        shot_from(page, panel, page.get_by_role("button", name="Sync (1)"), "panel-dryrun")
        b.close()

    if "variants" in what:
        b, page = start(p, height=2000)
        open_panel(page)
        c = card(page, "krea2-styles")
        for v in ("int8", "bf16"):
            c.locator("label", has_text=v).first.click()
        c.get_by_role("button", name="Show what is installed").click()
        page.wait_for_timeout(2500)
        shot(c, "panel-variants")
        b.close()

    if "settings" in what:
        b, page = start(p)
        panel = open_panel(page)
        page.locator(".cprof button[title='Settings']").click()
        page.wait_for_timeout(1500)
        shot(panel, "panel-settings")
        b.close()

    if "editor" in what:
        b, page = start(p, height=1400)
        panel = open_panel(page)
        page.locator(".cprof summary").first.click()
        page.wait_for_timeout(500)
        page.locator(".cprof button:has(.pi-pencil)").first.click()
        page.wait_for_timeout(1500)
        shot(panel, "panel-editor")
        b.close()

    if "uninstall" in what:
        b, page = start(p)
        panel = open_panel(page)
        tick(page, "krea2-styles", "int8")
        page.get_by_role("button", name="Uninstall…").click()
        page.wait_for_timeout(3000)
        shot(panel, "panel-uninstall")
        b.close()

    if "orphans" in what:
        b, page = start(p, height=1300, width=1600)
        open_panel(page)
        page.locator(".cprof button[title='On disk, outside the profiles…']").click()
        page.wait_for_timeout(3000)
        page.get_by_role("button", name="Expand all").click()
        page.wait_for_timeout(800)
        shot(page.locator(".cprof-dialog").last, "panel-orphans")
        b.close()

    if what & {"nodecl", "models"}:
        b, page = start(p, height=1200, width=1700)
        open_panel(page)
        load_workflow(page, "wf-upstream.json")
        if "nodecl" in what:
            shot(page.locator(".cprof .workflow").first, "panel-no-declaration")
        if "models" in what:
            page.locator(".cprof button[title=\"Check the workflow's models…\"]").first.click()
            page.wait_for_timeout(3000)
            dialog = page.locator(".cprof-dialog").last
            shot(dialog, "models-dialog")
            dialog.locator(".switch").get_by_text("bf16").first.click()
            page.wait_for_timeout(2500)
            shot(dialog, "models-dialog-variant")
        b.close()

    if "declared" in what:
        b, page = start(p, height=1200, width=1700)
        open_panel(page)
        load_workflow(page, "wf-declared.json")
        shot(page.locator(".cprof .workflow").first, "panel-workflow")
        page.evaluate("""() => { const n = window.app.graph._nodes.find(n => n.type === 'WorkflowProfiles');
            window.app.canvas.centerOnNode?.(n); window.app.canvas.setDirty(true, true); }""")
        page.wait_for_timeout(1000)
        clip = page.evaluate("""() => { const n = window.app.graph._nodes.find(n => n.type === 'WorkflowProfiles');
            const c = window.app.canvas, r = c.canvas.getBoundingClientRect(), ds = c.ds, title = 30;
            const x = (n.pos[0] + ds.offset[0]) * ds.scale + r.left, y = (n.pos[1] - title + ds.offset[1]) * ds.scale + r.top;
            return {x: x - 16, y: y - 30, width: n.size[0] * ds.scale + 32, height: (n.size[1] + title) * ds.scale + 40}; }""")
        page.screenshot(path=f"{OUT}/node-workflow-profiles.png", clip=clip)
        print("-> node-workflow-profiles")
        b.close()

    if "downloads" in what:
        b, page = start(p, height=1500)
        panel = open_panel(page)
        tick(page, "krea2-styles", "int8")
        page.get_by_role("button", name="Sync (1)").click()
        page.wait_for_selector(".cprof .downloads", timeout=60000)
        page.wait_for_timeout(9000)
        shot_from(page, panel, page.get_by_role("button", name="Sync (1)"), "panel-downloads")
        panel.get_by_role("button", name="Stop", exact=True).click()
        # The interrupted downloads keep their .part; wait for the job to really end.
        for _ in range(60):
            if not page.request.get(URL + "comfy-profiles/sync").json()["running"]:
                break
            page.wait_for_timeout(1000)
        else:
            raise SystemExit("the sync did not stop")
        b.close()


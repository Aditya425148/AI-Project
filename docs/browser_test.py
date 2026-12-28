"""Use only with an isolated demo server."""

import os, uuid
from playwright.sync_api import sync_playwright, expect

base = os.getenv("SAMVAY_URL", "http://127.0.0.1:3011")
with sync_playwright() as p:
    b = p.chromium.launch(
        args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]
    )
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_init_script(
        """window.__tracks=[];const get=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);navigator.mediaDevices.getUserMedia=async x=>{const s=await get(x);window.__tracks.push(...s.getTracks());return s}"""
    )
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: print(m.text[:250]) if m.type == "error" else None)
    page.set_default_timeout(12000)
    page.goto(base)
    page.fill("[name=login]", "demo" + uuid.uuid4().hex[:10])
    page.fill("[name=password]", uuid.uuid4().hex)
    page.click("#register")
    page.wait_for_selector("#welcome-heading")

    def shot(kind):
        for name, w, h in [("desktop", 1440, 900), ("phone", 390, 844)]:
            page.set_viewport_size(dict(width=w, height=h))
            page.wait_for_timeout(500)
            page.screenshot(path="docs/" + kind + "-" + name + ".png")
            rect = page.locator("textarea").bounding_box()
            assert rect["y"] + rect["height"] <= h and rect["width"] > 60, rect
        page.set_viewport_size(dict(width=1440, height=900))

    shot("empty")
    text = "Bhai, main Meerut mein BakeHouse naam ki bakery khol raha hun. Kya registration chahiye?"
    page.fill("textarea", text)
    expect(page.locator("#welcome-heading")).to_be_visible()
    held = []
    page.route("**/api/chat/turns", lambda r: held.append(r), times=1)
    with page.expect_request("**/api/chat/turns") as pending:
        page.keyboard.press("Enter")
        page.keyboard.press("Enter")

    expect(page.locator("#welcome-heading")).to_have_count(0)
    expect(page.locator("article")).to_have_count(1)
    assert len(held) == 1
    held[0].continue_()
    expect(page.get_by_text("Aap bakery", exact=False).first).to_be_visible()
    expect(page.locator("article")).to_have_count(1)
    shot("active")
    page.fill(
        "textarea",
        "Khud banata hun, commercial shop hai, Shop 12. Pehle saal ka expected turnover 15 lakh hai.",
    )
    page.keyboard.press("Enter")
    page.wait_for_selector("input[name=forecast]")
    page.get_by_text("Confirm", exact=True).click()
    page.wait_for_selector("input[name=forecast]", state="detached")
    page.reload()
    expect(page.locator("article")).to_have_count(2)
    page.get_by_text("New conversation", exact=True).first.click()
    expect(page.locator("#welcome-heading")).to_be_visible()
    page.click(".samvay-mic-button")
    page.get_by_text("Cancel", exact=True).click()
    page.click('[aria-label="Record voice"]')
    page.get_by_text("Cancel", exact=True).click()
    expect(page.locator("article")).to_have_count(0)
    page.click('[aria-label="Switch to dark mode"]')
    expect(page.locator("html")).to_have_class(__import__("re").compile("dark"))
    page.click('[aria-label="Toggle navigation sidebar"]')
    page.click('[aria-label="Toggle navigation sidebar"]')
    page.route("**/api/chat/turns", lambda route: route.abort(), times=1)
    page.fill("textarea", "Try again")
    page.keyboard.press("Enter")
    page.get_by_text("Retry", exact=True).click()
    expect(page.locator("article")).to_have_count(1)
    page.get_by_text("Read aloud", exact=True).first.wait_for()
    page.goto(base + "/?new=1")
    page.wait_for_selector("#welcome-heading")
    page.route(
        "**/api/voice/transcribe*",
        lambda r: r.fulfill(json={"text": "What is pending?"}),
        times=1,
    )
    page.click(".samvay-mic-button")
    page.wait_for_timeout(800)
    page.locator('button[aria-label="Stop recording"]').first.click()
    expect(page.locator("textarea")).to_have_value("What is pending?")
    page.keyboard.press("Tab")
    page.click('button[aria-label="Send"]')
    page.get_by_text("Pending review", exact=False).first.wait_for()
    assert page.evaluate("window.__tracks.every(t=>t.readyState==='ended')")
    page.goto(base + "/?new=1")
    page.wait_for_selector("#welcome-heading")
    for name, expected in [
        ("NotAllowedError", "Allow microphone"),
        ("NotFoundError", "Connect a microphone"),
    ]:
        page.evaluate(
            "(name)=>{navigator.mediaDevices.getUserMedia=()=>Promise.reject(new DOMException('test',name))}",
            name,
        )
        page.click(".samvay-mic-button")
        expect(page.locator("p[role=alert]")).to_contain_text(expected)
    page.goto(base + "/?new=1")
    page.wait_for_selector("#welcome-heading")
    import io
    from reportlab.pdfgen.canvas import Canvas

    buf = io.BytesIO()
    canvas = Canvas(buf)
    canvas.drawString(24, 712, "Rent Agreement - Shop 21")
    canvas.save()
    page.click('[aria-label="Attach file"]')
    page.get_by_text("Save uploads to vault").click()
    page.locator("input[type=file]").set_input_files(
        dict(name="demo.pdf", mimeType="application/pdf", buffer=buf.getvalue())
    )
    page.click('[aria-label="Send"]')
    page.get_by_text("Review evidence", exact=True).wait_for()
    page.get_by_text("Review evidence", exact=True).click()
    page.get_by_text("Confirm", exact=True).click()
    page.get_by_text("Allow reuse", exact=False).first.wait_for()
    page.locator("input[name=allow]").check()
    page.get_by_text("Save permissions").click()
    page.wait_for_timeout(400)
    for route, marker in [
        ("my-business", "Universal Business Passport"),
        ("profile", "Profile & settings"),
        ("agents", "Consult in chat"),
        ("agents/gst-agent", "Consult in chat"),
        ("digital-twin", "Scenario builder"),
        ("compliance", "Download mock PDF"),
        ("activity", "Dependency checks"),
        ("history", "Chat history"),
    ]:
        page.goto(base + "/" + route)
        page.get_by_text(marker, exact=False).first.wait_for()
    page.goto(base + "/?new=1")
    page.wait_for_selector("#welcome-heading")
    page.fill("textarea", "Test")
    page.keyboard.press("Shift+Enter")
    expect(page.locator("textarea")).to_have_value("Test\n")
    page.fill("textarea", "What should a bakery prepare?")
    streams = []
    page.route("**/api/runs/*/events", lambda r: streams.append(r), times=1)
    with page.expect_request("**/api/runs/*/events"):
        page.keyboard.press("Enter")
    page.get_by_text("Stop", exact=True).click()
    expect(page.get_by_text("Retry", exact=True)).to_be_visible()
    page.get_by_text("New conversation", exact=True).first.click()
    expect(page.locator("#welcome-heading")).to_be_visible()
    expect(page.locator("article")).to_have_count(0)
    page.route(
        "**/api/runs/*/events",
        lambda r: r.fulfill(
            status=200, content_type="text/event-stream", body=": test\n\n"
        ),
        times=1,
    )
    page.fill("textarea", "Hello")
    page.keyboard.press("Enter")
    expect(page.get_by_text("Hello! What business", exact=False)).to_be_visible(
        timeout=12000
    )
    assert not errors, errors
    print("Chat and recording controls passed")
    b.close()

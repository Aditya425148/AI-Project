from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch()
    for name,w,h in [('desktop',1440,900),('phone',390,844)]:
        page=b.new_page(viewport=dict(width=w,height=h))
        page.goto('http://127.0.0.1:3011/',timeout=90000)
        page.wait_for_selector('textarea')
        page.wait_for_timeout(3000)
        page.screenshot(path='docs/before-'+name+'.png')
    b.close()

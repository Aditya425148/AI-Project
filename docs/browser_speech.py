"""Exercise browser recording, actual WebM transport, offline decode and read-aloud."""
import os
import tempfile
import uuid
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

base=os.getenv('SAMVAY_URL','http://127.0.0.1:3000')
with sync_playwright() as p,tempfile.TemporaryDirectory() as folder:
    client=p.request.new_context(base_url=base,extra_http_headers={'X-Samvay':'1'})
    assert client.post('/api/session',data={'login':'speech'+uuid.uuid4().hex[:8],'register':True,'password':uuid.uuid4().hex}).ok
    wav=client.post('/api/voice/speak',data={'text':'I run a bakery in Meerut. What should I prepare?', 'lang':'en'})
    assert wav.ok
    path=Path(folder)/'test.wav'
    path.write_bytes(wav.body())
    browser=p.chromium.launch(args=['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream','--autoplay-policy=no-user-gesture-required','--use-file-for-fake-audio-capture='+str(path)+'%noloop'])
    context=browser.new_context(storage_state=client.storage_state())
    page=context.new_page()
    page.set_default_timeout(45000)
    page.goto(base)
    page.click('.samvay-mic-button')
    page.locator('button[aria-label="Stop recording"]').first.wait_for()
    page.wait_for_timeout(6500)
    with page.expect_response('**/api/voice/transcribe*') as response:
        page.locator('button[aria-label="Stop recording"]').first.click()
    answer=response.value
    print('Transcription HTTP',answer.status,ascii(answer.text())[:250])
    assert answer.ok
    transcript=answer.json()['text']
    expect(page.locator('textarea')).to_have_value(transcript)
    assert 'bakery' in transcript.lower()
    with page.expect_response('**/api/voice/speak') as audio:
        page.click('[aria-label="Send"]')
    assert audio.value.ok
    expect(page.get_by_text('Stop audio',exact=True)).to_be_visible()
    page.get_by_text('Stop audio',exact=True).click()
    expect(page.get_by_text('Stop audio',exact=True)).to_have_count(0)
    browser.close()
    print('Synthetic browser recording, local recognition and playback passed')

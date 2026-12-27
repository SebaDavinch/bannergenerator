from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import unquote
import json
user='A'
writes=[]
def serve(route):
    r=route.request
    if r.url.endswith('/me') and not user:return route.fulfill(status=401,json={})
    if r.url.endswith('/me'):return route.fulfill(json=dict(id=user,va='nws'))
    if r.method=='PUT':
        owner=json.loads(unquote(r.headers['x-studio-owner']))
        writes.append(owner)
        return route.fulfill(status=409 if owner[0]!=user else 503 if len(writes)==1 else 200,json=dict(ok=True))
    if r.url.endswith('/projects'):return route.fulfill(json={})
    route.fulfill(content_type='text/html',body='<body></body>')
with sync_playwright() as pw:
    b=pw.chromium.launch()
    p=b.new_page()
    p.route('**/*',serve)
    def load():
        p.goto('https://qa.test/')
        p.add_script_tag(path=str(Path(__file__).resolve().parents[1] / 'dist/studio-adapter.js'))
        return p.evaluate("fetch('/api/projects').then(r=>r.json())")
    put="""fetch('/api/projects',{method:'PUT',body:'{"test":1}'}).then(r=>r.status)"""
    load()
    p.evaluate("localStorage.setItem('banner-studio:pending-projects','{}')")
    assert p.evaluate(put)==503
    user='B'
    assert p.evaluate(put)==409
    assert load()=={} and len(writes)==2
    user='A'
    assert load()=={'test':1} and writes==[['A','nws']]*3
    assert load()=={} and len(writes)==3
    assert p.evaluate("localStorage.getItem('banner-studio:pending-projects')")=='{}'
    restore="""() => {
      for (const event of ['pagehide','pageshow'])
        window.dispatchEvent(new PageTransitionEvent(event,{persisted:true}));
    }"""
    p.evaluate(restore)
    p.wait_for_function("document.documentElement.style.visibility === ''")
    assert p.evaluate("!!window.__studioIdentity")
    for user in ['B', None]:
        with p.expect_navigation(timeout=4000):
            p.evaluate(restore)
        assert not p.evaluate("!!window.__studioIdentity")
        load()
    assert len(writes)==3
    print('PASS')

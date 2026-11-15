"""Stage approved compiled design with hash-checked integration edits."""
from pathlib import Path
import hashlib
import json
import shutil
root = Path(__file__).resolve().parents[1]
reference = root / 'design-reference'
manifest = json.loads((reference / 'manifest.json').read_text(encoding='utf-8'))
for name, digest in manifest.items():
    assert hashlib.sha256((reference / name).read_bytes()).hexdigest() == digest, f'Reference changed: {name}'
target = (root / 'dist').resolve()
assert target.parent == root and target.name == 'dist'
if target.exists():
    shutil.rmtree(target)
shutil.copytree(reference, target, ignore=shutil.ignore_patterns('manifest.json'))
bundle = target / 'assets/index-9Z9fnCdh.js'
text = bundle.read_text(encoding='utf-8')
start = text.index('function Bn(){return Rn||=fetch(`./data/fleet.json`)')
end = text.index('function Vn()', start)
text = text[:start] + '''function Bn(){return Rn||=window.__bannerStudio.fleet(Wn()).then(e=>zn=e).catch(()=>zn=[]),Rn}''' + text[end:]
for old, new in [
    ('src:n.thumb,alt:``,loading:`lazy`,referrerPolicy:`no-referrer`', 'src:window.__bannerStudio.imageUrl(n.thumb),alt:``,loading:`lazy`,referrerPolicy:`no-referrer`'),
    ('v=[{value:``,label:r.projectFleetNone},{value:`vnws`,label:`vnws (vAMSYS)`},{value:`rag`,label:`rag (vAMSYS)`}]', 'v=[{value:``,label:r.projectFleetNone},...window.__bannerStudio.fleetOptions(Jn)]'),
    ('let t=await e.json();Array.isArray(t.custom)', 'let t=await e.json();Array.isArray(t.registry)&&(Jn=window.__bannerStudio.registry(t.registry,Jn));Array.isArray(t.custom)'),
    ('localStorage.setItem(Er,jr(t))', 'localStorage.setItem(Er,jr(t)),window.__bannerStudio?.draft(t)'),
    ('await qf(),Gf(),r}async function Yf', 'await qf(),Gf(),window.__bannerStudio?.archive(r,t),r}async function Yf'),
]:
    assert text.count(old) == 1, f'Integration marker changed: {old}'
    text = text.replace(old, new)
bundle.write_text(text, encoding='utf-8')
html = (target / 'index.html').read_text(encoding='utf-8').replace('<div id="root">', '<script src="./studio-adapter.js"></script>\n<div id="root">')
(target / 'index.html').write_text(html, encoding='utf-8')
shutil.copy2(root / 'integration/studio-adapter.js', target / 'studio-adapter.js')
(target / 'data/fleet.json').unlink()
print('Banner Studio staged; original CSS and visual assets preserved.')

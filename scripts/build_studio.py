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
    ('className:`b-collab-reward`,children:', 'className:`b-collab-reward`,style:{"--reward-accent":e.b.accentSoft},children:'),
    ('src:n.thumb,alt:``,loading:`lazy`,referrerPolicy:`no-referrer`', 'src:window.__bannerStudio.imageUrl(n.thumb),alt:``,loading:`lazy`,referrerPolicy:`no-referrer`'),
    ('v=[{value:``,label:r.projectFleetNone},{value:`vnws`,label:`vnws (vAMSYS)`},{value:`rag`,label:`rag (vAMSYS)`}]', 'v=[{value:``,label:r.projectFleetNone},...window.__bannerStudio.fleetOptions(Jn)]'),
    ('let t=await e.json();Array.isArray(t.custom)', 'let t=await e.json();Array.isArray(t.registry)&&(Jn=window.__bannerStudio.registry(t.registry,Jn));Array.isArray(t.custom)'),
    ('localStorage.setItem(Er,jr(t))', 'localStorage.setItem(Er,jr(t)),window.__bannerStudio?.draft(t)'),
    ('await qf(),Gf(),r}async function Yf', 'await qf(),Gf(),window.__bannerStudio?.archive(r,t),r}async function Yf'),
]:
    assert text.count(old) == 1, f'Integration marker changed: {old}'
    text = text.replace(old, new)
mark = '(0,N.jsx)(`span`,{className:`topbar__mark`,children:p.icao.slice(0,1)})'
assert text.count(mark) == 1
text = text.replace(mark, '(0,N.jsx)(`img`,{src:`./aerocore.svg`,alt:``,width:88,height:32})')
assert text.count('appTitle:`Banner Studio`') == 2
text = text.replace('appTitle:`Banner Studio`', 'appTitle:`AeroCoreDEV Studio`')
# Replace whole label wrappers so grouped controls retain independent labels.
for field, data, update, copy in [('partners','t','n','e'),('hosts','t','n','e'),('date','t','n','e'),('period','t','n','e'),('period','e','t','n')]:
    placeholder = '' if field == 'partners' else f',placeholder:{copy}.{field}Ph'
    transform = '.toUpperCase()' if field in ('date','period') else ''
    old = '(0,N.jsx)(J,{label:%s.%s,children:(0,N.jsx)(Y,{value:%s.%s%s,onValue:e=>%s({%s:e%s})})})' % (copy,field,data,field,placeholder,update,field,transform)
    assert text.count(old) == 1, old
    text = text.replace(old, '(0,N.jsx)(StudioEventField,{data:%s,update:%s,field:`%s`,copy:%s})' % (data,update,field,copy))
# Insert in the same scope as the compiled editor's React and translations.
text = text.replace('function Cf(', (root/'integration/event-fields.js').read_text(encoding='utf-8') + '\nfunction Cf(', 1)
history_button = '(0,N.jsx)(Z,{variant:`ghost`,icon:At,onClick:()=>c(!0),children:r.history})'
assert text.count(history_button) == 1 and text.count('function Im(){') == 1
text = text.replace('function Im(){', (root/'integration/studio-account.js').read_text(encoding='utf-8-sig') + '\nfunction Im(){')
text = text.replace(history_button, '(0,N.jsx)(StudioAccount,{locale:e.locale}),' + history_button)
# Scope local export blobs and metadata together. Keep old unowned history in the guest archive.
for marker, scoped in [
 ('function zf(){return Rf||=', 'async function zf(){const owner=await window.__studioIdentity;return Rf||='),
 ('indexedDB.open(If,Lf)', 'indexedDB.open(owner?.offline?If+":offline-cache":owner?.id?If+":profile:"+owner.id:If,Lf)'),
 ('async function qf(){if(!Wf)', 'async function qf(){if(!Wf&&!(await window.__studioIdentity))'),
]:
    assert text.count(marker)==1, marker
    text=text.replace(marker, scoped)
bundle.write_text(text, encoding='utf-8')
html = (target / 'index.html').read_text(encoding='utf-8').replace('<div id="root">', '<script src="./studio-adapter.js"></script>\n<div id="root">')
html = html.replace('<title>Banner Studio</title>', '').replace('</head>', '<title>AeroCoreDEV Studio</title><link rel="icon" type="image/svg+xml" href="./favicon.svg"></head>')
for asset in ('aerocore.svg', 'favicon.svg'):
    shutil.copy2(root / 'integration' / asset, target / asset)
html = html.replace('</head>', '<style>.studio-event-field{min-width:0;margin:0;padding:0;border:0;display:grid;gap:6px;align-content:start}.studio-event-field legend{margin-bottom:6px}.studio-event-field summary{cursor:pointer;color:#aab8cf}.studio-custom,.studio-dates{display:flex;flex-wrap:wrap;gap:4px}.studio-custom input,.studio-dates label{flex:1;min-width:100px}.studio-chip{background:#202b40;border:1px solid #49546a;color:inherit;border-radius:8px;padding:4px 8px;cursor:pointer}</style></head>')
collab_css = (root / 'integration/collab-banner.css').read_text(encoding='utf-8')
html = html.replace('</body>', '<style>' + collab_css + '</style></body>')
(target / 'index.html').write_text(html, encoding='utf-8')
shutil.copy2(root / 'integration/studio-adapter.js', target / 'studio-adapter.js')
(target / 'data/fleet.json').unlink()
print('Banner Studio staged; original CSS and visual assets preserved.')

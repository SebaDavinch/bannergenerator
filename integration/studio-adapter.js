// /api -> adapter -> AeroCore. No service key is delivered to the browser.
(() => {
  const nativeFetch = window.fetch.bind(window);
  const readIdentity = () => nativeFetch('/api/auth/me',{cache:'no-store',signal:AbortSignal.timeout(10000)})
    .then(async response=>{
      if(response.status===401)return null;
      if(!response.ok)throw Error('session unavailable');
      const profile=await response.json();
      if(!profile?.id)throw Error('missing identity');
      return profile;
    }).catch(()=>({offline:true}));
  window.__studioIdentity = readIdentity();
  const identityKey = profile => JSON.stringify([profile?.id, profile?.va, !!profile?.offline]);
  window.addEventListener('pagehide', event => {
    if (event.persisted) document.documentElement.style.visibility = 'hidden';
  });
  window.addEventListener('pageshow', async event => {
    if (!event.persisted) return;
    const [previous, current] = await Promise.all([window.__studioIdentity, readIdentity()]);
    if (identityKey(previous) !== identityKey(current)) return location.reload();
    document.documentElement.style.removeProperty('visibility');
  });
  function language() {
    try { return JSON.parse(localStorage.getItem('banner-studio:v2'))?.locale || document.documentElement.lang; }
    catch { return document.documentElement.lang; }
  }
  window.addEventListener('keydown', event => {
    const node = document.getElementById('studio-api-error');
    if (node && event.key === 'Escape') { event.preventDefault(); event.stopImmediatePropagation(); node.remove(); }
  }, true);
  function notify(message) {
    let node = document.getElementById('studio-api-error');
    if (!node) {
      node = document.createElement('div'); node.id = 'studio-api-error'; node.setAttribute('role', 'alert');
      Object.assign(node.style, { position: 'fixed', bottom: '20px', left: '20px', right: '20px', zIndex: 10000, padding: '12px 18px', borderRadius: '12px', background: '#331820', color: '#F4F6FB', font: '14px/1.5 system-ui', border: '1px solid #EF4444', cursor: 'pointer' });
      node.addEventListener('click', () => node.remove()); document.body.appendChild(node);
    }
    node.textContent = message;
  }
  function requireLogin() {
    let node = document.getElementById('studio-auth-required');
    if (node) return;
    node = document.createElement('a'); node.id = 'studio-auth-required'; node.href = '/api/auth/login'; node.setAttribute('role', 'alert');
    Object.assign(node.style, { position: 'fixed', bottom: '20px', left: '20px', right: '20px', zIndex: 10001, padding: '12px 18px', borderRadius: '12px', background: '#182839', color: '#F4F6FB', font: '14px/1.5 system-ui', border: '1px solid #3C8DFF', textDecoration: 'none' });
    node.textContent = language() === 'en' ? 'Sign in with AeroCore to save banners and projects' : 'Войдите через AeroCore, чтобы сохранять баннеры и проекты';
    document.body.appendChild(node);
  }
  const fail = () => {
    notify(language() === 'en' ? 'Server data could not be saved or loaded. Local changes are retained. Click to dismiss.' : 'Не удалось сохранить или загрузить серверные данные. Локальные изменения сохранены. Нажмите, чтобы закрыть.');
  };
  let pendingKey, retrying, timer, draftId;
  const ownerReady = window.__studioIdentity.then(profile => {
    if (!profile?.id) return null;
    const owner = encodeURIComponent(JSON.stringify([String(profile.id), profile.va || '']));
    pendingKey = 'banner-studio:pending-projects:' + owner;
    const key = 'banner-studio:core-draft-id:' + owner;
    try {
      draftId = localStorage.getItem(key) || crypto.randomUUID();
      localStorage.setItem(key, draftId);
    } catch { draftId = crypto.randomUUID(); }
    return owner;
  });
  const confirmed = async response => response.ok && (await response.clone().json().catch(() => null))?.ok === true;
  const pendingProjects = () => { try { return localStorage.getItem(pendingKey); } catch { return null; } };
  const retain = value => { try { localStorage.setItem(pendingKey, value); } catch {} };
  const acknowledge = value => { try { if (pendingProjects() === value) localStorage.removeItem(pendingKey); } catch {} };
  window.fetch = async (input, options) => {
    const raw = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
    const url = new URL(raw, location.href);
    if (url.origin !== location.origin && url.protocol === 'https:') {
      const metadata = ((url.hostname === 'commons.wikimedia.org' || /^[a-z]{2,3}\.wikipedia\.org$/.test(url.hostname)) && url.pathname === '/w/api.php') || url.hostname === 'query.wikidata.org' && url.pathname === '/sparql' || url.hostname === 'api.planespotters.net' && /^\/pub\/photos\/reg\//.test(url.pathname);
      const image = ['cdn.planespotters.net', 'images.planespotters.net', 'upload.wikimedia.org'].includes(url.hostname);
      if (metadata || image) input = `/api/${metadata ? 'photo-metadata' : 'aircraft/photo-proxy'}?url=${encodeURIComponent(url.href)}`;
    }
    const projectRequest = url.origin === location.origin && url.pathname === '/api/projects';
    const method = (options?.method || input.method || 'GET').toUpperCase();
    const write = url.origin === location.origin && url.pathname.startsWith('/api/') &&
      !url.pathname.startsWith('/api/auth/') && !['GET','HEAD'].includes(method);
    const owner = (projectRequest || write) && await ownerReady;
    if (write && owner) {
      const headers = new Headers(options?.headers || input.headers);
      headers.set('X-Studio-Owner', owner);
      options = { ...options, headers };
    }
    const projectWrite = projectRequest && owner && method === 'PUT';
    if (projectWrite && typeof options.body === 'string') retain(options.body);
    try {
      const response = await nativeFetch(input, options);
      if (projectWrite && response.ok) {
        if (!await confirmed(response)) throw Error('Unconfirmed project save');
        acknowledge(options.body);
      }
      if (projectRequest && owner && method === 'GET' && response.ok) {
        const body = pendingProjects();
        if (body) {
          const remote = await response.json();
          if (!retrying) retrying = nativeFetch('/api/projects', { method: 'PUT', headers: { 'Content-Type': 'application/json', 'X-Studio-Owner': owner }, body }).then(async result => { if (await confirmed(result)) acknowledge(body); else fail(); }).catch(fail).finally(() => { retrying = null; });
          await retrying;
          return new Response(JSON.stringify({ ...remote, ...JSON.parse(pendingProjects() || body) }), { status: 200, headers: { 'Content-Type': 'application/json' } });
        }
      }
      if(response.status===401 && /^\/api\/(projects|drafts|creations)(?:[/?]|$)/.test(new URL(typeof input === 'string' ? input : raw, location.href).pathname))requireLogin();
      else if (!response.ok && /^\/api\/(projects|drafts|creations|aircraft)(?:[/?]|$)/.test(new URL(typeof input === 'string' ? input : raw, location.href).pathname)) fail();
      return response;
    } catch (e) { if (url.origin === location.origin && url.pathname.startsWith('/api/')) fail(); throw e; }
  };
  async function save(route, body) {
    try { const response = await window.fetch('/api/' + route, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); if (!response.ok) fail(); }
    catch { fail(); }
  }
  window.__bannerStudio = {
    imageUrl(value) {
      try { const url = new URL(value, location.href); if (url.protocol === 'https:' && ['cdn.planespotters.net', 'images.planespotters.net', 'upload.wikimedia.org'].includes(url.hostname)) return `/api/aircraft/photo-proxy?url=${encodeURIComponent(url.href)}`; } catch {}
      return value;
    },
    fleetOptions(projects) {
      return [...new Set(projects.map(p => p.fleet).filter(Boolean))].map(value => ({ value, label: `${value} (vAMSYS)` }));
    },
    registry(projects, templates) {
      if (!projects.length) { notify(language() === 'en' ? 'No active VAs in the AeroCore registry. Only local templates are shown.' : 'В реестре AeroCore нет активных ВАК. Показаны только локальные шаблоны.'); return templates; }
      return projects.map(project => {
        const base = templates.find(t => t.id === project.id) || { short: project.callsign || project.id.toUpperCase(), airlines: [], logo: '', logoHeight: 64, mapTheme: 'night', colors: { primary: '#3C8DFF', secondary: '#BFD845', route: '#5EE2F2', dark: '#0D1018' } };
        return { ...base, ...project, colors: { ...base.colors, ...project.colors }, builtIn: true };
      });
    },
    async fleet(api) {
      const response = await window.fetch(api + '/projects'); if (!response.ok) throw Error('registry_unavailable');
      const { registry } = await response.json(); if (!Array.isArray(registry) || !registry.length) return [];
      const groups = await Promise.all(registry.map(async project => {
        const items = []; let offset = 0;
        for (;;) {
          const response = await window.fetch(`${api}/aircraft?sources=${encodeURIComponent(project.id)}&limit=500&offset=${offset}`);
          if (!response.ok) throw Error('fleet_unavailable');
          const data = await response.json(); items.push(...data.items); offset += data.items.length;
          if (!data.items.length || offset >= data.total) break;
        }
        return items;
      }));
      return groups.flat().filter(e => !e.is_hidden).map(e => ({ va: e.source, reg: String(e.registration), type: String(e.fleet_code ?? ''), model: String(e.name ?? ''), fleet: String(e.fleet_name ?? ''), kind: String(e.fleet_type ?? ''), pax: e.passengers ?? null, image: e.image_url ?? null }));
    },
    async draft(state) {
      if (!await ownerReady) return;
      clearTimeout(timer); timer = setTimeout(() => {
        const value = state.data[state.mode];
        save('drafts', { id: draftId, event_type: state.mode, title: value?.title || value?.name || 'Banner Studio', payload: JSON.parse(JSON.stringify(state, (key, value) => key === 'local' && typeof value === 'string' && value.length > 1400000 ? undefined : value)) });
      }, 1500);
    },
    async archive(record, blob) {
      let image = null;
      if (blob && blob.size <= 8 * 1024 * 1024) image = await new Promise(resolve => { const reader = new FileReader(); reader.onload = () => resolve(reader.result); reader.onerror = () => resolve(null); reader.readAsDataURL(blob); });
      await save('creations', { event_type: record.mode, brand: record.brand, title: record.title || record.fileName, image_data_url: image, metadata: record });
    },
  };
})();

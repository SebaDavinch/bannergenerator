# Banner Studio

Independent event-banner editor for any VA registered in AeroCore. Canonical host: https://studio.aerocoredev.org.

The approved compiled UI is preserved in `design-reference/` with SHA-256 hashes. `integration/` contains only data adapters. Old badge/3D editors are outside the application in the copied-workspace backup.

## Local run

Requires Python 3.11+ and the adapter requirements:

```
python -m pip install -r backend/requirements.txt
python scripts/build_studio.py
```

Configure `backend/.env` using `backend/.env.example`: Core URL and a dedicated service key. Register the same key in Core as `SERVICE_KEY_BANNER_STUDIO`. No vAMSYS OAuth credentials belong to this service.

Run the adapter from `backend/`:

```
python -m uvicorn app.main:app --host 127.0.0.1 --port 8811
```

Run the frontend from the repository root:

```
python scripts/serve_studio.py --port 8810 --api http://127.0.0.1:8811
```

The frontend/API adapter is same-origin. Production nginx uses the same split. The fleet domain configuration serves `studio.aerocoredev.org`; the old VA-specific banner hosts redirect browser entrypoints there while preserving existing API callbacks. No deployment or release packaging has been performed by this migration.

## Data flow

Browser -> adapter /api -> va-api-core /banner-studio. Projects, drafts, export records and images are owned by Core. Local editor recovery and IndexedDB export history remain available.

Active VAs, names and branding come from Core's registry. Fleet and aircraft types come from the same Core/PocketBase catalogs that VA Admin edits and vAMSYS sync updates. `vnws` is a compatibility alias for `nws`; future VA IDs pass through unchanged. Fleet loading paginates independently per registered VA, without a bundled-fleet fallback.

The dedicated studio key can only access /banner-studio. It cannot perform vAMSYS activity writes: those require Core's admin scope. The archive UI has no publishing action. Preview and image rendering run in the browser.

VA Admin's existing section:bannergenerator permission protects its monitoring/launcher block; BANNERGENERATOR_URL points to this separate application. The adapter retains the existing standalone access model; this change does not introduce a new interactive sign-in system.

## Verification

```
python scripts/test_studio.py
```

Core and admin tests live in their own copied repositories. Isolated browser/API integration and reference comparison: `../_beta-tools/banner_studio_qa.py`. No real provider mutations are used.

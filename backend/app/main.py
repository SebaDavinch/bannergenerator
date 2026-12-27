"""Compatibility adapter; persistent data and provider calls belong to AeroCore."""
import os
import json
from urllib.parse import unquote
import re
import time
import secrets
import hashlib
import base64
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlencode, urlparse
import httpx
from dotenv import load_dotenv
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response, RedirectResponse

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
@asynccontextmanager
async def lifespan(application):
    async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
        application.state.core_client = client
        application.state.auth_flows = {}
        application.state.auth_sessions = {}
        yield

app = FastAPI(title="Banner Studio adapter", version="1.0.0", lifespan=lifespan)
def public_url():
    configured = (os.getenv("STUDIO_PUBLIC_URL") or os.getenv("BANNER_PUBLIC_URL") or "https://studio.aerocoredev.org").rstrip("/")
    if urlparse(configured).hostname in {"banner.ragva.org", "banner.nwsvirtual.org"}:
        return "https://studio.aerocoredev.org"
    return configured

def core_url():
    return os.environ.get("VA_API_CORE_URL", "http://127.0.0.1:8790").rstrip("/")

def auth_public_url():
    return os.environ.get("AEROCORE_AUTH_PUBLIC_URL", "https://api.aerocoredev.org").rstrip("/")

def active_session(request: Request):
    token = request.cookies.get("banner_session", "")
    item = request.app.state.auth_sessions.get(token)
    if item and item["expires"] > time.time():
        return item
    request.app.state.auth_sessions.pop(token, None)
    return None

@app.get("/api/auth/login")
async def login(request: Request):
    flows = request.app.state.auth_flows
    for key, value in list(flows.items()):
        if value["expires"] < time.time():
            del flows[key]
    if len(flows) >= 2000:
        return JSONResponse({"error": "auth_busy"}, status_code=503)
    verifier, state = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    flows[state] = {"verifier": verifier, "expires": time.time() + 600}
    params = {"response_type": "code", "client_id": "banner-studio", "redirect_uri": public_url() + "/api/auth/callback", "code_challenge": challenge, "code_challenge_method": "S256", "state": state}
    response = RedirectResponse(auth_public_url() + "/auth/authorize?" + urlencode(params), status_code=302)
    response.set_cookie("banner_auth_state", state, max_age=600, httponly=True, secure=urlparse(public_url()).scheme == "https", samesite="lax", path="/api/auth")
    return response

@app.get("/api/auth/callback")
async def callback(request: Request):
    state, code = request.query_params.get("state", ""), request.query_params.get("code", "")
    flow = request.app.state.auth_flows.pop(state, None) if request.cookies.get("banner_auth_state") == state else None
    if not flow or flow["expires"] < time.time() or not code:
        return JSONResponse({"error": "invalid_auth_flow"}, status_code=400)
    try:
        token = await request.app.state.core_client.post(core_url() + "/auth/token", data={"grant_type": "authorization_code", "client_id": "banner-studio", "redirect_uri": public_url() + "/api/auth/callback", "code": code, "code_verifier": flow["verifier"]})
        if token.status_code != 200:
            return JSONResponse({"error": "auth_exchange_failed"}, status_code=401)
        data = token.json()
        access_token = data.get("access_token")
        expires_in = min(3600, max(0, int(data.get("expires_in", 0)) - 30))
        if not access_token or expires_in < 30:
            return JSONResponse({"error": "auth_token_invalid"}, status_code=401)
        profile = await request.app.state.core_client.get(core_url() + "/auth/profile", headers={"Authorization": "Bearer " + access_token})
        if profile.status_code != 200:
            return JSONResponse({"error": "auth_profile_unavailable"}, status_code=401)
        identity = profile.json()
        if not isinstance(identity, dict) or not identity.get("id"):
            return JSONResponse({"error": "invalid_profile"}, status_code=401)
        sessions = request.app.state.auth_sessions
        for key, value in list(sessions.items()):
            if value["expires"] < time.time():
                del sessions[key]
        if len(sessions) >= 2000:
            return JSONResponse({"error": "auth_busy"}, status_code=503)
        session_id = secrets.token_urlsafe(32)
        sessions[session_id] = {"token": access_token, "profile": identity, "expires": time.time() + expires_in}
        response = RedirectResponse(public_url() + "/", status_code=302)
        response.delete_cookie("banner_auth_state", path="/api/auth")
        response.set_cookie("banner_session", session_id, max_age=expires_in, httponly=True, secure=urlparse(public_url()).scheme == "https", samesite="lax", path="/api")
        return response
    except (httpx.HTTPError, ValueError, TypeError):
        return JSONResponse({"error": "auth_unavailable"}, status_code=503)

@app.get("/api/auth/me")
async def auth_me(request: Request):
    session = active_session(request)
    headers = {"Cache-Control": "private, no-store"}
    if session:
        try:
            result = await request.app.state.core_client.get(
                core_url() + "/auth/profile", headers={"Authorization": "Bearer " + session["token"]})
            if result.status_code in (401, 403):
                request.app.state.auth_sessions.pop(request.cookies["banner_session"], None)
            else:
                result.raise_for_status()
                profile = result.json()
                if not isinstance(profile, dict) or not profile:
                    raise ValueError("invalid profile")
                if active_session(request) is session:
                    return JSONResponse(profile, headers=headers)
        except (httpx.HTTPError, ValueError):
            return JSONResponse({"error": "auth_unavailable"}, status_code=503, headers=headers)
    return JSONResponse({"error": "login_required"}, status_code=401, headers=headers)

@app.post("/api/auth/logout")
async def logout(request: Request):
    if request.headers.get("origin") not in (None, public_url()):
        return JSONResponse({"error": "invalid_origin"}, status_code=403)
    request.app.state.auth_sessions.pop(request.cookies.get("banner_session", ""), None)
    response = JSONResponse({"ok": True})
    response.delete_cookie("banner_session", path="/api")
    return response
ROUTES = {
    "GET": [r"health", r"projects", r"logs", r"drafts", r"creations", r"creations/[a-zA-Z0-9-]+(?:/image)?", r"aircraft", r"aircraft-types", r"airports", r"aircraft/photos/[a-zA-Z0-9-]+", r"aircraft/photos-by-type", r"aircraft/photo-proxy", r"photo-metadata", r"vamsys/status"],
    "PUT": [r"projects"],
    "POST": [r"drafts", r"creations", r"vamsys/activities/(?:events|focus-airports|tours|rosters|community-goals|community-challenges)"],
}

@app.api_route("/api/{route:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def forward(route: str, request: Request):
    if not any(re.fullmatch(pattern, route) for pattern in ROUTES.get(request.method, [])):
        return JSONResponse({"error": "route_not_supported"}, status_code=404)
    base = os.environ.get("VA_API_CORE_URL", "http://127.0.0.1:8790").rstrip("/")
    key = os.environ.get("VA_API_CORE_KEY", "").strip()
    if not key:
        return JSONResponse({"error": "aerocore_not_configured"}, status_code=503)
    session = active_session(request) if route.split("/")[0] in {"creations","drafts","logs"} else None
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        if request.headers.get("origin") not in (None, public_url()):
            return JSONResponse({"error": "invalid_origin"}, status_code=403)
        session = active_session(request)
        if not session:
            return JSONResponse({"error": "login_required"}, status_code=401)
        profile = session["profile"]
        try:
            owner = json.loads(unquote(request.headers.get("x-studio-owner", "")))
        except ValueError:
            owner = None
        if owner != [str(profile["id"]), profile.get("va") or ""]:
            return JSONResponse({"error": "studio_session_changed"}, status_code=409)
    limit = 12 * 1024 * 1024 if route == "creations" else 2 * 1024 * 1024
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            return JSONResponse({"error": "request_too_large"}, status_code=413)
        body.extend(chunk)
    query = [(k, "nws" if k in ("source", "sources") and v == "vnws" else v) for k, v in request.query_params.multi_items()]
    try:
        response = await request.app.state.core_client.request(request.method, base + "/banner-studio/" + route, params=query, content=bytes(body),
                                                               headers={"X-Service-Key": key, "Content-Type": "application/json", **({"Authorization": "Bearer " + session["token"]} if session else {})})
        return Response(content=response.content, status_code=response.status_code,
                        headers={"Content-Type": response.headers.get("content-type", "application/json"), "Cache-Control": "private, no-store"})
    except httpx.HTTPError:
        return JSONResponse({"error": "aerocore_unavailable"}, status_code=502)

# Fleet archives install site/ beside backend/. Source builds produce dist/.
project_directory = Path(__file__).resolve().parents[2]
site_directory = project_directory / "site"
if not site_directory.is_dir():
    site_directory = project_directory / "dist"


@app.get("/health")
async def studio_health():
    ready = (site_directory / "index.html").is_file()
    return JSONResponse({"ready": ready}, status_code=200 if ready else 503)


# Mount last so OAuth and the Core adapter keep their own routes.
if site_directory.is_dir():
    app.mount("/", StaticFiles(directory=site_directory, html=True), name="studio")

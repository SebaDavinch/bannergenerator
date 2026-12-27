import os
import unittest
from unittest.mock import patch
import httpx
from urllib.parse import urlparse, parse_qs
from fastapi.testclient import TestClient
from app.main import app

class AdapterTests(unittest.TestCase):
    def test_oauth_login_keeps_token_server_side_and_forwards_verified_write(self):
        calls = []
        def handle(request):
            calls.append(request)
            if request.url.path == '/auth/token': return httpx.Response(200, json={'access_token':'isolated-bearer','expires_in':900,'token_type':'Bearer'})
            if request.url.path == '/auth/profile': return httpx.Response(200, json={'id':'profile-1','va':'nws','callsign':'NWS0042'})
            return httpx.Response(200, json={'ok':True})
        real_client = httpx.AsyncClient
        env={'VA_API_CORE_URL':'http://core.test','VA_API_CORE_KEY':'QA-SERVER-ONLY','BANNER_PUBLIC_URL':'http://testserver','AEROCORE_AUTH_PUBLIC_URL':'https://api.aerocoredev.org'}
        with patch.dict(os.environ,env), patch('app.main.httpx.AsyncClient',lambda **kw:real_client(transport=httpx.MockTransport(handle),**kw)):
            with TestClient(app) as client:
                self.assertEqual(client.post('/api/creations',json={'title':'QA'}).status_code,401)
                start=client.get('/api/auth/login',follow_redirects=False)
                self.assertEqual(start.status_code,302)
                self.assertEqual(urlparse(start.headers['location']).netloc,'api.aerocoredev.org')
                state=parse_qs(urlparse(start.headers['location']).query)['state'][0]
                self.assertEqual(client.get('/api/auth/callback',params={'state':'wrong','code':'isolated-code'},follow_redirects=False).status_code,400)
                done=client.get('/api/auth/callback',params={'state':state,'code':'isolated-code'},follow_redirects=False)
                self.assertEqual(done.status_code,302)
                self.assertNotIn('isolated-bearer',done.headers['set-cookie'])
                self.assertEqual(client.get('/api/auth/me').json()['id'],'profile-1')
                for headers in ({}, {'X-Studio-Owner':'["other","nws"]'}, {'X-Studio-Owner':'["profile-1","rag"]'}):
                    self.assertEqual(client.put('/api/projects',headers=headers,json={}).status_code,409)
                saved=client.post('/api/creations',headers={'X-Studio-Owner':'["profile-1","nws"]'},json={'title':'QA','brand':'nws','event_type':'event','actor':'forged'})
                self.assertEqual(saved.status_code,200)
                self.assertEqual(calls[-1].headers['authorization'],'Bearer isolated-bearer')
                self.assertEqual(calls[-1].headers['x-service-key'],'QA-SERVER-ONLY')
                self.assertNotIn('isolated-bearer',saved.text)
                client.post('/api/auth/logout')
                self.assertEqual(client.post('/api/creations',json={'title':'QA'}).status_code,401)

    def test_core_only_alias_headers_and_response(self):
        calls = []
        def handle(request):
            calls.append(request)
            return httpx.Response(200, json={'items': []})
        real_client = httpx.AsyncClient
        with patch.dict(os.environ, {'VA_API_CORE_URL': 'http://core.test', 'VA_API_CORE_KEY': 'QA-SERVER-ONLY'}), patch('app.main.httpx.AsyncClient', lambda **kw: real_client(transport=httpx.MockTransport(handle), **kw)):
            with TestClient(app) as client:
                response = client.get('/api/aircraft?sources=vnws')
                self.assertEqual(response.status_code, 200)
                self.assertNotIn('QA-SERVER-ONLY', response.text)
                self.assertEqual(calls[0].url.host, 'core.test')
                self.assertEqual(calls[0].url.path, '/banner-studio/aircraft')
                self.assertEqual(calls[0].url.params['sources'], 'nws')
                self.assertEqual(calls[0].headers['x-service-key'], 'QA-SERVER-ONLY')
                self.assertEqual(client.post('/api/ops/anything').status_code, 404)
                self.assertEqual(len(calls), 1)

    def test_session_rechecks_core_and_survives_temporary_failure(self):
        replies = iter([503, 200, 401])
        def handle(request):
            self.assertEqual(request.headers['authorization'], 'Bearer test')
            return httpx.Response(next(replies), json={'id':'pilot','rank':'new'})
        real_client = httpx.AsyncClient
        with patch('app.main.httpx.AsyncClient', lambda **kw: real_client(transport=httpx.MockTransport(handle), **kw)):
            with TestClient(app) as client:
                client.cookies.set('banner_session','local')
                app.state.auth_sessions['local'] = dict(token='test', expires=9999999999, profile={'rank':'old'})
                self.assertEqual(client.get('/api/auth/me').status_code, 503)
                fresh = client.get('/api/auth/me')
                self.assertEqual(fresh.json()['rank'], 'new')
                self.assertIn('no-store', fresh.headers['cache-control'])
                for _ in range(2):
                    self.assertEqual(client.get('/api/auth/me').status_code, 401)
                self.assertNotIn('local', app.state.auth_sessions)

    def test_unconfigured_and_unavailable_core_are_explicit(self):
        with patch.dict(os.environ, {'VA_API_CORE_KEY': ''}):
            with TestClient(app) as client: self.assertEqual(client.get('/api/health').status_code, 503)
        real_client = httpx.AsyncClient
        def offline(request): raise httpx.ConnectError('offline', request=request)
        with patch.dict(os.environ, {'VA_API_CORE_URL': 'http://core.test', 'VA_API_CORE_KEY': 'QA'}), patch('app.main.httpx.AsyncClient', lambda **kw: real_client(transport=httpx.MockTransport(offline), **kw)):
            with TestClient(app) as client: self.assertEqual(client.get('/api/health').status_code, 502)

if __name__ == '__main__': unittest.main()

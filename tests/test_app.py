"""Tests for Flask app routes and basic functionality."""
import json
import pytest
from app import app


@pytest.fixture
def client():
    """Create a test client."""
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


class TestHealthEndpoint:
    def test_health_returns_ok(self, client):
        resp = client.get('/health')
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['status'] == 'ok'
        assert 'version' in data

    def test_health_returns_json(self, client):
        resp = client.get('/health')
        assert resp.content_type.startswith('application/json')


class TestLandingPage:
    def test_landing_returns_200(self, client):
        resp = client.get('/')
        assert resp.status_code == 200

    def test_landing_contains_html(self, client):
        resp = client.get('/')
        assert b'<!DOCTYPE html>' in resp.data or b'<html' in resp.data


class TestExportPage:
    def test_export_get_returns_200(self, client):
        resp = client.get('/export')
        assert resp.status_code == 200

    def test_export_post_missing_fields(self, client):
        resp = client.post('/export', data={})
        # Should return 400 since empty form data fails validation
        assert resp.status_code == 400
        data = resp.get_json()
        assert data['status'] == 'error'


class TestApiDocs:
    def test_api_docs_returns_200(self, client):
        resp = client.get('/api')
        assert resp.status_code == 200


class TestApiExport:
    def test_api_export_no_json(self, client):
        resp = client.post('/api/export', content_type='application/json')
        assert resp.status_code in (400, 500)
        data = resp.get_json()
        assert data['status'] == 'error'

    def test_api_export_missing_fields(self, client):
        resp = client.post('/api/export',
                           data=json.dumps({'start_date': '2024-01-01'}),
                           content_type='application/json')
        assert resp.status_code == 400
        data = resp.get_json()
        assert data['status'] == 'error'
        assert 'Missing required fields' in data['message']

    def test_api_export_download_not_supported(self, client):
        resp = client.post('/api/export',
                           data=json.dumps({
                               'start_date': '2024-01-01',
                               'end_date': '2024-12-31',
                               'komoot_api_key': 'test@test.com:password',
                               'storage_type': 'download'
                           }),
                           content_type='application/json')
        assert resp.status_code == 400
        data = resp.get_json()
        assert 'Download mode' in data['message']

    def test_api_export_invalid_dates(self, client):
        resp = client.post('/api/export',
                           data=json.dumps({
                               'start_date': 'not-a-date',
                               'end_date': '2024-12-31',
                               'komoot_api_key': 'test@test.com:password',
                               'storage_type': 's3',
                               's3_endpoint': 'https://s3.example.com',
                               's3_bucket': 'test',
                               's3_access_key': 'key',
                               's3_secret_key': 'secret',
                           }),
                           content_type='application/json')
        assert resp.status_code == 400
        data = resp.get_json()
        assert data['status'] == 'error'

    def test_api_export_start_after_end(self, client):
        resp = client.post('/api/export',
                           data=json.dumps({
                               'start_date': '2025-01-01',
                               'end_date': '2024-01-01',
                               'komoot_api_key': 'test@test.com:password',
                               'storage_type': 's3',
                               's3_endpoint': 'https://s3.example.com',
                               's3_bucket': 'test',
                               's3_access_key': 'key',
                               's3_secret_key': 'secret',
                           }),
                           content_type='application/json')
        assert resp.status_code == 400
        data = resp.get_json()
        assert 'before or equal' in data['message']

    def test_api_export_unknown_storage_type(self, client):
        resp = client.post('/api/export',
                           data=json.dumps({
                               'start_date': '2024-01-01',
                               'end_date': '2024-12-31',
                               'komoot_api_key': 'test@test.com:password',
                               'storage_type': 'ftp',
                           }),
                           content_type='application/json')
        assert resp.status_code == 400
        data = resp.get_json()
        assert data['status'] == 'error'

    def test_api_export_invalid_email(self, client):
        resp = client.post('/api/export',
                           data=json.dumps({
                               'start_date': '2024-01-01',
                               'end_date': '2024-12-31',
                               'komoot_api_key': 'notanemail:password',
                               'storage_type': 's3',
                               's3_endpoint': 'https://s3.example.com',
                               's3_bucket': 'test',
                               's3_access_key': 'key',
                               's3_secret_key': 'secret',
                           }),
                           content_type='application/json')
        assert resp.status_code == 400
        data = resp.get_json()
        assert 'email' in data['message'].lower() or 'Invalid' in data['message']


class TestSetLanguage:
    def test_set_language_de(self, client):
        resp = client.get('/set-language/de', headers={'Referer': '/'})
        assert resp.status_code == 302
        set_cookie = resp.headers.get('Set-Cookie', '')
        assert 'lang=de' in set_cookie

    def test_set_language_invalid_falls_back_to_en(self, client):
        resp = client.get('/set-language/xx', headers={'Referer': '/'})
        assert resp.status_code == 302
        set_cookie = resp.headers.get('Set-Cookie', '')
        assert 'lang=en' in set_cookie

    def test_set_language_no_referer(self, client):
        resp = client.get('/set-language/en')
        assert resp.status_code == 302
        assert resp.headers['Location'] == '/'


class TestSecurityHeaders:
    def test_csp_header_present(self, client):
        resp = client.get('/health')
        assert 'Content-Security-Policy' in resp.headers

    def test_x_content_type_options(self, client):
        resp = client.get('/health')
        assert resp.headers['X-Content-Type-Options'] == 'nosniff'

    def test_x_frame_options(self, client):
        resp = client.get('/health')
        assert resp.headers['X-Frame-Options'] == 'DENY'

    def test_referrer_policy(self, client):
        resp = client.get('/health')
        assert resp.headers['Referrer-Policy'] == 'strict-origin-when-cross-origin'

    def test_permissions_policy(self, client):
        resp = client.get('/health')
        assert 'camera=()' in resp.headers['Permissions-Policy']


class TestRequestId:
    def test_response_has_request_id(self, client):
        resp = client.get('/health')
        assert 'X-Request-ID' in resp.headers

    def test_custom_request_id_echoed(self, client):
        resp = client.get('/health', headers={'X-Request-ID': 'test-req-123'})
        assert resp.headers['X-Request-ID'] == 'test-req-123'

    def test_generated_request_id_is_hex(self, client):
        resp = client.get('/health')
        rid = resp.headers['X-Request-ID']
        assert len(rid) == 12
        assert all(c in '0123456789abcdef' for c in rid)


class TestRobotsTxt:
    def test_robots_returns_200(self, client):
        resp = client.get('/robots.txt')
        assert resp.status_code == 200

    def test_robots_is_text(self, client):
        resp = client.get('/robots.txt')
        assert resp.content_type.startswith('text/plain')

    def test_robots_disallows_export(self, client):
        resp = client.get('/robots.txt')
        assert b'Disallow: /export' in resp.data

    def test_robots_disallows_api(self, client):
        resp = client.get('/robots.txt')
        assert b'Disallow: /api/' in resp.data


class TestErrorHandlers:
    def test_404_html(self, client):
        resp = client.get('/nonexistent-page')
        assert resp.status_code == 404

    def test_404_api_returns_json(self, client):
        resp = client.get('/api/nonexistent')
        assert resp.status_code == 404
        data = resp.get_json()
        assert data['status'] == 'error'
        assert 'not found' in data['message'].lower()


class TestInputValidation:
    def test_export_post_invalid_date_format(self, client):
        resp = client.post('/export', data={
            'start_date': '01-01-2024',
            'end_date': '2024-12-31',
            'komoot_api_key': 'test@test.com:pass',
            'storage_type': 's3',
        })
        assert resp.status_code == 400
        data = resp.get_json()
        assert 'Invalid' in data['message'] or 'format' in data['message']

    def test_export_post_date_range_exceeds_max(self, client):
        resp = client.post('/export', data={
            'start_date': '2010-01-01',
            'end_date': '2024-12-31',
            'komoot_api_key': 'test@test.com:pass',
            'storage_type': 's3',
        })
        assert resp.status_code == 400
        data = resp.get_json()
        assert 'exceed' in data['message'].lower() or 'range' in data['message'].lower()


class TestSimpleFilenamesOption:
    def _post(self, client, monkeypatch, extra):
        import app as app_module
        captured = {}

        def fake_export(config, lang='en'):
            captured.update(config)
            return b'PK\x05\x06' + b'\x00' * 18  # empty zip

        monkeypatch.setattr(app_module, 'export_tracks', fake_export)
        data = {
            'start_date': '2024-01-01',
            'end_date': '2024-12-31',
            'komoot_api_key': 'user@example.com:secret',
            'storage_type': 'download',
        }
        data.update(extra)
        resp = client.post('/export', data=data)
        assert resp.status_code == 200
        return captured

    def test_checkbox_rendered(self, client):
        resp = client.get('/export')
        assert b'name="simple_filenames"' in resp.data

    def test_default_is_unique_filenames(self, client, monkeypatch):
        config = self._post(client, monkeypatch, {})
        assert config['simple_filenames'] is False

    def test_checkbox_enables_simple_filenames(self, client, monkeypatch):
        config = self._post(client, monkeypatch, {'simple_filenames': 'on'})
        assert config['simple_filenames'] is True


class TestDownloadErrors:
    """Download mode: errors must not be delivered as ZIP (frontend saves only application/zip as file)."""

    def test_login_error_returns_json_not_zip(self, client, monkeypatch):
        import app as app_module
        from exporter import ExportError

        def fake_export(config, lang='en'):
            raise ExportError('login_wrong_password', lang=lang)

        monkeypatch.setattr(app_module, 'export_tracks', fake_export)
        resp = client.post('/export', data={
            'start_date': '2024-01-01', 'end_date': '2024-12-31',
            'komoot_api_key': 'user@example.com:wrong', 'storage_type': 'download',
        })
        assert resp.mimetype == 'application/json'
        assert resp.get_json()['status'] == 'error'

    def test_success_returns_zip(self, client, monkeypatch):
        import app as app_module
        monkeypatch.setattr(app_module, 'export_tracks', lambda config, lang='en': b'PK\x05\x06' + b'\x00' * 18)
        resp = client.post('/export', data={
            'start_date': '2024-01-01', 'end_date': '2024-12-31',
            'komoot_api_key': 'user@example.com:secret', 'storage_type': 'download',
        })
        assert resp.mimetype == 'application/zip'

    def test_frontend_reads_json_safely(self, client):
        """Proxy-Fehlerseiten (HTML) dürfen nicht als JSON geparst werden."""
        resp = client.get('/export')
        assert b'async function readJson' in resp.data
        assert b"formData.append('async', '1')" in resp.data


class TestRateLimitSetting:
    def test_default(self):
        from app import parse_rate_limit
        assert parse_rate_limit(None) == (True, '10 per hour')
        assert parse_rate_limit('') == (True, '10 per hour')

    def test_custom(self):
        from app import parse_rate_limit
        assert parse_rate_limit('100 per hour') == (True, '100 per hour')

    @pytest.mark.parametrize('raw', ['off', 'OFF', '0', 'false', 'none'])
    def test_off(self, raw):
        from app import parse_rate_limit
        enabled, _ = parse_rate_limit(raw)
        assert enabled is False


class TestTrustedProxies:
    def test_parse(self):
        from app import parse_trusted_proxies
        assert parse_trusted_proxies(None) == 0
        assert parse_trusted_proxies('1') == 1
        assert parse_trusted_proxies('x') == 0
        assert parse_trusted_proxies('-3') == 0

    def _ip_app(self, trusted):
        from flask import Flask, request
        from werkzeug.middleware.proxy_fix import ProxyFix
        test_app = Flask('ip')

        @test_app.route('/ip')
        def ip():
            return request.remote_addr

        if trusted:
            test_app.wsgi_app = ProxyFix(test_app.wsgi_app, x_for=trusted, x_proto=trusted)
        return test_app.test_client()

    def test_without_proxy_header_is_ignored(self):
        c = self._ip_app(0)
        resp = c.get('/ip', headers={'X-Forwarded-For': '203.0.113.7'}, environ_base={'REMOTE_ADDR': '10.0.0.5'})
        assert resp.data == b'10.0.0.5'

    def test_with_one_proxy_uses_client_ip(self):
        c = self._ip_app(1)
        resp = c.get('/ip', headers={'X-Forwarded-For': '203.0.113.7'}, environ_base={'REMOTE_ADDR': '10.0.0.5'})
        assert resp.data == b'203.0.113.7'

    def test_spoofed_header_is_not_trusted_beyond_proxy(self):
        # Client sendet selbst X-Forwarded-For, NPM hängt die echte IP an: es zählt die letzte
        c = self._ip_app(1)
        resp = c.get('/ip', headers={'X-Forwarded-For': '1.2.3.4, 203.0.113.7'}, environ_base={'REMOTE_ADDR': '10.0.0.5'})
        assert resp.data == b'203.0.113.7'


class TestBackgroundExport:
    """Exporte laufen im Hintergrund (sonst 504 vom Reverse-Proxy bei vielen Touren)."""

    FORM = {'start_date': '2024-01-01', 'end_date': '2024-12-31',
            'komoot_api_key': 'user@example.com:secret', 'async': '1'}

    @pytest.fixture(autouse=True)
    def _ohne_rate_limit(self):
        import app as app_module
        app_module.limiter.reset()   # die Tests posten öfter als das Limit von 10 pro Stunde
        yield

    def _wait(self, client, job_id, timeout=5):
        import time
        end = time.time() + timeout
        while time.time() < end:
            st = client.get(f'/export/status/{job_id}').get_json()
            if st['status'] != 'running':
                return st
            time.sleep(0.05)
        raise AssertionError('Export wurde nicht fertig')

    def test_download_job_with_progress_and_result(self, client, monkeypatch):
        import app as app_module
        seen = []

        def fake_export(config, lang='en', progress=None):
            for stage, n in (('login', 0), ('tours', 1), ('tours', 2), ('saving', 2)):
                progress(stage, n)
                seen.append(stage)
            return b'PK\x05\x06' + b'\x00' * 18

        monkeypatch.setattr(app_module, 'export_tracks', fake_export)
        resp = client.post('/export', data=dict(self.FORM, storage_type='download', export_name='Urlaub'))
        assert resp.status_code == 202
        job_id = resp.get_json()['job_id']
        st = self._wait(client, job_id)
        assert st['status'] == 'done' and st['download'] is True and seen[-1] == 'saving'
        res = client.get(f'/export/result/{job_id}')
        assert res.status_code == 200 and res.mimetype == 'application/zip'
        assert 'Urlaub.zip' in res.headers['Content-Disposition']
        res.close()
        assert client.get(f'/export/result/{job_id}').status_code == 404   # nur einmal abholbar

    def test_storage_job_reports_message(self, client, monkeypatch):
        import app as app_module
        monkeypatch.setattr(app_module, 'export_tracks', lambda config, lang='en', progress=None: '3 Touren exportiert.')
        resp = client.post('/export', data=dict(self.FORM, storage_type='webdav', webdav_url='https://dav.example', webdav_username='u', webdav_password='p'))
        st = self._wait(client, resp.get_json()['job_id'])
        assert st == {**st, 'status': 'done', 'message': '3 Touren exportiert.', 'download': False}

    def test_error_job_reports_error(self, client, monkeypatch):
        import app as app_module
        from exporter import ExportError

        def fake_export(config, lang='en', progress=None):
            raise ExportError('login_wrong_password', lang=lang)

        monkeypatch.setattr(app_module, 'export_tracks', fake_export)
        resp = client.post('/export', data=dict(self.FORM, storage_type='download'))
        st = self._wait(client, resp.get_json()['job_id'])
        assert st['status'] == 'error' and st['message']

    def test_unknown_job(self, client):
        resp = client.get('/export/status/' + 'x' * 24)
        assert resp.status_code == 404 and resp.get_json()['status'] == 'unknown'
        assert client.get('/export/status/../etc').status_code == 404

    def test_too_many_jobs(self, client, monkeypatch):
        import app as app_module
        import jobs
        monkeypatch.setattr(jobs, 'MAX_RUNNING_JOBS', 0)
        monkeypatch.setattr(app_module, 'export_tracks', lambda config, lang='en', progress=None: 'x')
        resp = client.post('/export', data=dict(self.FORM, storage_type='download'))
        assert resp.status_code == 503 and resp.get_json()['status'] == 'error'

    def test_api_async(self, client, monkeypatch):
        import app as app_module
        monkeypatch.setattr(app_module, 'export_tracks', lambda config, lang='en', progress=None: 'ok')
        resp = client.post('/api/export', json={'start_date': '2024-01-01', 'end_date': '2024-12-31',
                                                'komoot_api_key': 'user@example.com:secret', 'storage_type': 'webdav',
                                                'webdav_url': 'https://dav.example', 'webdav_username': 'u',
                                                'webdav_password': 'p', 'async': True})
        assert resp.status_code == 202
        job_id = resp.get_json()['job_id']
        import time
        for _ in range(100):
            st = client.get(f'/api/export/status/{job_id}').get_json()
            if st['status'] != 'running':
                break
            time.sleep(0.05)
        assert st['status'] == 'done' and st['message'] == 'ok'

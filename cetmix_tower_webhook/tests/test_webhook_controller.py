# Copyright (C) 2025 Cetmix OÜ
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import ast
import json
from unittest.mock import patch

from odoo.tests import HttpCase, tagged
from odoo.tools import mute_logger


@tagged("-at_install", "post_install")
class TestCxTowerWebhookController(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        # Authenticator that always allows requests
        cls.authenticator = env["cx.tower.webhook.authenticator"].create(
            {"name": "Always OK", "code": "result = {'allowed': True}"}
        )
        # POST webhook
        cls.webhook_post = env["cx.tower.webhook"].create(
            {
                "name": "Test Webhook POST",
                "endpoint": "webhook_post",
                "method": "post",
                "authenticator_id": cls.authenticator.id,
                "code": "result = {'exit_code': 0, 'message': 'POST ok'}",
            }
        )
        # GET webhook
        cls.webhook_get = env["cx.tower.webhook"].create(
            {
                "name": "Test Webhook GET",
                "endpoint": "webhook_get",
                "method": "get",
                "authenticator_id": cls.authenticator.id,
                "code": "result = {'exit_code': 0, 'message': 'GET ok'}",
            }
        )
        # Log model
        cls.Log = env["cx.tower.webhook.log"]

    def url_for(self, endpoint):
        """Helper to build webhook url"""
        url = f"/cetmix_tower_webhooks/{endpoint}"
        return self.base_url() + url

    def assert_log(self, log=None, request_payload=None, **expected):
        """
        Universal log checker for webhook log model.
        Checks expected field values and substrings.
        """
        self.assertIsNotNone(log, "Log record was not created")
        if request_payload is not None:
            try:
                log_payload = log.request_payload
                # try to convert both to Python dict for comparison
                if isinstance(log_payload, str):
                    log_payload = log_payload.strip()
                self.assertDictEqual(
                    json.loads(
                        log_payload.replace("'", '"')
                    ),  # try to make JSON from possible str(dict)
                    json.loads(request_payload),
                )
            except Exception as ex:
                self.fail(
                    f"Payload comparison failed: {ex}\nLog: {log.request_payload}\nExpected: {request_payload}"  # noqa: E501
                )
        for field, value in expected.items():
            if field == "request_payload":
                continue  # Already checked
            actual = getattr(log, field)
            self.assertEqual(actual, value, f"{field}: expected {value}, got {actual}")

    def test_post_webhook_success(self):
        """Success test for POST request with correct payload."""
        data = json.dumps({"some": "data"})
        response = self.url_open(
            self.url_for(self.webhook_post.endpoint),
            data=data,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"POST ok", response.content)

        log = self.Log.search([("webhook_id", "=", self.webhook_post.id)])
        self.assert_log(
            log,
            code_status="success",
            authentication_status="success",
            http_status=200,
            endpoint=self.webhook_post.endpoint,
            request_payload=data,
        )

    def test_get_webhook_success(self):
        """Success test for GET request with correct payload."""
        response = self.url_open(
            f"{self.url_for(self.webhook_get.endpoint)}?foo=bar",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"GET ok", response.content)

        log = self.Log.search([("webhook_id", "=", self.webhook_get.id)])
        self.assert_log(
            log,
            code_status="success",
            authentication_status="success",
            http_status=200,
            endpoint=self.webhook_get.endpoint,
        )
        self.assertIn("foo", log.request_payload)

    def test_webhook_not_found(self):
        """Test request to a non-existing webhook endpoint."""
        data = json.dumps({"test": 1})
        response = self.url_open(
            self.url_for("missing"),
            data=data,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 404)
        self.assertIn(b"Webhook not found", response.content)

        log = self.Log.search([("webhook_id", "=", False)])
        self.assert_log(
            log,
            code_status="skipped",
            authentication_status="failed",
            http_status=404,
            endpoint="missing",
            error_message="Webhook not found",
            request_payload=data,
        )

    def test_wrong_method(self):
        """
        Test GET request to POST-only webhook.
        """
        response = self.url_open(
            self.url_for(self.webhook_post.endpoint),
        )
        self.assertEqual(response.status_code, 404)
        self.assertIn(b"Webhook not found", response.content)

        log = self.Log.search([("webhook_id", "=", False)])
        self.assert_log(
            log,
            code_status="skipped",
            authentication_status="failed",
            http_status=404,
            error_message="Webhook not found",
            endpoint=self.webhook_post.endpoint,
            request_method="get",
        )

    def test_missing_payload_post(self):
        """
        Test POST request with empty payload.
        """
        # use opener instead of url_open to avoid checking of data
        response = self.opener.post(
            self.url_for(self.webhook_post.endpoint),
            timeout=1200000,
            headers={"Content-Type": "application/json"},
            allow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"POST ok", response.content)

        log = self.Log.search([("webhook_id", "=", self.webhook_post.id)])
        self.assert_log(
            log,
            code_status="success",
            authentication_status="success",
            http_status=200,
            endpoint=self.webhook_post.endpoint,
            request_payload="{}",
        )

    def test_authentication_failed(self):
        """
        Test POST request with authenticator that always denies.
        """
        bad_auth = self.env["cx.tower.webhook.authenticator"].create(
            {
                "name": "Never OK",
                "code": "result = {'allowed': False, 'custom_message': 'Forbidden'}",
            }
        )
        webhook = self.env["cx.tower.webhook"].create(
            {
                "name": "Forbidden Webhook",
                "endpoint": "forbidden",
                "method": "post",
                "authenticator_id": bad_auth.id,
                "code": "result = {'exit_code': 0, 'message': 'Should not run'}",
            }
        )
        data = json.dumps({"fail": 1})
        response = self.url_open(
            self.url_for(webhook.endpoint),
            data=data,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn(b"Authentication not allowed", response.content)

        log = self.Log.search([("webhook_id", "=", webhook.id)])
        self.assert_log(
            log,
            code_status="skipped",
            authentication_status="failed",
            http_status=403,
            endpoint=webhook.endpoint,
            request_payload=data,
        )

    def test_webhook_code_failure(self):
        """
        Test POST request to a webhook that raises an exception in code.
        """
        self.webhook_post.code = "raise Exception('Some error!')"
        response = self.url_open(
            self.url_for(self.webhook_post.endpoint),
            data=json.dumps({}),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"message": "Webhook error"})

        log = self.Log.search([("webhook_id", "=", self.webhook_post.id)])
        self.assert_log(
            log,
            code_status="failed",
            authentication_status="success",
            http_status=500,
            endpoint=self.webhook_post.endpoint,
            request_payload="{}",
        )
        self.assertIn("Some error!", log.error_message)

    def test_json_headers_are_stored(self):
        """
        Test that request headers and payload are saved in webhook log record.
        """
        payload = {"foo": "bar"}
        headers = {"X-Test-Header": "xxx", "Content-Type": "application/json"}
        response = self.url_open(
            self.url_for(self.webhook_post.endpoint),
            data=json.dumps(payload),
            headers=headers,
        )

        log = self.Log.search([("webhook_id", "=", self.webhook_post.id)])
        self.assert_log(
            log,
            code_status="success",
            authentication_status="success",
            http_status=200,
            endpoint=self.webhook_post.endpoint,
        )
        self.assertIn("foo", log.request_payload)
        self.assertIn("X-Test-Header", log.request_headers)
        self.assertIn(log.result_message, response.text)

    def test_log_contains_ip(self):
        """
        Test that the log contains the client's IP address and country (if available).
        """
        payload = {"check": "ip"}
        self.url_open(
            self.url_for(self.webhook_post.endpoint),
            data=json.dumps(payload),
            headers={"Content-Type": "application/json"},
        )

        log = self.Log.search([("webhook_id", "=", self.webhook_post.id)])
        self.assertTrue(log.ip_address)

    def test_inactive_webhook(self):
        """Test that inactive webhooks are not callable."""
        self.webhook_post.active = False
        response = self.url_open(
            self.url_for(self.webhook_post.endpoint),
            data=json.dumps({"a": 1}),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 404)
        self.assertIn(b"Webhook not found", response.content)

    def test_authenticator_code_raises(self):
        """
        Test that if authenticator's code raises an error,
        proper log is created and 403 returned.
        """
        bad_auth = self.env["cx.tower.webhook.authenticator"].create(
            {"name": "Broken Auth", "code": "raise Exception('auth fail')"}
        )
        webhook = self.env["cx.tower.webhook"].create(
            {
                "name": "Web with bad auth",
                "endpoint": "bad_auth",
                "method": "post",
                "authenticator_id": bad_auth.id,
                "code": "result = {'exit_code': 0, 'message': 'Should not run'}",
            }
        )
        response = self.url_open(
            self.url_for(webhook.endpoint),
            data=json.dumps({"x": 1}),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"message": "Webhook error"})

        log = self.Log.search([("webhook_id", "=", webhook.id)])
        self.assert_log(
            log,
            code_status="skipped",
            authentication_status="failed",
            http_status=403,
            endpoint=webhook.endpoint,
        )
        self.assertIn("auth fail", log.error_message)

    def test_post_webhook_json_content_type(self):
        """
        Test POST request with content_type json.
        """
        self.webhook_post.content_type = "json"
        self.webhook_post.code = "result = {'exit_code': 0, 'message': 'POST JSON ok'}"

        data = json.dumps({"json_test": "ok"})
        response = self.url_open(
            self.url_for(self.webhook_post.endpoint),
            data=data,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"POST JSON ok", response.content)

        log = self.Log.search([("webhook_id", "=", self.webhook_post.id)])
        self.assert_log(
            log,
            code_status="success",
            authentication_status="success",
            http_status=200,
            endpoint=self.webhook_post.endpoint,
            request_payload=data,
        )

    def test_post_webhook_form_content_type(self):
        """
        Test POST request with content_type form.
        """
        self.webhook_post.content_type = "form"
        self.webhook_post.code = "result = {'exit_code': 0, 'message': 'POST FORM ok'}"

        data = {"form_field": "ok"}
        response = self.url_open(
            self.url_for(self.webhook_post.endpoint),
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"POST FORM ok", response.content)

        log = self.Log.search([("webhook_id", "=", self.webhook_post.id)])
        self.assertIn("form_field", log.request_payload)

    def test_authenticator_ipv4_and_ipv6(self):
        """
        Test IP filter for IPv4, IPv6, and networks
        by monkeypatching REMOTE_ADDR in environ.
        """
        auth = self.env["cx.tower.webhook.authenticator"].create(
            {
                "name": "IP Test",
                "allowed_ip_addresses": "203.0.113.5,2001:db8::42,198.51.100.0/24,2001:db8:abcd::/48",  # noqa: E501
                "code": "result = {'allowed': True}",
            }
        )
        webhook = self.env["cx.tower.webhook"].create(
            {
                "name": "IP Webhook",
                "endpoint": "webhook_iptest",
                "method": "post",
                "authenticator_id": auth.id,
                "code": "result = {'exit_code': 0, 'message': 'IP OK'}",
            }
        )

        data = json.dumps({"ip": "test"})

        def do_req(ip):
            # Patch _get_remote_addr to simulate requests coming
            # from different IP addresses
            with patch(
                "odoo.addons.cetmix_tower_webhook.controllers.main.CetmixTowerWebhookController._get_remote_addr",
                return_value=ip,
            ):
                return self.url_open(
                    self.url_for(webhook.endpoint),
                    data=data,
                    headers={"Content-Type": "application/json"},
                )

        # IPv4 address allowed
        resp = do_req("203.0.113.5")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"IP OK", resp.content)

        # IPv6 address allowed
        resp = do_req("2001:db8::42")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"IP OK", resp.content)

        # IPv4 network allowed
        resp = do_req("198.51.100.99")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"IP OK", resp.content)

        # IPv6 network allowed
        resp = do_req("2001:db8:abcd::abcd")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"IP OK", resp.content)

        # Denied IPv4 address
        resp = do_req("203.0.113.99")
        self.assertEqual(resp.status_code, 403)
        self.assertIn(b"Address not allowed", resp.content)

        # Denied IPv6 address
        resp = do_req("2001:db8:ffff::1")
        self.assertEqual(resp.status_code, 403)
        self.assertIn(b"Address not allowed", resp.content)

    def _make_proxy_webhook(
        self,
        allowed,
        trusted=None,
        code="result = {'exit_code': 0, 'message': 'OK via proxy'}",
    ):
        """
        Helper to create a webhook with a dedicated authenticator configured
        for proxy-aware tests.
        """
        auth = self.env["cx.tower.webhook.authenticator"].create(
            {
                "name": "Proxy Aware",
                "allowed_ip_addresses": allowed,
                "trusted_proxy_ips": trusted or "",
                "code": "result = {'allowed': True}",
            }
        )
        wh = self.env["cx.tower.webhook"].create(
            {
                "name": "Proxy Webhook",
                "endpoint": "proxy_webhook",
                "method": "post",
                "authenticator_id": auth.id,
                "code": code,
            }
        )
        return wh, auth

    def test_proxy_headers_ignored_without_trusted_proxy(self):
        """
        When trusted_proxy_ips is empty, XFF/X-Real-IP must be ignored.
        We fallback to immediate peer (proxy IP), which is not allowed -> 403.
        """
        # Allow only the real client network, not the proxy itself
        webhook, _auth = self._make_proxy_webhook(
            allowed="203.0.113.0/24", trusted=None
        )

        data = json.dumps({"k": "v"})
        proxy_ip = "10.0.0.5"  # immediate peer (undocumented as trusted)
        headers = {
            "Content-Type": "application/json",
            "X-Forwarded-For": "203.0.113.7, 10.0.0.5",  # should be ignored
            "X-Real-IP": "203.0.113.7",  # should be ignored
        }
        with patch(
            "odoo.addons.cetmix_tower_webhook.controllers.main.CetmixTowerWebhookController._get_remote_addr",
            return_value=proxy_ip,
        ):
            resp = self.url_open(
                self.url_for(webhook.endpoint), data=data, headers=headers
            )

        self.assertEqual(resp.status_code, 403)
        self.assertIn(b"Address not allowed", resp.content)

    def test_proxy_xff_honored_with_trusted_proxy(self):
        """
        With trusted proxy configured, take the left-most IP from X-Forwarded-For.
        """
        webhook, _auth = self._make_proxy_webhook(
            allowed="203.0.113.0/24",
            trusted="10.0.0.5",
            code="result = {'exit_code': 0, 'message': 'OK XFF'}",
        )

        data = json.dumps({"k": "v"})
        proxy_ip = "10.0.0.5"
        headers = {
            "Content-Type": "application/json",
            # XFF list: client, proxy
            "X-Forwarded-For": "203.0.113.7, 10.0.0.5",
        }
        with patch(
            "odoo.addons.cetmix_tower_webhook.controllers.main.CetmixTowerWebhookController._get_remote_addr",
            return_value=proxy_ip,
        ):
            resp = self.url_open(
                self.url_for(webhook.endpoint), data=data, headers=headers
            )

        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"OK XFF", resp.content)

    def test_proxy_x_real_ip_fallback_when_xff_missing(self):
        """
        If XFF is missing/invalid but trusted proxy is set, fall back to X-Real-IP.
        """
        webhook, _auth = self._make_proxy_webhook(
            allowed="203.0.113.0/24",
            trusted="10.0.0.5",
            code="result = {'exit_code': 0, 'message': 'OK X-Real-IP'}",
        )

        data = json.dumps({"k": "v"})
        proxy_ip = "10.0.0.5"
        headers = {
            "Content-Type": "application/json",
            "X-Forwarded-For": "garbage, not_an_ip",  # invalids should be skipped
            "X-Real-IP": "203.0.113.8",
        }
        with patch(
            "odoo.addons.cetmix_tower_webhook.controllers.main.CetmixTowerWebhookController._get_remote_addr",
            return_value=proxy_ip,
        ):
            resp = self.url_open(
                self.url_for(webhook.endpoint), data=data, headers=headers
            )

        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"OK X-Real-IP", resp.content)

    def test_proxy_invalid_headers_fall_back_to_immediate_peer(self):
        """
        If headers are invalid even with trusted proxy, fall back to immediate peer.
        Since the proxy IP is not in allowlist, the request is denied.
        """
        webhook, _auth = self._make_proxy_webhook(
            allowed="203.0.113.0/24",  # does NOT include proxy IP
            trusted="10.0.0.5",
        )

        data = json.dumps({"k": "v"})
        proxy_ip = "10.0.0.5"
        headers = {
            "Content-Type": "application/json",
            "X-Forwarded-For": "not_an_ip, also_bad",
            "X-Real-IP": "bad_ip_value",
        }
        with patch(
            "odoo.addons.cetmix_tower_webhook.controllers.main.CetmixTowerWebhookController._get_remote_addr",
            return_value=proxy_ip,
        ):
            resp = self.url_open(
                self.url_for(webhook.endpoint), data=data, headers=headers
            )

        self.assertEqual(resp.status_code, 403)
        self.assertIn(b"Address not allowed", resp.content)

    def test_proxy_allows_via_immediate_peer_when_proxy_ip_in_allowlist(self):
        """
        If headers are ignored/invalid, but the proxy IP itself is allowed,
        access should be granted based on immediate peer.
        """
        webhook, _auth = self._make_proxy_webhook(
            allowed="10.0.0.5",  # allow the proxy itself
            trusted="",  # no trusted proxies => headers ignored
            code="result = {'exit_code': 0, 'message': 'OK immediate peer'}",
        )

        data = json.dumps({"k": "v"})
        proxy_ip = "10.0.0.5"
        headers = {
            "Content-Type": "application/json",
            "X-Forwarded-For": "203.0.113.7",  # should be ignored
        }
        with patch(
            "odoo.addons.cetmix_tower_webhook.controllers.main.CetmixTowerWebhookController._get_remote_addr",
            return_value=proxy_ip,
        ):
            resp = self.url_open(
                self.url_for(webhook.endpoint), data=data, headers=headers
            )

        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"OK immediate peer", resp.content)


@tagged("-at_install", "post_install")
class TestCxTowerWebhookMasking(HttpCase):
    """Secrets and credentials in webhook responses and logs"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Key = cls.env["cx.tower.key"]
        cls.Log = cls.env["cx.tower.webhook.log"]
        cls.placeholder = cls.Key.SECRET_VALUE_PLACEHOLDER
        cls.auth_key = cls._create_secret("WEBHOOK_AUTH", "part_auth")
        cls.code_key = cls._create_secret("WEBHOOK_CODE", "part_code")
        cls.authenticator = cls.env["cx.tower.webhook.authenticator"].create(
            {"name": "Masking", "code": cls._allow("WEBHOOK_AUTH")}
        )
        cls.webhook = cls.env["cx.tower.webhook"].create(
            {
                "name": "Masking",
                "endpoint": "masking",
                "authenticator_id": cls.authenticator.id,
                "code": cls._message("'done'"),
            }
        )

    @classmethod
    def _create_secret(cls, reference, value):
        return cls.Key.create(
            {
                "name": reference,
                "reference": reference,
                "secret_value": value,
                "key_type": "s",
            }
        )

    @staticmethod
    def _allow(reference):
        """Authenticator code that uses a secret and allows the request"""
        return f"secret = #!cxtower.secret.{reference}!#\n" "result = {'allowed': True}"

    @staticmethod
    def _message(message, exit_code=0):
        """Webhook code that uses a secret and returns a message"""
        return (
            "secret = #!cxtower.secret.WEBHOOK_CODE!#\n"
            f"result = {{'exit_code': {exit_code}, 'message': {message}}}"
        )

    def _call(self, payload=None, headers=None, **url_open_kwargs):
        """Call the webhook and return the response and the log"""
        url_open_kwargs.setdefault("data", json.dumps(payload or {"a": 1}))
        known_logs = self.Log.search([])
        response = self.url_open(
            url_open_kwargs.pop("url", "/cetmix_tower_webhooks/masking"),
            headers={"Content-Type": "application/json", **(headers or {})},
            **url_open_kwargs,
        )
        log = self.Log.search([]) - known_logs
        self.assertEqual(len(log), 1)
        return response, log

    def _assert_not_exposed(self, response, log, *texts):
        """Check that the texts are neither in the response nor in the log"""
        # Every readable part of a secret contains "part_"
        shown = [response.text] + [
            value for value in log.read()[0].values() if isinstance(value, str)
        ]
        for text in ("part_", *texts):
            for value in shown:
                self.assertNotIn(text, value)

    # ---- Errors

    def test_authenticator_crash(self):
        """The caller gets neither the code nor the secret, the log has the error"""
        self.authenticator.code = """
token=#!cxtower.secret.WEBHOOK_AUTH!#
signature = headers.get('X-Hub-Signature-256')
expected_signature = 'sha256=' + hmac.new(
    token.encode(), raw_data, hashlib.sha256
).hexdigest()
if hmac.compare_digest(expected_signature, signature):
    result = {"allowed": True, "message": "Ciao!"}
"""
        response, log = self._call()
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"message": "Webhook error"})
        self.assertIn("TypeError", log.error_message)
        self.assertEqual(log.authentication_status, "failed")
        self._assert_not_exposed(response, log, "compare_digest(", "expected_signature")

    def test_webhook_crash(self):
        """The caller gets neither the code nor the secret, the log has the error"""
        for crash, error in (
            ("{}['nokey']", "KeyError: 'nokey'"),
            ("raise UserError('bad ' + secret)", f"bad {self.placeholder}"),
            ("result = 'not a dict'", "result is not a dict"),
        ):
            with self.subTest(crash=crash):
                self.webhook.code = f"{self._message(1)}\n{crash}"
                response, log = self._call()
                self.assertEqual(response.status_code, 500)
                self.assertEqual(response.json(), {"message": "Webhook error"})
                self.assertIn(error, log.error_message)
                self.assertFalse(log.result_message)
                self.assertEqual(log.code_status, "failed")
                self._assert_not_exposed(response, log, "exit_code")

    def test_exception_with_secret(self):
        """Secrets rewritten by Python are masked in the log"""
        for value in (
            "part_one\npart_two",
            "part_one'part_two",
            "part_one\\wpart_two",
            "part_one\tpart_two",
        ):
            self.auth_key.secret_value = value
            self.code_key.secret_value = value
            for record in (self.webhook, self.authenticator):
                with self.subTest(value=value, record=record), self.cr.savepoint():
                    record.code = (
                        "secret = #!cxtower.secret.WEBHOOK_CODE!#\n"
                        "raise Exception('bad ' + secret)"
                    )
                    # Python warns about `\\w` in the code
                    with mute_logger("py.warnings"):
                        response, log = self._call()
                    self.assertEqual(response.json(), {"message": "Webhook error"})
                    self.assertIn(
                        f"Exception: bad {self.placeholder}", log.error_message
                    )
                    self._assert_not_exposed(response, log)

    def test_fixed_message_with_short_secret(self):
        """A short secret does not change the texts of the controller"""
        self.code_key.secret_value = "e"
        self.webhook.code = f"{self._message(1)}\n1/0"
        response, _log = self._call()
        self.assertEqual(response.json(), {"message": "Webhook error"})

    # ---- Headers and payload

    def test_headers(self):
        """Credentials are masked by name, secrets are masked by value"""
        response, log = self._call(
            headers={
                "Authorization": "Bearer unknown_1",
                "Cookie": "session_id=unknown_2",
                "X-Api-Key": "unknown_3",
                "X-Hub-Signature-256": "unknown_4",
                "X-Harmless": "before part_auth after part_code",
            }
        )
        self.assertEqual(response.status_code, 200)
        headers = ast.literal_eval(log.request_headers)
        for name in ("Authorization", "Cookie", "X-Api-Key", "X-Hub-Signature-256"):
            self.assertEqual(headers[name], self.placeholder)
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertEqual(
            headers["X-Harmless"], f"before {self.placeholder} after {self.placeholder}"
        )
        self._assert_not_exposed(response, log, "unknown_")

    def test_payload(self):
        """Payload is masked at any depth"""
        self.auth_key.secret_value = "part_one\npart_two"
        self.code_key.secret_value = "123456"
        masked = self.placeholder
        for payload, expected in (
            (
                {
                    "nested": [{"Password": "x"}, {"a": {"my_token": ["x", {"b": 1}]}}],
                    "secret": {"a": "x"},
                    "text": "a part_one\npart_two b",
                    "number": 123456,
                    "longer_number": 91234567,
                    "harmless": [1, 1.5, None, True, "x"],
                },
                {
                    "nested": [{"Password": masked}, {"a": {"my_token": masked}}],
                    "secret": masked,
                    "text": f"a {masked} b",
                    "number": masked,
                    "longer_number": masked,
                    "harmless": [1, 1.5, None, True, "x"],
                },
            ),
            (
                [{"key": "x"}, "part_one\npart_two", 1],
                [{"key": masked}, masked, 1],
            ),
            # Keys that become equal
            (
                {"part_one\npart_two": 1, masked: 2, "a": 3},
                {masked: 1, f"{masked} (2)": 2, "a": 3},
            ),
        ):
            with self.subTest(payload=payload):
                response, log = self._call(payload)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(ast.literal_eval(log.request_payload), expected)

        # The same value as one of the fixed messages
        self.auth_key.secret_value = "OK"
        _response, log = self._call("OK")
        self.assertEqual(log.request_payload, masked)

        # Real and escaped line breaks
        self.auth_key.secret_value = "part_one\npart_two\\npart_three"
        response, log = self._call({"a": "part_one\npart_two\\npart_three"})
        self._assert_not_exposed(response, log)

    def test_form_and_get_payload(self):
        """Form payload and GET parameters are masked"""
        self.webhook.content_type = "form"
        response, log = self._call(
            data={"password": "unknown_1", "a": "x part_auth", "b": "c"},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        self.assertEqual(
            ast.literal_eval(log.request_payload),
            {"password": self.placeholder, "a": f"x {self.placeholder}", "b": "c"},
        )
        self._assert_not_exposed(response, log, "unknown_")

        self.webhook.method = "get"
        self.auth_key.secret_value = "part_one"
        response, log = self._call(
            url="/cetmix_tower_webhooks/masking?part_one=1&part_code=2&token=unknown_1",
            data=None,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            ast.literal_eval(log.request_payload),
            {
                self.placeholder: "1",
                f"{self.placeholder} (2)": "2",
                "token": self.placeholder,
            },
        )
        self._assert_not_exposed(response, log, "unknown_")

    def test_denied_ip_and_unknown_endpoint(self):
        """Requests that do not reach the code are masked too"""
        request = {
            "payload": {"token": "unknown_1", "a": "b"},
            "headers": {"Authorization": "unknown_2"},
        }
        response, log = self._call(url="/cetmix_tower_webhooks/missing", **request)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"message": "Webhook not found"})
        self.assertEqual(
            ast.literal_eval(log.request_payload),
            {"token": self.placeholder, "a": "b"},
        )
        self._assert_not_exposed(response, log, "unknown_")

        self.authenticator.allowed_ip_addresses = "203.0.113.5"
        request["payload"]["a"] = "part_auth part_code"
        response, log = self._call(**request)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"message": "Address not allowed"})
        self.assertEqual(log.error_message, "Address not allowed")
        self._assert_not_exposed(response, log, "unknown_")

    def test_forwarded_ip_address(self):
        """A secret sent as the client address is masked"""
        response, log = self._call(headers={"X-Forwarded-For": "part_auth, 10.0.0.1"})
        self.assertEqual(log.ip_address, self.placeholder)
        self.assertEqual(
            ast.literal_eval(log.request_headers)["X-Forwarded-For"],
            f"{self.placeholder}, 10.0.0.1",
        )
        self._assert_not_exposed(response, log)

    def test_masking_failure(self):
        """The data is not shown if it cannot be masked"""
        with (
            patch.object(
                self.registry["cx.tower.webhook"],
                "_mask_webhook_data",
                side_effect=ValueError("part_auth"),
            ),
            self.assertLogs(
                "odoo.addons.cetmix_tower_webhook.controllers.main", "ERROR"
            ) as logger,
        ):
            response, log = self._call({"a": "part_auth"})
        self.assertEqual(response.json(), {"message": "Webhook error"})
        self.assertEqual(log.error_message, self.placeholder)
        self.assertEqual(log.request_headers, self.placeholder)
        self.assertEqual(log.request_payload, self.placeholder)
        self._assert_not_exposed(response, log)
        self.assertNotIn("part_", "".join(logger.output))

    def test_code_receives_original_data(self):
        """Only the log is masked, not the data the code works with"""
        self.authenticator.code = (
            "secret = #!cxtower.secret.WEBHOOK_AUTH!#\n"
            "result = {'allowed': headers['X-Token'] == secret "
            "and payload['token'] == secret}"
        )
        self.webhook.code = (
            "ok = len(headers['X-Token']) == 9 and len(payload['token']) == 9\n"
            "result = {'exit_code': 0, 'message': str(ok)}"
        )
        response, log = self._call({"token": "part_auth"}, {"X-Token": "part_auth"})
        self.assertEqual(response.json(), {"message": "True"})
        self._assert_not_exposed(response, log)

    def test_payload_used_as_authenticator_result(self):
        """Masking the authenticator result does not change the payload"""
        self.authenticator.code = (
            "secret = #!cxtower.secret.WEBHOOK_AUTH!#\nresult = payload"
        )
        self.webhook.code = (
            "result = {'exit_code': 0, 'message': str(len(payload['message']['a']))}"
        )
        response, log = self._call({"allowed": True, "message": {"a": "part_auth"}})
        self.assertEqual(response.json(), {"message": str(len("part_auth"))})
        self._assert_not_exposed(response, log)

    # ---- Messages

    def test_message_types(self):
        """Secrets are masked in a message of any type, which keeps its type"""
        masked = self.placeholder
        for message, expected in (
            ("'a ' + secret", f"a {masked}"),
            # Secret of the authenticator
            ("{'h': headers['X-Harmless']}", {"h": masked}),
            ("{secret: 1, headers['X-Harmless']: 2}", {masked: 1, f"{masked} (2)": 2}),
            ("[secret, 1]", [masked, 1]),
            ("(secret, 1)", [masked, 1]),
            ("{'a': (secret, 1)}", {"a": [masked, 1]}),
            ("{}", "OK"),
            ("[]", "OK"),
            ("None", "OK"),
        ):
            with self.subTest(message=message):
                self.webhook.code = self._message(message)
                response, log = self._call(headers={"X-Harmless": "part_auth"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {"message": expected})
                self.assertEqual(log.code_status, "success")
                self.assertFalse(log.error_message)
                self._assert_not_exposed(response, log)

    def test_message_non_zero_exit_code(self):
        """The message set by the code is returned as text"""
        self.code_key.secret_value = "part_\u00e9"
        for message, expected in (
            ("'a ' + secret", f"a {self.placeholder}"),
            ("{'a': secret}", f"{{'a': '{self.placeholder}'}}"),
            ("secret.encode()", self.placeholder),
            ("b'\\xff'", "b'\\xff'"),
            ("None", "None"),
        ):
            with self.subTest(message=message):
                self.webhook.code = self._message(message, exit_code=1)
                response, log = self._call()
                self.assertEqual(response.status_code, 500)
                self.assertEqual(response.json(), {"message": expected})
                self.assertEqual(log.error_message, expected)
                self.assertFalse(log.result_message)
                self._assert_not_exposed(response, log)

    def test_message_denied_authentication(self):
        """The message set by the authenticator is returned as text"""
        for message, expected in (
            ("'Go away ' + secret", f"Go away {self.placeholder}"),
            ("{'a': secret}", f"{{'a': '{self.placeholder}'}}"),
        ):
            with self.subTest(message=message):
                self.authenticator.code = (
                    "secret = #!cxtower.secret.WEBHOOK_AUTH!#\n"
                    f"result = {{'allowed': False, 'message': {message}}}"
                )
                response, log = self._call()
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json(), {"message": expected})
                self.assertEqual(log.error_message, expected)
                self._assert_not_exposed(response, log)

    def test_secret_part_of_another_secret(self):
        """Nothing is left of a secret that contains a secret of the other code"""
        for auth_value, code_value in (
            ("part_a", "part_a_part_b"),
            ("part_a_part_b", "part_a"),
        ):
            self.auth_key.secret_value = auth_value
            self.code_key.secret_value = code_value
            for message in ("headers['X-Harmless']", "{'a': headers['X-Harmless']}"):
                with self.subTest(auth_value=auth_value, message=message):
                    self.webhook.code = self._message(message)
                    response, log = self._call(headers={"X-Harmless": "part_a_part_b"})
                    self.assertIn(f'"{self.placeholder}"', response.text)
                    self._assert_not_exposed(response, log)

    def test_secret_changed_by_authenticator(self):
        """The new value of a secret changed by the authenticator is masked"""
        self.authenticator.code = (
            f"env['cx.tower.key'].browse({self.code_key.id})"
            ".write({'secret_value': 'part_new'})\n"
            "result = {'allowed': True}"
        )
        self.webhook.code = self._message("{'a': secret}")
        response, log = self._call({"old": "part_code", "new": "part_new"})
        self.assertEqual(response.json(), {"message": {"a": self.placeholder}})
        self._assert_not_exposed(response, log)

    def test_secret_in_secret(self):
        """A secret referenced inside another secret is masked"""
        self._create_secret("WEBHOOK_INNER", "part_inner")
        self.code_key.secret_value = '" + #!cxtower.secret.WEBHOOK_INNER!# + "'
        self.webhook.code = self._message("{'a': secret}")
        response, log = self._call({"a": "part_inner"})
        self.assertEqual(response.json(), {"message": {"a": self.placeholder}})
        self._assert_not_exposed(response, log)

    # ---- Changes made by the code

    def test_changes_made_by_code(self):
        """
        Changes are undone when the code crashes or the authentication is denied,
        and kept when the webhook returns a non-zero exit code.
        """
        write = (
            f"env['cx.tower.webhook'].browse({self.webhook.id})"
            ".write({'name': '%s'})\n"
        )
        allow = "result = {'allowed': True}"
        for auth_code, code, expected in (
            (write % "Denied" + "result = {'allowed': False}", "", "Initial"),
            (write % "Auth crash" + "1/0", "", "Initial"),
            (allow, write % "Crash" + "1/0", "Initial"),
            (allow, write % "Failed" + "result = {'exit_code': 1}", "Failed"),
        ):
            with self.subTest(auth_code=auth_code, code=code):
                self.authenticator.code = auth_code
                self.webhook.write(
                    {"name": "Initial", "code": code or "result = {'exit_code': 0}"}
                )
                self._call()
                self.webhook.invalidate_recordset()
                self.assertEqual(self.webhook.name, expected)

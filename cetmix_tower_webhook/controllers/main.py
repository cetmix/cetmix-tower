# Copyright (C) 2025 Cetmix OÜ
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import json
import logging

from odoo import http
from odoo.http import Response, request

_logger = logging.getLogger(__name__)

MESSAGE_OK = "OK"
MESSAGE_NOT_FOUND = "Webhook not found"
MESSAGE_ADDRESS_NOT_ALLOWED = "Address not allowed"
MESSAGE_AUTHENTICATION_NOT_ALLOWED = "Authentication not allowed"
MESSAGE_ERROR = "Webhook error"
# Texts set by the controller itself. They are never masked: a very short secret
# can be a part of them.
FIXED_MESSAGES = (
    MESSAGE_OK,
    MESSAGE_NOT_FOUND,
    MESSAGE_ADDRESS_NOT_ALLOWED,
    MESSAGE_AUTHENTICATION_NOT_ALLOWED,
    MESSAGE_ERROR,
)


class AuthenticationDeniedError(Exception):
    """The authenticator code worked and denied the request"""


class CetmixTowerWebhookController(http.Controller):
    """
    Handles incoming requests to Tower webhooks.
    """

    @http.route(
        ["/cetmix_tower_webhooks/<string:endpoint>"],
        type="http",
        auth="public",
        methods=["POST", "GET"],
        csrf=False,
        save_session=False,
    )
    def cetmix_webhook(self, endpoint, **kwargs):
        """
        Process an incoming webhook request.

        Workflow:
            1. Extract request headers, body, and HTTP method.
            2. Match the request against a registered webhook.
            3. Authenticate the request if required.
            4. Execute the webhook code.
            5. Log the request and return the response.

        Args:
            endpoint (str): The requested webhook endpoint.
            **kwargs: Additional request parameters.

        Returns:
            Response: HTTP JSON response containing the result message.
        """
        # Step 1: Extract request data
        headers = self._extract_webhook_request_headers()
        raw_data = self._extract_webhook_request_raw_data()
        http_method = request.httprequest.method.lower()

        # Step 2. Find webhook
        webhook = (
            request.env["cx.tower.webhook"]
            .sudo()
            .search(
                [
                    ("endpoint", "=", endpoint),
                    ("method", "=", http_method),
                    ("active", "=", True),
                ],
            )
        )
        payload = self._extract_webhook_request_payload(webhook)

        log_model = request.env["cx.tower.webhook.log"].sudo()
        log_values = log_model._prepare_values(
            webhook=webhook,
            endpoint=endpoint,
            request_method=http_method,
            request_payload=payload,
            request_headers=headers,
            authentication_status="not_required",
            code_status="skipped",
        )

        if not webhook:
            log_values.update(
                {
                    "authentication_status": "failed",
                    "http_status": 404,
                }
            )
            return self._finalize_webhook_response(
                message=MESSAGE_NOT_FOUND,
                error_message=MESSAGE_NOT_FOUND,
                **log_values,
            )

        # Secrets to hide in the log and in the response
        secrets = self._get_webhook_secrets(webhook)

        # Step 3. Authenticate
        auth_status, auth_error, http_auth_code = "success", None, 200
        auth_message = None
        if webhook.authenticator_id:
            if not webhook.authenticator_id.is_ip_allowed(self._get_remote_addr()):
                auth_status, auth_error, http_auth_code = (
                    "failed",
                    MESSAGE_ADDRESS_NOT_ALLOWED,
                    403,
                )
                log_values.update(
                    {
                        "error_message": auth_error,
                        "http_status": http_auth_code,
                        "authentication_status": auth_status,
                    }
                )
                return self._finalize_webhook_response(
                    message=auth_error,
                    secrets=secrets,
                    **log_values,
                )

            try:
                with request.env.cr.savepoint():
                    auth_result = webhook.authenticator_id.sudo().authenticate(
                        headers=headers,
                        raw_data=raw_data,
                        payload=payload,
                        known_secrets=secrets,
                    )
                    if not auth_result.get("allowed"):
                        # Raise to undo the changes made by the code
                        raise AuthenticationDeniedError(
                            auth_result.get(
                                "message", MESSAGE_AUTHENTICATION_NOT_ALLOWED
                            )
                        )
            except AuthenticationDeniedError as e:
                auth_status, auth_error, http_auth_code = "failed", str(e), 403
                auth_message = auth_error
            except Exception as e:
                # The code crashed: the caller must not know the details
                auth_status, auth_error, http_auth_code = "failed", str(e), 403
                auth_message = MESSAGE_ERROR
        else:
            auth_status = "not_required"

        if auth_status == "failed":
            # Authentication failed
            log_values.update(
                {
                    "error_message": auth_error,
                    "http_status": http_auth_code,
                    "authentication_status": auth_status,
                }
            )
            return self._finalize_webhook_response(
                message=auth_message,
                secrets=secrets,
                **log_values,
            )

        # The authenticator code can change a secret used by the webhook
        secrets = secrets + self._get_webhook_secrets(webhook)

        # Step 4. Execute webhook code
        code_status, error_message, http_code = "success", None, 200
        result_message = None
        try:
            with request.env.cr.savepoint():
                code_result = webhook.execute(
                    payload, headers=headers, known_secrets=secrets
                )
        except Exception as e:
            # The code crashed: the caller must not know the details
            code_status, error_message, http_code = "failed", str(e), 500
            message = MESSAGE_ERROR
        else:
            message = code_result.get("message")
            if code_result.get("exit_code") == 0:
                message = result_message = message or MESSAGE_OK
            else:
                # Changes made by the code are kept
                message = error_message = str(message)
                code_status, http_code = "failed", 500

        # Step 5. Update log
        log_values.update(
            {
                "code_status": code_status,
                "error_message": error_message,
                "http_status": http_code,
                "result_message": result_message,
                "authentication_status": auth_status,
            }
        )

        return self._finalize_webhook_response(
            message=message, secrets=secrets, **log_values
        )

    def _get_webhook_secrets(self, webhook):
        """
        Get the values of the secrets used by the webhook and its authenticator.

        Args:
            webhook (cx.tower.webhook): Webhook record.

        Returns:
            list: Secret values.
        """
        secrets = webhook._get_code_secret_values()
        if webhook.authenticator_id:
            secrets += webhook.authenticator_id.sudo()._get_code_secret_values()
        return secrets

    def _extract_webhook_request_payload(self, webhook):
        """
        Extract the request payload depending on HTTP method and content type.

        Args:
            webhook (cx.tower.webhook): Webhook record with configuration
                (may be empty).

        Returns:
            dict: Parsed payload as a dictionary. Empty if parsing fails.
        """
        http_method = request.httprequest.method
        try:
            if http_method.upper() == "POST":
                content_type = webhook.content_type if webhook else "json"
                return self._get_payload_by_content_type(content_type)
            elif http_method.upper() == "GET":
                return request.httprequest.args.to_dict(flat=True)
        except Exception:
            return {}
        return {}

    def _get_payload_by_content_type(self, content_type):
        """
        Return the request payload for POST requests according to content type.

        Args:
            content_type (str): Payload format, e.g. "json" or "form".

        Returns:
            dict: Parsed payload as a dictionary.
        """
        if content_type == "form":
            return request.httprequest.form.to_dict(flat=True)
        data = request.httprequest.data
        return json.loads(data or "{}") if data else {}

    def _extract_webhook_request_headers(self):
        """
        Extract request headers.

        Returns:
            dict: Request headers as a dictionary.
        """
        return dict(request.httprequest.headers)

    def _extract_webhook_request_raw_data(self):
        """
        Return raw request body.

        Returns:
            bytes: Raw HTTP request body.
        """
        return request.httprequest.data

    def _finalize_webhook_response(self, message, secrets=None, **kwargs):
        """
        Create a log entry and return final HTTP response.
        Secrets and sensitive headers are masked here for all the exits.

        Args:
            message (Any): Response message.
            secrets (list): Secret values to mask in the log and in the response.
            **kwargs: Log values for `cx.tower.webhook.log`.

        Returns:
            Response: HTTP JSON response with message and status code.
        """
        message = self._mask_message(message, secrets)
        for field in ("error_message", "result_message"):
            kwargs[field] = self._mask_message(kwargs.get(field), secrets)
        for field in ("request_headers", "request_payload"):
            kwargs[field] = self._mask_data(
                kwargs.get(field), secrets, mask_sensitive_names=True
            )
        kwargs["ip_address"] = self._mask_data(kwargs.get("ip_address"), secrets)

        try:
            with request.env.cr.savepoint():
                request.env["cx.tower.webhook.log"].sudo().create_from_call(**kwargs)
        except Exception:
            # don't break controller if logging fails
            _logger.error("Failed to create log entry", exc_info=True)

        return Response(
            status=kwargs.get("http_status") or 200,
            response=json.dumps({"message": message or ""}),
            content_type="application/json",
        )

    def _mask_message(self, message, secrets):
        """
        Mask secrets in a message unless the controller itself has set it.

        Args:
            message (Any): Message to mask.
            secrets (list): Secret values.

        Returns:
            Any: Masked message.
        """
        if isinstance(message, str) and message in FIXED_MESSAGES:
            return message
        return self._mask_data(message, secrets)

    def _mask_data(self, data, secrets, mask_sensitive_names=False):
        """
        Mask secrets in the data shown in the log or in the response.

        Args:
            data (Any): Data to mask.
            secrets (list): Secret values.
            mask_sensitive_names (bool): Mask values with sensitive names too.

        Returns:
            Any: Masked data. If masking fails, a placeholder is returned,
                so the unmasked data is never shown.
        """
        try:
            return request.env["cx.tower.webhook"]._mask_webhook_data(
                data, secrets, mask_sensitive_names
            )
        except Exception as e:
            # The error itself can contain the data
            _logger.error("Failed to mask webhook data: %s", type(e).__name__)
            return request.env["cx.tower.key"].SECRET_VALUE_PLACEHOLDER

    def _get_remote_addr(self):
        """
        Return the remote IP address of the current request.

        Returns:
            str: Remote client IP address.
        """
        return request.httprequest.remote_addr

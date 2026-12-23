# Copyright (C) 2025 Cetmix OÜ
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import traceback
from unittest.mock import patch

from odoo.exceptions import ValidationError

from odoo.addons.base.tests.common import BaseCommon


class CetmixTowerWebhookCommon(BaseCommon):
    def setUp(self):
        super().setUp()

        # Set base url for correct link generation
        self.web_base_url = "https://example.com"
        self.env["ir.config_parameter"].sudo().set_param(
            "web.base.url", self.web_base_url
        )

        # Create simple authenticator that allows all requests
        self.WebhookAuthenticator = self.env["cx.tower.webhook.authenticator"]
        self.simple_authenticator = self.WebhookAuthenticator.create(
            {
                "name": "Simple Authenticator",
                "code": "result = {'allowed': True, 'message': 'OK'}",
            }
        )

        # Create Simple Webhook
        self.Webhook = self.env["cx.tower.webhook"]
        self.simple_webhook = self.Webhook.create(
            {
                "name": "Simple Webhook",
                "endpoint": "simple_webhook",
                "code": "result = {'exit_code': 0, 'message': 'OK'}",
                "authenticator_id": self.simple_authenticator.id,
            }
        )

        # User to run webhooks
        self.webhook_user = self.env["res.users"].create(
            {"name": "Webhook User", "login": "webhook_user"}
        )

        # Log model
        self.Log = self.env["cx.tower.webhook.log"]

    def _assert_direct_call_hides_secrets(self, record, method_name, crash_message):
        """
        Check that direct calls expose neither the code nor the secrets.

        Args:
            record (recordset): Webhook or authenticator.
            method_name (str): Method that runs the code.
            crash_message (str): Error raised when the code crashes.
        """
        run = getattr(record, method_name)
        key = self.env["cx.tower.key"].create(
            {
                "name": "Direct call",
                "reference": "DIRECT_CALL",
                "secret_value": "part_simple",
                "key_type": "s",
            }
        )
        placeholder = key.SECRET_VALUE_PLACEHOLDER
        assign = "code_marker = #!cxtower.secret.DIRECT_CALL!#\n"

        for value in ("part_simple", "part_one'\n\tpart_two"):
            key.secret_value = value
            record.code = f"{assign}raise Exception('bad ' + code_marker)"
            with self.subTest(value=value):
                error = f"Exception: bad {placeholder}"
                self.assertEqual(run(raise_on_error=False)["message"], error)
                # `assertRaises` drops the traceback, format it the way Odoo does
                try:
                    run(raise_on_error=True)
                except ValidationError as e:
                    error_text, formatted = str(e), traceback.format_exc()
                else:
                    self.fail("The error must be raised")
                self.assertEqual(error_text, f"{crash_message}: {error}")
                self.assertNotIn("part_", formatted)
                self.assertNotIn("code_marker", formatted)

            for message, expected in (
                ("code_marker", placeholder),
                ("{'a': code_marker}", {"a": placeholder}),
                ("[code_marker, 1]", [placeholder, 1]),
            ):
                with self.subTest(value=value, message=message):
                    record.code = f"{assign}result = {{'message': {message}}}"
                    self.assertEqual(run()["message"], expected)

        # The error raised by the masking can contain the message
        with patch.object(
            self.registry[record._name],
            "_mask_webhook_data",
            side_effect=ValueError("part_simple"),
        ):
            self.assertNotIn("part_", run(raise_on_error=False)["message"])
            try:
                run(raise_on_error=True)
            except ValidationError:
                self.assertNotIn("part_", traceback.format_exc())
            else:
                self.fail("The error must be raised")

        # The error cannot be cleaned
        record.code = f"{assign}raise Exception(code_marker)"
        self.assertNotIn(
            "part_", run(raise_on_error=False, known_secrets=[1])["message"]
        )
        try:
            run(raise_on_error=True, known_secrets=[1])
        except ValidationError:
            formatted = traceback.format_exc()
        else:
            self.fail("The error must be raised")
        self.assertNotIn("part_", formatted)
        self.assertNotIn("code_marker", formatted)

# Copyright (C) 2025 Cetmix OÜ
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.safe_eval import safe_eval

from .constants import SENSITIVE_NAME_PARTS, SENSITIVE_NAMES


class CxTowerWebhookEvalMixin(models.AbstractModel):
    _name = "cx.tower.webhook.eval.mixin"
    _inherit = [
        "cx.tower.template.mixin",
        "cx.tower.key.mixin",
        "cx.tower.yaml.mixin",
        "cx.tower.reference.mixin",
    ]
    _description = "Eval context/code helper for Cetmix Tower Webhook"

    code_help = fields.Html(
        compute="_compute_code_help",
        default=lambda self: self._default_eval_code_help(),
        compute_sudo=True,
    )
    code = fields.Text(
        default=lambda self: self._default_eval_code(),
        required=True,
        yaml_export=True,
    )

    @classmethod
    def _get_depends_fields(cls):
        """Add code to the depends fields."""
        return ["code"]

    def _compute_code_help(self):
        """
        Compute code help
        """
        self.code_help = self._default_eval_code_help()

    def _default_eval_code_help(self):
        """
        Return the default code help text for webhook or authenticator.

        We use default because the computation method for this field
        would not be triggered before this record is saved. And we need
        to show the value instantly.

        Returns:
            str: HTML-formatted help string containing available objects and libraries.
        """
        available_libraries = self._get_python_eval_odoo_objects()
        available_libraries.update(self._get_python_eval_libraries())
        help_text_fragments = []
        for key, value in available_libraries.items():
            if key == "server":
                # Server is not available in the webhook/authenticator eval context
                continue
            help_text_fragments.append(f"<li><code>{key}</code>: {value['help']}</li>")

        help_text = "<ul>" + "".join(help_text_fragments) + "</ul>"
        return f"{self._get_default_python_eval_code_help()}{help_text}"

    def _get_python_eval_odoo_objects(self, **kwargs):
        """
        Return Odoo objects available in the eval context.

        Args:
            **kwargs: Optional context values.

        Returns:
            dict: Mapping of object names to their import values and help.
        """
        res = self.env["cx.tower.command"]._get_python_command_odoo_objects()
        # Webhooks and authenticators do not run in a flight plan
        res.pop("flight_plan_log", None)
        return res

    def _get_python_eval_libraries(self):
        """
        Return Python libraries available in the eval context.

        Returns:
            dict: Mapping of library names to their import values and help.
        """
        return self.env["cx.tower.command"]._get_python_command_libraries()

    def _get_default_python_eval_code_help(self):
        """
        Return the default help text for eval code.

        Returns:
            str: Help text.
        """
        return ""

    def _default_eval_code(self):
        """
        Return the default code for webhook or authenticator.

        Returns:
            str: Default Python code.
        """
        return ""

    def _prepare_webhook_eval_context(self, context_extra=None, default_result=None):
        """
        Build the evaluation context for webhook or authenticator
        safe_eval.

        Args:
            context_extra (dict): Additional context variables
                (payload, headers, etc).
            default_result (dict): Default value for the 'result' variable.

        Returns:
            dict: Prepared eval context.
        """
        context_extra = context_extra or {}
        # Get the Odoo objects first
        imports = self._get_python_eval_odoo_objects(**context_extra)

        # Update with the libraries
        imports.update(self._get_python_eval_libraries())
        eval_context = {key: value["import"] for key, value in imports.items()}

        # Remove server from eval context
        eval_context.pop("server", None)

        # Set default result
        default_result = default_result or {}
        eval_context["result"] = default_result.copy()

        return eval_context

    def _run_webhook_eval_code(self, code, known_secrets=None, **kwargs):
        """
        Helper to execute user code safely. Returns the 'result' variable from context.

        Args:
            code (str): User code to run
            known_secrets (list): Secret values to mask in the message and in
                the error in addition to the ones used in the code.
                Not available in the code.
            kwargs:
                key (dict): Extra keys for secret parser
                context_extra (dict): Extra context variables (payload, headers, etc)
                default_result (dict): Default value for the 'result' variable

        Raises:
            ValidationError: the code cannot be run or its result is not valid.
                The error contains neither the code nor the secret values.

        Returns:
            dict: The 'result' variable from context
        """
        eval_context = self._prepare_webhook_eval_context(**kwargs)

        if not code:
            # if code is empty, return the default result
            return eval_context["result"]

        # prepare the code for evaluation
        key_model = self.env["cx.tower.key"]
        code_and_secrets = key_model._parse_python_code_and_return_key_values(
            code, **kwargs.get("key", {})
        )
        secrets = code_and_secrets["key_values"] + (known_secrets or [])
        code = code_and_secrets["code"]

        # execute user code
        try:
            safe_eval(
                code,
                eval_context,
                mode="exec",
                nocopy=True,
            )
        except Exception as e:
            # The original exception contains the code with secret values
            raise ValidationError(
                key_model._get_python_error_text(e, code, secrets)
            ) from None
        result = eval_context["result"]
        return self._parse_eval_code_result(result, secrets=secrets, **kwargs)

    def _parse_eval_code_result(self, result, secrets=None, **kwargs):
        """
        Post-processes the result returned from webhook/authenticator eval code.

        If 'secrets' are provided, all occurrences of secret values in the
        'message' field of result will be replaced with a spoiler string to
        prevent sensitive information leakage, whatever the message type is.

        Args:
            result (dict): The dict returned from the executed eval code,
                expected to have at least a 'message' key.
            secrets (list, optional): Secret values used for replacement
                in 'message'.

        Returns:
            dict: The processed result with secrets masked in the 'message'
                field, if applicable.
        """
        if not isinstance(result, dict):
            raise ValidationError(
                _("Webhook/Authenticator code error: result is not a dict")
            )

        if secrets and "message" in result:
            try:
                message = self._mask_webhook_data(result["message"], secrets)
            except Exception:
                # The original error can contain the message
                raise ValidationError(
                    _("Webhook/Authenticator code error: cannot mask the message")
                ) from None
            # The result can be an object used by other code, e.g. the payload
            result = {**result, "message": message}

        return result

    def _get_code_secret_values(self):
        """
        Get the values of the secrets used in the code of this record.

        Returns:
            list: Secret values as they are stored.
        """
        self.ensure_one()
        return self.env["cx.tower.key"]._parse_python_code_and_return_key_values(
            self.code or ""
        )["key_values"]

    @api.model
    def _mask_webhook_data(self, data, secrets, mask_sensitive_names=False):
        """
        Replace secrets in webhook data with a spoiler.
        The original data is not modified.

        Args:
            data (Any): Headers, payload, message etc.
            secrets (list): Secret values to look for.
            mask_sensitive_names (bool): Replace the entire values
                of the dictionary keys with sensitive names too.

        Returns:
            Any: Masked copy of the data. Dictionaries, lists and tuples
                keep their type.
        """
        # The caller controls the size of the data, so compose the forms only once
        forms = self.env["cx.tower.key"]._get_spoiler_forms(secrets)
        return self._mask_webhook_value(data, forms, mask_sensitive_names)

    @api.model
    def _mask_webhook_value(self, value, forms, mask_sensitive_names):
        """
        Mask a single value and everything inside it.

        Args:
            value (Any): Value to mask.
            forms (list): Texts to replace, see `_get_spoiler_forms()`.
            mask_sensitive_names (bool): See `_mask_webhook_data()`.

        Returns:
            Any: Masked copy of the value.
        """
        key_model = self.env["cx.tower.key"]
        placeholder = key_model.SECRET_VALUE_PLACEHOLDER

        if value is None or isinstance(value, bool):
            return value

        if isinstance(value, str):
            # `str()` because `replace()` of its subclasses, such as `Markup`,
            # can work in a different way
            return key_model._replace_forms_with_spoiler(str(value), forms)

        if isinstance(value, dict):
            masked = {}
            numbers = {}
            for key, item in value.items():
                masked_key = unique_key = self._mask_webhook_value(key, forms, False)
                # Different keys can become equal after masking
                while unique_key in masked:
                    numbers[masked_key] = numbers.get(masked_key, 1) + 1
                    unique_key = f"{masked_key} ({numbers[masked_key]})"
                if mask_sensitive_names and self._is_sensitive_name(key):
                    masked[unique_key] = placeholder
                else:
                    masked[unique_key] = self._mask_webhook_value(
                        item, forms, mask_sensitive_names
                    )
            return masked

        if isinstance(value, list | tuple):
            masked = [
                self._mask_webhook_value(item, forms, mask_sensitive_names)
                for item in value
            ]
            return masked if isinstance(value, list) else tuple(masked)

        # Numbers, bytes, sets etc.
        text = repr(value)[2:-1] if isinstance(value, bytes) else str(value)
        if key_model._replace_forms_with_spoiler(text, forms) != text:
            return placeholder
        return value

    @api.model
    def _is_sensitive_name(self, name):
        """
        Check if a header or a payload key can contain credentials.

        Args:
            name (Any): Header name or payload key.

        Returns:
            bool: True if the value must not be shown.
        """
        name = str(name).lower()
        return name in SENSITIVE_NAMES or any(
            part in name for part in SENSITIVE_NAME_PARTS
        )

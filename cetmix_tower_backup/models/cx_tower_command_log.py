# Copyright (C) 2026 Cetmix OÜ
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import api, fields, models


class CxTowerCommandLog(models.Model):
    _inherit = "cx.tower.command.log"

    has_backup_values = fields.Boolean(
        readonly=True, index=True, groups="cetmix_tower_base.group_root"
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Inherit backup provenance even after Python rewrites custom values.

        Args:
            vals_list (list[dict]): Initial command-log values.

        Returns:
            cx.tower.command.log: Created command logs.
        """
        plans = (
            self.env["cx.tower.plan.log"]
            .sudo()
            .browse(
                [vals["plan_log_id"] for vals in vals_list if vals.get("plan_log_id")]
            )
        )
        protected = set(plans.filtered("has_backup_values").ids)
        for vals in vals_list:
            vals["has_backup_values"] = vals.get("plan_log_id") in protected
        return super().create(vals_list)

    def stop(self):
        """Stop the Root-only Backup plan a command waits for.

        Callers below Root can stop their Create Backup command but cannot read
        the Backup plan log it is linked to, so only those commands are elevated.
        The plan log identifies them, since the command's action can change later.

        Returns:
            None: Parent stop result.

        Raises:
            AccessError: The caller cannot read a waiting command log.
        """
        # Search instead of reading the links: a sudo read would put other Root plan
        # logs into the cache that the caller's own access checks rely on.
        waiting = self & self.sudo().search(
            [
                ("id", "in", self.ids),
                ("triggered_plan_log_id.is_running", "=", True),
                ("triggered_plan_log_id.backup_operation", "=", "backup"),
            ]
        )
        waiting.check_access("read")
        super(CxTowerCommandLog, waiting.sudo()).stop()
        return super(CxTowerCommandLog, self - waiting).stop()

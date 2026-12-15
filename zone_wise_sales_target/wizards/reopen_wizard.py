# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SalesZoneTargetReopenWizard(models.TransientModel):
    _name = "sales.zone.target.reopen.wizard"
    _description = "Reopen Closed Zone Target"

    target_id = fields.Many2one(
        "sales.zone.target",
        string="Target",
        required=True,
        readonly=True,
        ondelete="cascade",
    )
    reason = fields.Text(
        string="Reason for Reopen",
        required=True,
        help="Mandatory explanation recorded in the chatter audit trail.",
    )

    @api.constrains("reason")
    def _check_reason_not_empty(self):
        for rec in self:
            if not (rec.reason or "").strip():
                raise ValidationError(
                    _("Please provide a reason for reopening this target."))

    def action_reopen(self):
        self.ensure_one()
        self.target_id._reopen_with_reason((self.reason or "").strip())
        return {"type": "ir.actions.act_window_close"}

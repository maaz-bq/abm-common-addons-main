# -*- coding: utf-8 -*-
from odoo import fields, models
from odoo.exceptions import AccessError, UserError


class HrmsTeamV4TokenRegenerateWizard(models.TransientModel):
    _name = 'hrms.team.v4.token.regenerate.wizard'
    _description = 'Confirm ZI Team Bridge token regeneration'

    config_id = fields.Many2one(
        'hrms.team.v4.config',
        string='Configuration',
        required=True,
        ondelete='cascade',
    )
    backend_code = fields.Selection(
        related='config_id.backend_code',
        readonly=True,
    )
    warning_message = fields.Text(
        string='Warning',
        readonly=True,
        default=(
            'Regenerate the Team access token?\n\n'
            '• The previous token stops working immediately.\n'
            '• A PDF with the new token will download.\n'
            '• Share that PDF only with the app backend team '
            '(never in the mobile APK).'
        ),
    )

    def action_confirm_regenerate(self):
        self.ensure_one()
        if not self.env.user.has_group(
                'zi_team_bridge.group_zi_team_bridge_manager'):
            raise AccessError(
                'Only ZI Team Bridge Managers can manage the access token.'
            )
        if not self.config_id:
            raise UserError('Configuration record is missing.')
        return self.config_id.action_regenerate_team_v4_access_token()

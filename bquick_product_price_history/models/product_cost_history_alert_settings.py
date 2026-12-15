import re

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProductCostHistoryAlertSettings(models.Model):
    _name = 'product.cost.history.alert.settings'
    _description = 'Product Cost History Alert Settings'
    _rec_name = 'company_id'

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        ondelete='cascade',
    )
    threshold_percent = fields.Float(
        string='Threshold (%)',
        default=40.0,
        required=True,
        help='Cost history lines whose cost change percentage exceeds this '
             'value (up or down) appear on the alert dashboard and trigger email.',
    )
    stakeholder_line_ids = fields.One2many(
        'product.cost.history.alert.stakeholder',
        'settings_id',
        string='Stakeholder Emails',
    )
    stakeholder_emails = fields.Text(
        string='Legacy Emails',
        help='Deprecated — migrated to Stakeholder Emails lines.',
    )

    _sql_constraints = [
        (
            'company_uniq',
            'unique(company_id)',
            'Only one cost change alert configuration per company is allowed.',
        ),
    ]

    @api.constrains('threshold_percent')
    def _check_threshold_percent(self):
        for rec in self:
            if rec.threshold_percent < 0:
                raise ValidationError(_('Threshold percentage cannot be negative.'))

    def _migrate_legacy_emails_if_needed(self):
        Stakeholder = self.env['product.cost.history.alert.stakeholder']
        for rec in self:
            if not rec.stakeholder_emails or rec.stakeholder_line_ids:
                continue
            for part in re.split(r'[,;\n\r]+', rec.stakeholder_emails):
                email = part.strip()
                if email and '@' in email:
                    Stakeholder.create({
                        'settings_id': rec.id,
                        'email': email,
                    })
            rec.with_context(migration_legacy_emails=True).write({
                'stakeholder_emails': False,
            })

    @api.model
    def get_for_company(self, company=None):
        company = company or self.env.company
        settings = self.search([('company_id', '=', company.id)], limit=1)
        if not settings:
            settings = self.create({
                'company_id': company.id,
                'threshold_percent': 40.0,
            })
        settings._migrate_legacy_emails_if_needed()
        return settings

    def _email_list(self):
        self.ensure_one()
        self._migrate_legacy_emails_if_needed()
        return [
            line.email.strip()
            for line in self.stakeholder_line_ids
            if line.email and line.email.strip()
        ]

    def action_send_test_alert_email_from_settings(self):
        self.ensure_one()
        if not self._email_list():
            raise ValidationError(_(
                'Add at least one stakeholder email and save before sending a test.'
            ))
        return self.env['product.cost.history'].with_context(
            test_alert_company_id=self.company_id.id,
        ).action_send_test_alert_from_latest()

    @api.model
    def action_open_settings(self):
        settings = self.get_for_company()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Cost Change Alert Settings'),
            'res_model': 'product.cost.history.alert.settings',
            'view_mode': 'form',
            'res_id': settings.id,
            'target': 'current',
        }
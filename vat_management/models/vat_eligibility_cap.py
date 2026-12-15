# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class VatEligibilityCap(models.Model):
    _name = 'vat.eligibility.cap'
    _description = 'VAT delivery eligibility daily/monthly caps'
    _rec_name = 'company_id'

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        ondelete='cascade',
        default=lambda self: self.env.company,
        index=True,
    )
    daily_cap_percent = fields.Float(
        string='Daily cap %',
        default=30.0,
        help='Max share of FG delivery money that may be VAT-eligible on a calendar day. '
             'Change only via the Change Caps wizard.',
    )
    monthly_cap_percent = fields.Float(
        string='Monthly cap %',
        default=30.0,
        help='Max share of FG delivery money that may be VAT-eligible in a calendar month. '
             'Change only via the Change Caps wizard.',
    )

    _sql_constraints = [
        (
            'vat_eligibility_cap_company_uniq',
            'unique(company_id)',
            'Only one VAT eligibility cap record is allowed per company.',
        ),
    ]

    def write(self, vals):
        percent_keys = {'daily_cap_percent', 'monthly_cap_percent'}
        if percent_keys & set(vals) and not self.env.context.get('vat_eligibility_cap_wizard'):
            raise UserError(_(
                'Change daily/monthly cap % only through the Change Caps wizard.'
            ))
        return super(VatEligibilityCap, self).write(vals)

    @api.model
    def get_for_company(self, company=None):
        """Return (and create with example defaults if missing) the cap for company."""
        company = company or self.env.company
        Cap = self.sudo()
        cap = Cap.search([('company_id', '=', company.id)], limit=1)
        if not cap:
            cap = Cap.create({
                'company_id': company.id,
                'daily_cap_percent': 30.0,
                'monthly_cap_percent': 30.0,
            })
        return cap

    def action_open_change_wizard(self):
        self.ensure_one()
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can change VAT eligibility caps.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Change VAT eligibility caps'),
            'res_model': 'vat.eligibility.cap.change.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_cap_id': self.id,
                'default_daily_cap_percent': self.daily_cap_percent,
                'default_monthly_cap_percent': self.monthly_cap_percent,
            },
        }

    def action_open_re_evaluate_wizard(self):
        self.ensure_one()
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can re-evaluate VAT delivery eligibility.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Re-evaluate VAT delivery eligibility'),
            'res_model': 'vat.eligibility.re_evaluate.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_company_id': self.company_id.id,
            },
        }

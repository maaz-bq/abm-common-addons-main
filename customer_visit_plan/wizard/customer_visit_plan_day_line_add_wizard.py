# Copyright 2025 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models
from odoo.exceptions import UserError


class CustomerVisitPlanDayLineAddWizard(models.TransientModel):
    _name = 'customer.visit.plan.day.line.add.wizard'
    _description = 'Add Customers to Plan Day'

    plan_day_id = fields.Many2one(
        comodel_name='customer.visit.plan.day',
        string='Plan Day',
        required=True,
        readonly=True,
        ondelete='cascade',
    )
    partner_ids = fields.Many2many(
        comodel_name='res.partner',
        string='Customers',
        relation='customer_visit_plan_day_line_add_wizard_partner_rel',
        column1='wizard_id',
        column2='partner_id',
        help='Customers to add as visit lines for this day.',
    )

    def action_confirm(self):
        self.ensure_one()
        if not self.partner_ids:
            raise UserError('Select at least one customer.')
        plan_day = self.plan_day_id
        existing_partners = plan_day.line_ids.mapped('partner_id')
        DayLine = self.env['customer.visit.plan.day.line']
        created = 0
        for partner in self.partner_ids:
            if partner in existing_partners:
                continue
            DayLine.create({
                'plan_day_id': plan_day.id,
                'partner_id': partner.id,
            })
            created += 1
        return {'type': 'ir.actions.act_window_close'}

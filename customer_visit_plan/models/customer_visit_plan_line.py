# Copyright 2025 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models
from odoo.exceptions import UserError


class CustomerVisitPlanLine(models.Model):
    _name = 'customer.visit.plan.line'
    _description = 'Customer Visit Plan Line'
    _order = 'plan_id, employee_id, id'

    plan_id = fields.Many2one(
        comodel_name='customer.visit.plan',
        string='Plan',
        required=True,
        ondelete='cascade',
        index=True,
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        related='plan_id.company_id',
        store=True,
    )
    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        string='Employee',
        required=True,
        ondelete='cascade',
        index=True,
    )
    day_ids = fields.One2many(
        comodel_name='customer.visit.plan.day',
        inverse_name='line_id',
        string='Days',
    )
    day_count = fields.Integer(
        compute='_compute_day_count',
        store=True,
    )
    plan_state = fields.Selection(
        related='plan_id.state',
        string='Plan Status',
        readonly=True,
    )

    @api.depends('day_ids')
    def _compute_day_count(self):
        for line in self:
            line.day_count = len(line.day_ids)

    def name_get(self):
        result = []
        for line in self:
            name = '%s - %s' % (
                line.plan_id.name or '?',
                line.employee_id.name or '?',
            )
            result.append((line.id, name))
        return result

    def action_open_plan_days(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Plan Days',
            'res_model': 'customer.visit.plan.day',
            'view_mode': 'tree,form',
            'domain': [('line_id', '=', self.id)],
            'context': {'default_line_id': self.id},
        }

    def unlink(self):
        for line in self:
            if line.plan_id.state != 'draft':
                raise UserError(
                    'You cannot delete plan lines when the plan is not in Draft. '
                    'Reset the plan to Draft first.'
                )
        return super(CustomerVisitPlanLine, self).unlink()

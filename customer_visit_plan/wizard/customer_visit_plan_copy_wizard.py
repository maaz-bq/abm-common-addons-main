# Copyright 2025 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError


class CustomerVisitPlanCopyWizard(models.TransientModel):
    _name = 'customer.visit.plan.copy.wizard'
    _description = 'Copy from Previous Plan'

    plan_id = fields.Many2one(
        comodel_name='customer.visit.plan',
        string='Current Plan',
        required=True,
        ondelete='cascade',
        default=lambda self: self.env.context.get('active_id'),
    )
    source_plan_id = fields.Many2one(
        comodel_name='customer.visit.plan',
        string='Source Plan',
        required=True,
        ondelete='cascade',
        domain="[('id', '!=', plan_id), ('company_id', '=', company_id)]",
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        related='plan_id.company_id',
        readonly=True,
    )
    employee_ids = fields.Many2many(
        comodel_name='hr.employee',
        string='Filter by Employees',
        help='Leave empty to copy all lines. Select employees to copy only their visits.',
    )
    shift_dates = fields.Boolean(
        string='Shift dates to current plan period',
        default=True,
        help='Map source plan dates to current plan: first day to first day, etc.',
    )

    def action_copy(self):
        self.ensure_one()
        plan = self.plan_id
        source = self.source_plan_id
        if plan.state != 'draft':
            raise UserError('You can only copy into a plan in Draft.')
        if not source.line_ids:
            raise UserError('The source plan has no lines to copy.')
        lines = source.line_ids
        if self.employee_ids:
            lines = lines.filtered(lambda l: l.employee_id in self.employee_ids)
        if not lines:
            raise UserError('No lines match the selected employees.')
        date_start_plan = plan.date_start
        date_end_plan = plan.date_end
        date_start_src = source.date_start
        date_end_src = source.date_end
        if not date_start_plan or not date_start_src:
            raise UserError('Plans must have a valid period (from/to dates).')
        to_create = []
        for line in lines:
            if self.shift_dates:
                delta = (date_start_plan - date_start_src).days
                new_date = line.visit_date + timedelta(days=delta)
                if new_date < date_start_plan or new_date > date_end_plan:
                    continue
            else:
                new_date = line.visit_date
                if new_date < date_start_plan or new_date > date_end_plan:
                    continue
            to_create.append({
                'plan_id': plan.id,
                'employee_id': line.employee_id.id,
                'visit_date': new_date,
                'partner_id': line.partner_id.id,
                'state': 'planned',
            })
        if to_create:
            self.env['customer.visit.plan.line'].create(to_create)
        return {'type': 'ir.actions.act_window_close'}

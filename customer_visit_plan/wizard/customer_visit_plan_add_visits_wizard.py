# Copyright 2025 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class CustomerVisitPlanAddVisitsWizard(models.TransientModel):
    _name = 'customer.visit.plan.add.visits.wizard'
    _description = 'Add Visits (Bulk)'

    plan_id = fields.Many2one(
        comodel_name='customer.visit.plan',
        string='Plan',
        required=True,
        ondelete='cascade',
        default=lambda self: self.env.context.get('active_id'),
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        related='plan_id.company_id',
        readonly=True,
    )
    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        string='Employee',
        required=True,
        ondelete='cascade',
        domain="[('company_id', '=', company_id)]",
    )
    date_from = fields.Date(
        string='From',
        required=True,
        help='First date of the range (within plan period).',
    )
    date_to = fields.Date(
        string='To',
        required=True,
        help='Last date of the range (within plan period).',
    )
    partner_ids = fields.Many2many(
        comodel_name='res.partner',
        string='Customers',
        help='Select 0 to n customers; one line per date per customer will be created.',
    )

    @api.constrains('date_from', 'date_to', 'plan_id')
    def _check_date_range(self):
        for wiz in self:
            if not wiz.plan_id:
                continue
            if wiz.date_from > wiz.date_to:
                raise ValidationError('From date must be before or equal to To date.')
            if wiz.date_from < wiz.plan_id.date_start or wiz.date_to > wiz.plan_id.date_end:
                raise ValidationError(
                    'Date range must be within plan period %s - %s.'
                    % (wiz.plan_id.date_start, wiz.plan_id.date_end)
                )

    def action_add(self):
        self.ensure_one()
        plan = self.plan_id
        if plan.state != 'draft':
            raise UserError('You can only add visits to a plan in Draft.')
        if self.date_from > self.date_to:
            raise UserError('From date must be before or equal to To date.')
        if self.date_from < plan.date_start or self.date_to > plan.date_end:
            raise UserError(
                'Date range must be within plan period %s - %s.'
                % (plan.date_start, plan.date_end)
            )
        to_create = []
        current = self.date_from
        while current <= self.date_to:
            for partner in self.partner_ids:
                to_create.append({
                    'plan_id': plan.id,
                    'employee_id': self.employee_id.id,
                    'visit_date': current,
                    'partner_id': partner.id,
                    'state': 'planned',
                })
            current = current + timedelta(days=1)
        if to_create:
            self.env['customer.visit.plan.line'].create(to_create)
        return {'type': 'ir.actions.act_window_close'}

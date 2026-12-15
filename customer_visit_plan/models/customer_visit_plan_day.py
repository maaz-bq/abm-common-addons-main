# Copyright 2025 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class CustomerVisitPlanDay(models.Model):
    _name = 'customer.visit.plan.day'
    _description = 'Customer Visit Plan Day'
    _order = 'line_id, visit_date'

    line_id = fields.Many2one(
        comodel_name='customer.visit.plan.line',
        string='Plan Line',
        required=True,
        ondelete='cascade',
        index=True,
    )
    plan_id = fields.Many2one(
        comodel_name='customer.visit.plan',
        related='line_id.plan_id',
        store=True,
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        related='line_id.company_id',
        store=True,
    )
    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        related='line_id.employee_id',
        store=True,
    )
    plan_state = fields.Selection(
        related='line_id.plan_id.state',
        string='Plan Status',
        readonly=True,
    )
    visit_date = fields.Date(
        string='Date',
        required=True,
        index=True,
    )
    day_of_week = fields.Selection(
        selection=[
            ('0', 'Monday'),
            ('1', 'Tuesday'),
            ('2', 'Wednesday'),
            ('3', 'Thursday'),
            ('4', 'Friday'),
            ('5', 'Saturday'),
            ('6', 'Sunday'),
        ],
        string='Day',
        compute='_compute_day_of_week',
    )

    @api.depends('visit_date')
    def _compute_day_of_week(self):
        for day in self:
            if day.visit_date:
                # weekday(): Monday=0, Sunday=6
                day.day_of_week = str(day.visit_date.weekday())
            else:
                day.day_of_week = False

    line_ids = fields.One2many(
        comodel_name='customer.visit.plan.day.line',
        inverse_name='plan_day_id',
        string='Customers & visit info',
    )
    line_count = fields.Integer(
        compute='_compute_line_count',
        store=True,
    )
    partner_ids = fields.Many2many(
        comodel_name='res.partner',
        string='Customers',
        compute='_compute_partner_ids',
        help='Customers on this day (from visit lines), for display.',
    )

    @api.depends('line_ids')
    def _compute_line_count(self):
        for day in self:
            day.line_count = len(day.line_ids)

    @api.depends('line_ids', 'line_ids.partner_id')
    def _compute_partner_ids(self):
        for day in self:
            day.partner_ids = day.line_ids.mapped('partner_id')

    def name_get(self):
        result = []
        for day in self:
            name = '%s - %s' % (
                day.employee_id.name or '?',
                day.visit_date.strftime('%d-%b-%Y') if day.visit_date else '?',
            )
            result.append((day.id, name))
        return result

    @api.constrains('line_id', 'visit_date')
    def _check_visit_date_in_plan_range(self):
        for day in self:
            if not day.line_id or not day.line_id.plan_id:
                continue
            plan = day.line_id.plan_id
            if day.visit_date < plan.date_start or day.visit_date > plan.date_end:
                raise ValidationError(
                    'Date %s must be within plan period %s - %s.'
                    % (day.visit_date, plan.date_start, plan.date_end)
                )

    def action_add_customers(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Add customers',
            'res_model': 'customer.visit.plan.day.line.add.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_plan_day_id': self.id},
        }

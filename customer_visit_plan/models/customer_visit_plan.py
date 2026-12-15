# Copyright 2025 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError


class CustomerVisitPlan(models.Model):
    _name = 'customer.visit.plan'
    _description = 'Customer Visit Plan'
    _order = 'date_start desc, id desc'

    name = fields.Char(
        string='Reference',
        copy=False,
        readonly=True,
    )
    date_range_id = fields.Many2one(
        comodel_name='date.range',
        string='Period',
        required=True,
        ondelete='restrict',
        domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]",
    )
    date_start = fields.Date(
        string='From',
        related='date_range_id.date_start',
        store=True,
        readonly=True,
    )
    date_end = fields.Date(
        string='To',
        related='date_range_id.date_end',
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True,
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('plan_generated', 'Plan Generated'),
            ('confirmed', 'Confirmed'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        default='draft',
        required=True,
        copy=False,
    )
    employee_ids = fields.Many2many(
        comodel_name='hr.employee',
        relation='customer_visit_plan_employee_rel',
        column1='plan_id',
        column2='employee_id',
        string='Employees',
        help='Employees in this plan. On confirm, one plan line per employee and one plan day per date will be created.',
    )
    line_ids = fields.One2many(
        comodel_name='customer.visit.plan.line',
        inverse_name='plan_id',
        string='Plan Lines',
        readonly=True,
    )
    line_count = fields.Integer(
        string='Lines',
        compute='_compute_line_count',
        store=True,
    )

    @api.depends('line_ids')
    def _compute_line_count(self):
        for plan in self:
            plan.line_count = len(plan.line_ids)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name'):
                vals['name'] = (
                    self.env['ir.sequence'].next_by_code('customer.visit.plan') or 'New'
                )
        return super(CustomerVisitPlan, self).create(vals_list)

    def action_generate_plan(self):
        """Create plan lines and days for employees that do not have a line yet; set state to Plan Generated."""
        for plan in self:
            if plan.state != 'draft':
                continue
            if not plan.employee_ids:
                raise UserError('Select at least one employee before generating the plan.')
            if plan.date_start > plan.date_end:
                raise UserError('From date must be before or equal to To date.')
            # Employees that already have a plan line for this plan
            existing_employees = plan.line_ids.mapped('employee_id')
            # Create one plan line per employee that does not have a line yet
            for employee in plan.employee_ids:
                if employee in existing_employees:
                    continue
                line = self.env['customer.visit.plan.line'].create({
                    'plan_id': plan.id,
                    'employee_id': employee.id,
                })
                # Create one plan day per date in range
                current = plan.date_start
                while current <= plan.date_end:
                    self.env['customer.visit.plan.day'].create({
                        'line_id': line.id,
                        'visit_date': current,
                    })
                    current = current + timedelta(days=1)
            plan.write({'state': 'plan_generated'})

    def action_confirm(self):
        """Confirm the plan; all fields become readonly. Cannot reset to draft after this."""
        self.filtered(lambda p: p.state == 'plan_generated').write({'state': 'confirmed'})

    def action_cancel(self):
        """Cancel the plan. Only available when confirmed."""
        self.filtered(lambda p: p.state == 'confirmed').write({'state': 'cancelled'})

    def action_draft(self):
        """From Confirmed go back to Plan Generated (internal/compatibility)."""
        self.filtered(lambda p: p.state == 'confirmed').write({'state': 'plan_generated'})

    def action_reset_to_draft(self):
        """Reset to Draft: from Plan Generated set plan (and lines) back to draft; lines are kept."""
        self.filtered(lambda p: p.state == 'plan_generated').write({'state': 'draft'})

    def _is_locked(self):
        return self.state in ('confirmed', 'cancelled')

    def action_open_plan_lines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Plan Lines',
            'res_model': 'customer.visit.plan.line',
            'view_mode': 'tree,form',
            'domain': [('plan_id', '=', self.id)],
            'context': {'default_plan_id': self.id},
        }

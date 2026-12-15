# Copyright 2026
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import fields, models


class CustomerVisitPlanEmployeePointsMapWizard(models.TransientModel):
    _name = 'customer.visit.plan.employee.points.map.wizard'
    _description = 'Employee Points Map (Visit Lines)'

    visit_date = fields.Date(
        string='Date',
        required=True,
        default=lambda self: fields.Date.context_today(self),
    )
    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        string='Employee',
        required=True,
    )

    def action_open_map(self):
        self.ensure_one()
        ctx = dict(self.env.context or {})
        ctx.update({
            'map_title': 'Employee Locations (%s - %s)' % (self.employee_id.name or '', self.visit_date),
            'map_model': 'customer.visit.plan.day.line',
            'map_method': 'get_employee_day_map_points',
            'map_company_id': self.employee_id.company_id.id,
            'map_kwargs': {
                'visit_date': str(self.visit_date),
                'employee_id': self.employee_id.id,
            },
        })
        return {
            'type': 'ir.actions.client',
            'tag': 'bquick_geolocation_map',
            'context': ctx,
        }


# Copyright 2026
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import fields, models


class CustomerVisitPlanCurrentLocationMapWizard(models.TransientModel):
    _name = 'customer.visit.plan.current.location.map.wizard'
    _description = 'Current Location Map (Visit Lines)'

    visit_date = fields.Date(
        string='Date',
        required=True,
        default=lambda self: fields.Date.context_today(self),
    )
    employee_ids = fields.Many2many(
        comodel_name='hr.employee',
        string='Employees',
        help='Optional. If empty, all employees with records for the date are shown.',
    )

    def action_open_map(self):
        self.ensure_one()
        ctx = dict(self.env.context or {})
        map_company_id = self.env.company.id
        if len(self.employee_ids) == 1:
            map_company_id = self.employee_ids.company_id.id
        ctx.update({
            'map_title': 'Current Locations (%s)' % (self.visit_date,),
            'map_model': 'customer.visit.plan.day.line',
            'map_method': 'get_current_location_map_points',
            'map_company_id': map_company_id,
            'map_kwargs': {
                'visit_date': str(self.visit_date),
                'employee_ids': self.employee_ids.ids,
            },
        })
        return {
            'type': 'ir.actions.client',
            'tag': 'bquick_geolocation_map',
            'context': ctx,
        }


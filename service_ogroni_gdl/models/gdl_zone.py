from odoo import api, fields, models, _, exceptions


class GDLZone(models.Model):
    _name = "gdl.zone"
    _description = "GDL Zone"

    name = fields.Char(string='Code')
    zone = fields.Char(string='Zone')
    division = fields.Char(string='Division')
    district = fields.Char(string='District')
    covered_area = fields.Char(string='Covered Area')
    comment = fields.Text(string='Comment')
    technician_line = fields.One2many('gdl.zone.line', 'zone_id', string='Technicians')


class GDLZoneLine(models.Model):
    _name = "gdl.zone.line"
    _description = "GDL Zone"

    zone_id = fields.Many2one('gdl.zone', string='Zone', ondelete='cascade', index=True, copy=False)
    hr_employee = fields.Many2one('hr.employee', string='Employee')
    job_role = fields.Char(string='Job Role')


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    zone_line = fields.One2many('technician.zone.line', 'hr_employee', string='Zone Lines', copy=True, auto_join=True)
    recent_location_track_time = fields.Datetime(string='Most recent Location Track Time')
    # technician = fields.Boolean(string='Technician', default=False)


class TechnicianZoneLine(models.Model):
    _name = "technician.zone.line"
    _description = "Technician Zone Line"

    hr_employee = fields.Many2one('hr.employee', string='Zone', ondelete='cascade', index=True, copy=False)
    gdl_zone = fields.Many2one('gdl.zone', string='GDL Zone')

    def update_gdl_zone_line(self, employee, gdl_zone):

        gdl_line_obj = self.env['gdl.zone.line'].sudo()

        technicians = gdl_line_obj.search(['&', ('hr_employee', '=', employee.id), ('zone_id', '=', gdl_zone.id)])

        if not technicians:
            vals = {
                'hr_employee': employee.id,
                'zone_id': gdl_zone.id,
                'job_role': employee.job_id.name
            }

            gdl_line_obj.create(vals)

        return True

    @api.model
    def create(self, vals):

        # {'gdl_zone': 1, 'hr_employee': 3}
        zone = self.search([('gdl_zone', '=', vals.get('gdl_zone')), ('hr_employee', '=', vals.get('hr_employee'))])

        if zone:
            raise exceptions.ValidationError(_('Zone Already Assigned!!!'))
        else:
            res = super(TechnicianZoneLine, self).create(vals)

            employee = res.hr_employee

            self.update_gdl_zone_line(employee, res.gdl_zone)

            return res

    def write(self, vals):
        res = super(TechnicianZoneLine, self).write(vals)

        employee = res.hr_employee

        self.update_gdl_zone_line(employee, res.gdl_zone)

        return res

    def unlink(self):

        gdl_line_obj = self.env['gdl.zone.line'].sudo()

        technicians = gdl_line_obj.search(
            ['&', ('hr_employee', '=', self.hr_employee.id), ('zone_id', '=', self.gdl_zone.id)])

        if technicians:
            technicians.unlink()

        res = super(TechnicianZoneLine, self).unlink()
        return res

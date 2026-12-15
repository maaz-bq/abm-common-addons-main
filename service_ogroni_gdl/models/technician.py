import hashlib, uuid
from datetime import datetime

from odoo import api, fields, models
from odoo.osv import expression


class HREmployee(models.Model):
    _inherit = 'hr.employee'
    
    technician = fields.Boolean(string='Technician', default=False, help="For Technician Department")
    password = fields.Char(string='Password')
    access_token = fields.Char(string='Technician Access Token')
    address = fields.Char(string='Address Access Token')
    device_token = fields.Char(string='Device Token')
    last_login_time = fields.Datetime(string='Last Login (App)', readonly=True)
    registration_time = fields.Datetime(string='Registration Date', readonly=True)
    location_ids = fields.One2many('technician.location', 'technician_id', string='Location')
    latitude = fields.Float(string='Latitude')
    longitude = fields.Float(string='Longitude')
    map_address = fields.Char(string='Map Address')

    so_address = fields.Char(string='Address Access Token')
    so_location_ids = fields.One2many('technician.service.order.location', 'technician_id',
                                      string='Service Order Location')
    # so_latitude = fields.Float(string='Service Order Latitude')
    # so_longitude = fields.Float(string='Service Order Longitude')
    
    is_crm_user = fields.Boolean(string='Is CRM?', default=False, help="For Marketing Department")
    
    @api.model
    def create(self, vals):
        if vals:
            if vals.get('password'):
                #vals['password'] = self.hash_password(vals.get('password'))
                vals['password'] = vals.get('password')
            vals['registration_time'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            return super(HREmployee, self).create(vals)
        else:
            return super(HREmployee, self).create(vals)

    @api.model
    def _name_search(self, name, args=None, operator='ilike', limit=100, name_get_uid=None):

        args = args or []
        if operator == 'ilike' and not (name or '').strip():
            domain = []
        else:
            domain = ['|', ('name', operator, name), ('work_email', operator, name)]
        rec = self._search(expression.AND([domain, args]), limit=limit, access_rights_uid=name_get_uid)
        return models.lazy_name_get(self.browse(rec).with_user(name_get_uid))

    def get_access_token(self):
        return str(uuid.uuid4())

    def hash_password(self, value):
        return hashlib.sha512(value.encode('utf-8')).hexdigest()

    def sanitize_number(self, mobile):
        return str(mobile)[-11:]
        return mobile


class TechnicianLocation(models.Model):
    _name = 'technician.location'
    _description = 'Technician Location'
    
    technician_id = fields.Many2one('hr.employee')
    date = fields.Date(string='Date', required=True)
    
    in_address = fields.Char(string='Check In Address', required=True)
    in_latitude = fields.Char(string='Check In Latitude', required=True)
    in_longitude = fields.Char(string='Check In Longitude', required=True)
    in_time = fields.Char(string='Check In Time', required=True)
    out_address = fields.Char(string='Check Out Address')
    out_latitude = fields.Char(string='Check Out Latitude')
    out_longitude = fields.Char(string='Check Out Longitude')
    out_time = fields.Char(string='Check Out Time')    
    status = fields.Boolean(default=True, string='Status')
    

class TechnicianServiceOrderLocation(models.Model):
    _name = 'technician.service.order.location'
    _description = 'Technician Service Order Location'
    _rec_name = 'technician_id'
    _order = 'date desc'
    
    technician_id = fields.Many2one('hr.employee')
    date = fields.Date(string='Date', required=True)
    
    so_order_id = fields.Integer(string='Service Orders', default='', required=True)
    so_start_address = fields.Char(string='Service Start Address', default='', required=True)
    # so_start_latitude = fields.Char(string='Service Order Latitude', required=True)
    # so_start_longitude = fields.Char(string='Service Order Longitude', required=True)
    so_start_time = fields.Char(string='Service Start Time', default='', required=True)
    so_end_address = fields.Char(string='Service End Address', default='', required=True)
    # so_end_latitude = fields.Char(string='Service Order End Latitude')
    # so_end_longitude = fields.Char(string='Service Order End Longitude')
    so_end_time = fields.Char(string='Service End Time', default='', required=True)
    status = fields.Boolean(default=True, string='Status')

    # def name_get(self):
    #     res = []
    #     print(self.env['sale.order'].search([('id', '=', self.so_order_id)], limit=1).name)
    #     # for record in self:
    #     #     res.append((record.id, ))
    #     return res

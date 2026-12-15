import hashlib, uuid
from odoo import api, fields, models
from odoo.osv import expression
from datetime import datetime, timedelta


class InheritedHREmployeeApi(models.Model):
    _inherit = 'hr.employee'

    technician = fields.Boolean(string='Is Technician?', default=False,
                                help="For Technician Department")  # is technitian?
    is_crm_user = fields.Boolean(string='Is CRM?', default=False,
                                 help="For Marketing Department")  # is CRM/Marketing user?
    is_manager = fields.Boolean(string='Is Manager?', default=False, help="For Department Manager")  # is Manager?
    is_management = fields.Boolean(string='Is Management?', default=False, help="For Top Management")  # is Management?
    is_dashboard_user = fields.Boolean(string='Is Dashboard User?', default=False,
                                       help="For Mobile Dashboard User")  # is Dashboard User?
    approver = fields.Selection([
        ('1', '1st Approver'),
        ('2', '2nd Approver')
    ], string='Approver', copy=False, default='', help="Leave/IOM Approver")

    password = fields.Char(string='Password', default='')
    access_token = fields.Char(string='Technician Access Token', default='')
    device_token = fields.Char(string='Device Token', default='')

    last_login_time = fields.Datetime(string='Last Login (App)', readonly=True)
    registration_time = fields.Datetime(string='Registration Date', readonly=True)

    latitude = fields.Float(string='Latitude')
    longitude = fields.Float(string='Longitude')
    location_ids = fields.One2many('technician.location', 'technician_id', string='App Att.Locations')

    is_allow_app = fields.Boolean(string='Allow Mobile App?', default=False, help="Mobile Apps allowed.")
    is_attendance_image = fields.Boolean(string='Is Att.Picture?', default=False,
                                         help="For Attendance Image Required")  # is_attendance_image?
    is_checkout_check = fields.Boolean(string='Is Checkout Time Check?', default=True, help="Checkout time checking.")

    technician_movement_ids = fields.One2many(comodel_name='partner.movement', inverse_name='employee_id',
                                              string='Movement Locations')
    is_service_user = fields.Boolean(string='Is Service?', default=False,
                                     help="For GDL Team App Access privilage to see service menu")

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


class EmployeeAttendanceLocationApi(models.Model):
    _name = 'technician.location'  # technician using for existing data and operations
    _description = 'Employee Attendance Location'
    _order = 'date desc'

    technician_id = fields.Many2one('hr.employee')  # employee_id
    date = fields.Date(string='Date', required=True)

    in_time = fields.Char(string='Check In Time', required=True)
    in_dtime_n = fields.Datetime(string='Check In Time')
    in_latitude = fields.Char(string='Check In Latitude', required=True)
    in_latitude_n = fields.Float(string='Check In Latitude', default=0)
    in_longitude = fields.Char(string='Check In Longitude', required=True)
    in_longitude_n = fields.Float(string='Check In Longitude', default=0)
    in_address = fields.Char(string='Check In Address', default='')
    in_image1 = fields.Image(string='Check-In Picture')

    out_time = fields.Char(string='Check Out Time')
    out_dtime_n = fields.Datetime(string='Check Out Time')
    out_latitude = fields.Char(string='Check Out Latitude')
    out_latitude_n = fields.Float(string='Check Out Latitude', default=0)
    out_longitude = fields.Char(string='Check Out Longitude')
    out_longitude_n = fields.Float(string='Check Out Longitude', default=0)
    out_address = fields.Char(string='Check Out Address', default='')
    out_image1 = fields.Image(string='Check-Out Picture')
    out_count = fields.Integer(string='Out Count', default=0)

    status = fields.Boolean(default=True, string='Status')

    @api.model
    def _app_image_delete_cron(self):
        days_ago1 = datetime.now() - timedelta(days=30)
        days_ago = days_ago1.strftime("%Y-%m-%d")

        att_rows = self.env['technician.location'].sudo().search(
            [('date', '<', days_ago), '|', ('in_image1', '!=', None), ('out_image1', '!=', None)])
        for rec in att_rows:
            rec.write({
                'in_image1': None,
                'out_image1': None
            })

        crm_rows = self.env['crm.lead'].sudo().search([('create_date', '<', days_ago1), ('visit_image1', '!=', None)])
        for rec in crm_rows:
            rec.write({
                'visit_image1': None
            })

        return True

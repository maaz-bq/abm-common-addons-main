from datetime import datetime, timedelta
import logging
from odoo import http
from odoo.http import request, fields
from _datetime import date

_logger = logging.getLogger(__name__)


class EmployeeController(http.Controller):
    @http.route('/api/v3/employee/login', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_login(self, **kw):
        """
        {"jsonrpc": "2.0",
        "params":{"email":"email or ID", "password":"a"}}
        
        Response:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "name": "Md. Miron Ali- 383",
                        "phone": "01842088583",
                        "email": "miron@gdlteamapp.com",
                        "access_token": "dd8b2b39-8d4f-410e-a3e2-231b49589969",
                        "is_technician": true,
                        "is_crm_user": true,
                        "is_manager": true/false,
                        "is_management": true/false,
                        "is_dashboard_user": true/false,
                        "is_attendance_image": true/fasle,
                        "check_out_time_limit": "13:00",
                        "image": false,

                    }
                ],
                "message": "Success"
            }
        }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            crm_type_obj = request.env['crm.type.settings'].sudo()
            email = kw.get('email')
            device_token = kw.get('device_token')
            # password = emp_obj.hash_password(kw.get('password'))
            password = kw.get('password')

            if not email or not password:
                return {
                    'status': 400,
                    'response': [{
                        'error': 'Email and Password are required'
                    }],
                    'message': 'Bad Request'
                }
                
            # technician = emp_obj.search(['&', ('work_email', '=', email), ('technician', '=', True)], limit = 1)
            employee = emp_obj.search(
                [('is_allow_app', '=', True), ('password', '=', password), '|', ('work_email', '=', email),
                 ('id_card_no', '=', email)], limit=1)
            if employee:
                access_token = emp_obj.get_access_token()
                employee.write({
                    'access_token': access_token,
                    'device_token': device_token,
                    'last_login_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                })
                # -----------
                department_id = employee.department_id.id if employee.department_id else None
                department_name = employee.department_id.name if employee.department_id else None

                crm_types = []
                if employee.is_crm_user:
                    crm_type_rows = crm_type_obj.search([])
                    for type in crm_type_rows:
                        type_val = {
                            "type_id": type.id,
                            "name": type.name
                        }
                        crm_types.append(type_val)

                data = {
                    'status': 200,
                    'permission': {
                        "is_crm_user": employee.is_crm_user,
                        'is_service_user': employee.is_service_user,
                        'is_track_location': employee.is_track_location,
                    },
                    'response': [
                        {
                            "id": employee.id,
                            "id_no": employee.id_card_no,
                            "name": employee.name,
                            "phone": employee.work_phone,
                            "email": employee.work_email,
                            "access_token": access_token,
                            "is_technician": employee.technician,
                            "is_crm_user": employee.is_crm_user,
                            "is_track_location": employee.is_track_location,
                            "is_manager": employee.is_manager,
                            "is_management": employee.is_management,
                            "is_dashboard_user": employee.is_dashboard_user,
                            "approver": employee.approver or "",
                            "is_attendance_image": employee.is_attendance_image,
                            "check_out_time_limit": "13:00",
                            "department_id": department_id,
                            "department_name": department_name,
                            "image": employee.image_512,
                            "crm_types": crm_types,
                            "is_checkout_check": employee.is_checkout_check
                        }
                    ],
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 401,
                    'response': [{
                        'error': 'Invalid Email or Password or Permission Denied!'
                    }],
                    'message': 'Unauthorized!'
                }

        else:
            data = {
                'status': 405,
                'response': [{
                    'error': 'Method Not Allowed'
                }],
                'message': 'Method Not Allowed!'
            }
        return data

    @http.route('/api/v3/employee/dept_emp_list', type='json', auth="none", methods=['POST'], csrf=False)
    def department_employee_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}",
                                     "department_id":"{{department_id}}"}}

        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       {
                           "attendances":[
                                    {
                                    'date':.......,
                                    'in_time':......,
                                    'in_address':.......,
                                    'out_time':.......,
                                    'out_address':........
                                    },
                                    {
                                    'date':.......,
                                    'in_time':......,
                                    'in_address':.......,
                                    'out_time':.......,
                                    'out_address':........
                                    }
                                    ]
                       }
                   ],
                   "message": "Success"
               }
            }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            email = kw.get('email')
            access_token = kw.get('access_token')

            try:
                department_id = int(kw.get('department_id'))
            except:
                department_id = 0

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)],
                                      limit=1)  # , ('employee', '=', True)
            if employee:
                emp_rows = emp_obj.search([('department_id', '=', department_id)], order='name asc')
                employees = []
                for row in emp_rows:
                    dict_data = {
                        "id": row.id,
                        "id_no": row.id_card_no,
                        'device_id_no': row.device_user_id,
                        "name": row.name,
                        "phone": row.work_phone,
                        "email": row.work_email,
                        'designation': row.job_id.name if row.job_id else '',
                        "image": row.image_512
                    }
                    employees.append(dict_data)
                data = {
                    'status': 200,
                    'response': [
                        {
                            "employees": employees
                        }
                    ],
                    'message': 'Success!'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/partner/movement/verify', type='json', auth="public", methods=['POST'], csrf=False)
    def is_checked_in(self, **kw):
        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            emp_loc_obj = request.env['technician.location'].sudo()
            employee_id = int(kw.get('employee_id'))
            access_token = kw.get('access_token')
            employee_obj = emp_obj.search(
                [('id', '=', employee_id), ('access_token', '=', access_token)], limit=1)
            date = fields.Datetime.now()
            if employee_obj:
                emp_loc_obj_exist = emp_loc_obj.search([('technician_id', '=', employee_id), ('date', '=', date)],
                                                       limit=1)
                if emp_loc_obj_exist:
                    if emp_loc_obj_exist[0].out_count>0:
                        data = {
                            'status': 401,
                            'response': [
                                {
                                    "email": employee_id,
                                    "access_token": access_token,
                                    "is_checked_in": False
                                }
                            ],
                            'message': 'Employee Already checked-out today',
                        }
                    else:
                        data = {
                            'status': 401,
                            'response': [
                                {
                                    "email": employee_id,
                                    "access_token": access_token,
                                    "is_checked_in": True
                                }
                            ],
                            'message': 'Employee Already checked-In today',
                        }


                else:
                    data = {
                        'status': 401,
                        'response': [
                            {
                                "email": employee_id,
                                "access_token": access_token,
                                "is_checked_in": False
                            }
                        ],
                        'message': 'Employee did not checked-In today',
                    }

            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v3/partner/movement', type='json', auth="none", methods=['POST'], csrf=False)
    def partner_movement_location(self, **kw):

        """
        Employee is resolved from email + access_token (same session as other app APIs).

        {"jsonrpc": "2.0", "params": {
            "email": "rep@example.com",
            "access_token": "206b32bc-94ee-4a8b-903e-2fed85579d1c",
            "movement_data": [
                {
                    "latitude": 23.81,
                    "longitude": 90.41,
                    "notes": "optional client note",
                    "record_time": "2023-10-16T18:00:00"
                }
            ]
        }}

        Track rows are created immediately; address text is filled asynchronously via
        the company-configured map provider (``bquick.geolocation.reverse_geocode``) in a
        ``queue_job`` on channel ``cvl`` (same pattern as ``customer_visit_plan`` geocode jobs).
        Client ``area`` / ``address`` fields are ignored.

        Optional legacy param employee_id: if sent, it must match the authenticated employee.

        Requires ``hr.employee.is_track_location``. If disabled, returns 200 without creating tracks.

        Returns:
            {"status": 200, "response": [{
                "employee_id", "access_token", "queued", "skipped", "jobs_enqueued",
                "is_track_location", "location_tracking_disabled",
                "skipped_same_location" (bool, all points skipped as duplicate location)
            }], ...}
        """

        if request.httprequest.method != 'POST':
            return {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        emp_obj = request.env['hr.employee'].sudo()
        track_obj = request.env['bquick.employee.location.track'].sudo()

        email = kw.get('email')
        access_token = kw.get('access_token')
        movement_data = kw.get('movement_data') or []

        if not email or not access_token:
            return {
                'status': 401,
                'response': ['Invalid Authorization!'],
                'message': 'Unauthorized'
            }

        employee_obj = emp_obj.search(
            [
                '&',
                '|',
                ('work_email', '=', email),
                ('id_card_no', '=', email),
                ('access_token', '=', access_token),
            ],
            limit=1,
        )
        if not employee_obj:
            return {
                'status': 401,
                'response': ['Invalid Authorization!'],
                'message': 'Unauthorized'
            }

        if kw.get('employee_id') not in (None, False, ''):
            try:
                claimed_id = int(kw.get('employee_id'))
            except Exception:
                claimed_id = None
            if claimed_id is not None and claimed_id != employee_obj.id:
                return {
                    'status': 400,
                    'response': ['employee_id does not match authenticated employee.'],
                    'message': 'Bad Request'
                }

        employee_id = employee_obj.id
        company_id = employee_obj.company_id.id or request.env.company.id

        if not employee_obj.is_track_location:
            return {
                'status': 200,
                'response': [
                    {
                        'employee_id': employee_id,
                        'access_token': access_token,
                        'queued': 0,
                        'skipped': 0,
                        'jobs_enqueued': 0,
                        'skipped_same_location': False,
                        'is_track_location': False,
                        'location_tracking_disabled': True,
                    }
                ],
                'message': 'Location tracking is not enabled for this employee.',
            }

        items_to_queue = []
        for item in (movement_data or []):
            if not isinstance(item, dict):
                continue
            lat = item.get('latitude')
            lon = item.get('longitude')
            notes = item.get('notes') or ''
            source = item.get('source') or 'unknown'
            accuracy = item.get('accuracy_m') or item.get('accuracy') or False
            record_time = item.get('record_time_utc') or item.get('record_time')

            try:
                lat_f = float(lat)
                lon_f = float(lon)
            except Exception:
                continue

            record_dt = track_obj._parse_dt_utc(record_time) or fields.Datetime.now()
            try:
                acc_val = float(accuracy) if accuracy not in (None, False, '') else False
            except Exception:
                acc_val = False

            items_to_queue.append({
                'latitude': lat_f,
                'longitude': lon_f,
                'notes': notes,
                'source': source if source in dict(track_obj._fields['source'].selection) else 'unknown',
                'accuracy_m': acc_val if acc_val is not False else False,
                'record_time': fields.Datetime.to_string(record_dt),
            })

        if not items_to_queue:
            return {
                'status': 200,
                'response': [
                    {
                        'employee_id': employee_id,
                        'access_token': access_token,
                        'queued': 0,
                        'skipped': 0,
                        'jobs_enqueued': 0,
                        'skipped_same_location': False,
                    }
                ],
                'message': 'No valid movement points.',
            }

        batch_result = track_obj.create_partner_movement_batch(
            employee_id, company_id, items_to_queue
        )
        if batch_result.get('location_tracking_disabled'):
            return {
                'status': 200,
                'response': [
                    {
                        'employee_id': employee_id,
                        'access_token': access_token,
                        'queued': 0,
                        'skipped': 0,
                        'jobs_enqueued': 0,
                        'skipped_same_location': False,
                        'is_track_location': False,
                        'location_tracking_disabled': True,
                    }
                ],
                'message': 'Location tracking is not enabled for this employee.',
            }

        track_ids = batch_result.get('track_ids') or []
        created = batch_result.get('created', len(track_ids))
        skipped = batch_result.get('skipped', 0)
        skipped_items = batch_result.get('skipped_items') or []

        response_item = {
            'employee_id': employee_id,
            'access_token': access_token,
            'queued': created,
            'skipped': skipped,
            'jobs_enqueued': 0,
            'skipped_same_location': bool(skipped and not created),
            'is_track_location': True,
            'location_tracking_disabled': False,
        }
        if skipped_items:
            response_item['skipped_items'] = skipped_items

        if not track_ids and not skipped:
            return {
                'status': 200,
                'response': [response_item],
                'message': 'No valid movement points.',
            }

        if not track_ids:
            return {
                'status': 200,
                'response': [response_item],
                'message': (
                    'Location unchanged (within company same-location radius); '
                    'no new track created.'
                ),
            }

        track_obj.with_delay(
            channel='cvl',
            eta=10,
            description='Partner movement geocode (%s pts, employee %s)' % (len(track_ids), employee_id),
        )._job_partner_movement_batch(employee_id, company_id, track_ids)
        response_item['jobs_enqueued'] = 1

        message = 'Movement saved; reverse geocoding queued.'
        if skipped:
            message = (
                '%s point(s) saved; %s skipped (same location within company radius).'
                % (created, skipped)
            )

        return {
            'status': 200,
            'response': [response_item],
            'message': message,
        }

    @http.route('/api/v3/employee/check-in', type='json', auth="public", methods=['POST'], csrf=False)
    def employee_check_in(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "latitude":"{{latitude}}",
                                     "longitude":"{{longitude}}",
                                     "address":"{{address}}",
                                     "access_token":"{{access_token}}",
                                     "image1":"image 1"}}

        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       {
                           "email": "miron@gdlteamapp.com",
                           "access_token": "c75bd741-773b-4407-8581-64a67bb776f1"
                       }
                   ],
                   "message": "Success"
               }
            }
        """

        if request.httprequest.method == 'POST':
            user_obj = request.env['res.users'].sudo()
            emp_obj = request.env['hr.employee'].sudo()
            config_obj = request.env['ir.config_parameter'].sudo()
            emp_loc_obj = request.env['technician.location'].sudo()
            partner_movement_obj = request.env['partner.movement'].sudo()
            email = kw.get('email')
            latitude = kw.get('latitude')
            longitude = kw.get('longitude')
            address = kw.get('address')
            access_token = kw.get('access_token')
            image1 = kw.get('image1', None)
            config = config_obj.search([('key', '=', 'hr_employee.allow_location_track')], limit=1)
            # date = datetime.now().strftime('%Y-%m-%d')
            if config:
                ret_minutes = int(config_obj.search([('key', '=', 'hr_employee.no_of_intervals')], limit=1).value)
            else:
                ret_minutes = 0

            dt_time_n = datetime.now()
            dt_time = datetime.now() + timedelta(hours=6)  # .strftime('%Y-%m-%d %H:%M:%S') #char field old
            date = dt_time.date()

            mobile_admin_id = ''
            employee = emp_obj.search(
                [('is_allow_app', '=', True), ('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

            if employee:
                employee_id = employee.id
                partner_id = emp_obj.search(
                    [('id', '=', employee_id), ('access_token', '=', access_token)], limit=1).user_partner_id.id
                if employee.user_id:
                    mobile_admin_id = employee.user_id.id
                else:
                    mobile_admin = user_obj.search([('login', '=', 'mobile@ogroni.com')], limit=1)
                    if mobile_admin:
                        mobile_admin_id = mobile_admin.id

                if latitude and longitude and address:
                    emp_loc_obj_exist = emp_loc_obj.search([('technician_id', '=', employee_id), ('date', '=', date)],
                                                           limit=1)
                    if emp_loc_obj_exist:
                        data = {
                            'status': 401,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token,
                                    "check_in_time": emp_loc_obj_exist[0].in_time
                                }
                            ],
                            'message': 'Already checked-In today {0}'.format(date),
                        }
                    else:


                        emp_location = {
                            'date': date,
                            'in_time': dt_time,
                            'in_dtime_n': dt_time_n,
                            'in_latitude': latitude,
                            'in_longitude': longitude,
                            'in_latitude_n': latitude,
                            'in_longitude_n': longitude,
                            'in_address': address,
                            'status': True,
                            'in_image1': image1,
                            'create_uid': mobile_admin_id,
                            'write_uid': mobile_admin_id
                        }

                        employee.write({
                            'location_ids': [(0, 0, emp_location)],
                            'last_login_time': datetime.now(),
                            'latitude': latitude,
                            'longitude': longitude,
                            'map_address': address,
                            'write_uid': mobile_admin_id,
                            'recent_location_track_time': fields.Datetime.now(),
                        })

                        data = {
                            'status': 200,
                            "no_of_intervals": ret_minutes,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token,
                                    "check_in_time": dt_time,
                                }
                            ],
                            'message': 'Success!'
                        }

                        # ---------------
                        self.action_submit_attendance(employee_id, dt_time_n)

                else:
                    data = {
                        'status': 400,
                        'response': "Bad Request.'latitude, longitude or address' parameter is missing."
                    }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v3/employee/check-out', type='json', auth="public", methods=['POST'], csrf=False)
    def employee_check_out(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "latitude":"{{latitude}}",
                                     "longitude":"{{longitude}}",
                                     "address":"{{address}}",
                                     "access_token":"{{access_token}}",
                                     "image1":"image 1"}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':
            user_obj = request.env['res.users'].sudo()
            emp_obj = request.env['hr.employee'].sudo()
            emp_loc_obj = request.env['technician.location'].sudo()
            partner_movement_obj = request.env['partner.movement'].sudo()
            email = kw.get('email')
            latitude = kw.get('latitude')
            longitude = kw.get('longitude')
            address = kw.get('address')
            access_token = kw.get('access_token')
            image1 = kw.get('image1', None)

            # date = datetime.now().strftime('%Y-%m-%d')
            dt_time_n = datetime.now()
            dt_time = datetime.now() + timedelta(hours=6)  # .strftime('%Y-%m-%d %H:%M:%S') #char field old
            date = dt_time.date()

            mobile_admin_id = ''
            employee = emp_obj.search(
                [('is_allow_app', '=', True), ('work_email', '=', email), ('access_token', '=', access_token)], limit=1)
            if employee:
                employee_id = employee.id
                partner_id = emp_obj.search(
                    [('id', '=', employee_id), ('access_token', '=', access_token)], limit=1).user_partner_id.id
                if employee.user_id:
                    mobile_admin_id = employee.user_id.id
                else:
                    mobile_admin = user_obj.search([('login', '=', 'mobile@ogroni.com')], limit=1)
                    if mobile_admin:
                        mobile_admin_id = mobile_admin.id

                if latitude and longitude and address:
                    emp_loc_obj_checkedin = emp_loc_obj.search(
                        [('technician_id', '=', employee_id), ('date', '=', date)], limit=1)
                    if not emp_loc_obj_checkedin:
                        data = {
                            'status': 401,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token
                                }
                            ],
                            'message': 'Required checked-In today {0}'.format(date),
                        }
                    else:
                        out_count = emp_loc_obj_checkedin[0].out_count + 1

                        emp_location = {
                            'out_latitude': latitude,
                            'out_longitude': longitude,
                            'out_latitude_n': latitude,
                            'out_longitude_n': longitude,
                            'out_address': address,
                            'out_time': dt_time,
                            'out_dtime_n': dt_time_n,
                            'write_uid': mobile_admin_id,
                            'status': False,
                            'out_image1': image1,
                            'out_count': out_count
                        }
                        emp_loc_obj_checkedin.write(emp_location)
                        employee.write({'latitude': latitude,
                                        'longitude': longitude,
                                        'map_address': address,
                                        'write_uid': mobile_admin_id,
                                        'recent_location_track_time': fields.Datetime.now(),
                                        })

                        data = {
                            'status': 200,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token,
                                    "check_out_time": dt_time
                                }
                            ],
                            'message': 'Success!'
                        }
                        # ---------------
                        self.action_submit_attendance(employee_id, dt_time_n)

                else:
                    data = {
                        'status': 400,
                        'response': "Bad Request. 'latitude or longitude or address' parameter is missing."
                    }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/employee/attendance_list', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_attendance_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}"}}
    
        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       {
                           "attendances":[ 
                                    { 
                                    'date':......., 
                                    'in_time':......, 
                                    'in_address':......., 
                                    'out_time':......., 
                                    'out_address':........
                                    },
                                    { 
                                    'date':......., 
                                    'in_time':......, 
                                    'in_address':......., 
                                    'out_time':......., 
                                    'out_address':........
                                    }
                                    ]
                       }
                   ],
                   "message": "Success"
               }
            }
        """

        if request.httprequest.method == 'POST':
            user_obj = request.env['res.users'].sudo()
            emp_obj = request.env['hr.employee'].sudo()
            emp_loc_obj = request.env['technician.location'].sudo()
            email = kw.get('email')
            latitude = kw.get('latitude')
            longitude = kw.get('longitude')
            address = kw.get('address')
            access_token = kw.get('access_token')
            # date = datetime.now().strftime('%Y-%m-%d')
            dt_time = datetime.now()  # .strftime('%Y-%m-%d %H:%M:%S')
            date = dt_time.date()

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)],
                                      limit=1)  # , ('employee', '=', True)
            if employee:
                att_rows = emp_loc_obj.search([('technician_id', '=', employee.id)], order='date desc')
                attendances = []
                for row in att_rows:
                    att_dict = {
                        'date': row.date,
                        'in_time': row.in_time,
                        'in_address': row.in_address,
                        'out_time': row.out_time,
                        'out_address': row.out_address,
                        'in_image1': row.in_image1,
                        'out_image1': row.out_image1,
                        'checkout_count': row.out_count
                    }
                    attendances.append(att_dict)
                data = {
                    'status': 200,
                    'response': [
                        {
                            "attendances": attendances
                        }
                    ],
                    'message': 'Success!'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/employee/attendance_list_emp', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_attendance_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}",
                                     "employee_id":"{{employee_id}}",
                                     "date_from":"{{yyyy-mm-dd}}",
                                     "date_to":"{{yyyy-mm-dd}}"
                                     }}
        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       {
                           "attendances":[
                                    {
                                    'date':.......,
                                    'in_time':......,
                                    'in_address':.......,
                                    'out_time':.......,
                                    'out_address':........,
                                    'in_image1':.....,
                                    'out_image1':....,
                                    'checkout_count':...
                                    },
                                    {
                                    'date':.......,
                                    'in_time':......,
                                    'in_address':.......,
                                    'out_time':.......,
                                    'out_address':........,
                                    'in_image1':.....,
                                    'out_image1':....,
                                    'checkout_count':...
                                    }
                                    ]
                       }
                   ],
                   "message": "Success"
               }
            }
        """

        if request.httprequest.method == 'POST':
            user_obj = request.env['res.users'].sudo()
            emp_obj = request.env['hr.employee'].sudo()
            emp_loc_obj = request.env['technician.location'].sudo()

            email = kw.get('email')
            latitude = kw.get('latitude')
            longitude = kw.get('longitude')
            address = kw.get('address')
            access_token = kw.get('access_token')

            try:
                employee_id = int(kw.get('employee_id'))
            except:
                employee_id = 0

            date_from1 = kw.get('date_from')
            date_to1 = kw.get('date_to')

            date_flag = True
            try:
                date_from = datetime.strptime(str(date_from1), '%Y-%m-%d')
                date_to = datetime.strptime(str(date_to1), '%Y-%m-%d')
                if date_from > date_to:
                    date_flag = False
            except:
                date_flag = False

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)],
                                      limit=1)  # , ('employee', '=', True)
            if employee:
                if date_flag == False:
                    data = {
                        'status': 403,
                        'response': ['Invalid Dates!'],
                        'message': 'Unauthorized'
                    }
                else:
                    att_rows = emp_loc_obj.search(
                        [('technician_id', '=', employee_id), ('date', '>=', date_from), ('date', '<=', date_to)],
                        order='date desc')
                    attendances = []
                    for row in att_rows:
                        att_dict = {
                            'date': row.date,
                            'in_time': row.in_time,
                            'in_address': row.in_address,
                            'out_time': row.out_time,
                            'out_address': row.out_address,
                            'in_image1': row.in_image1,
                            'out_image1': row.out_image1,
                            'checkout_count': row.out_count
                        }
                        attendances.append(att_dict)
                    data = {
                        'status': 200,
                        'response': [
                            {
                                "attendances": attendances
                            }
                        ],
                        'message': 'Success!'
                    }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/employee/location-track', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_check_location_track(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "latitude":"{{latitude}}",
                                     "longitude":"{{longitude}}",
                                     "address":"{{address}}",
                                     "access_token":"{{access_token}}"}}
    
        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            emp_loc_obj = request.env['technician.location'].sudo()
            email = kw.get('email')
            latitude = kw.get('latitude')
            longitude = kw.get('longitude')
            address = kw.get('address')
            access_token = kw.get('access_token')
            # date = datetime.now().strftime('%Y-%m-%d')
            dt_time = datetime.now()  # .strftime('%Y-%m-%d %H:%M:%S')
            date = dt_time.date()

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)],
                                      limit=1)  # , ('employee', '=', True)
            if employee:
                if latitude and longitude:
                    checkin_location = emp_loc_obj.search(
                        [('technician_id', '=', employee.id), ('date', '=', date), ('status', '=', True)], limit=1)
                    if not checkin_location:
                        data = {
                            'status': 401,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token
                                }
                            ],
                            'message': 'Required checked-In today {0}'.format(date),
                        }
                    else:
                        employee.write({
                            'latitude': latitude,
                            'longitude': longitude,
                            'map_address': address or ''
                        })

                        data = {
                            'status': 200,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token
                                }
                            ],
                            'message': 'Success'
                        }
                else:
                    data = {
                        'status': 400,
                        'response': "Bad Request. 'latitude or longitude or address' parameter is missing."
                    }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v3/shop_list', type='json', auth="none", methods=['POST'], csrf=False)
    def get_shop_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                     "access_token":"{{access_token}}"}}
    
        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       { 
                'id':...., 
                'name':...., 
                'store_address':...., 
                'mobile':...., 
                'email':.....
                },
                { 
                'id':...., 
                'name':..., 
                'store_address':...., 
                'mobile':...., 
                'email':.....
            }
                   ],
                   "message": "Success"
               }
            }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()

            email = kw.get('email')
            access_token = kw.get('access_token')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)],
                                      limit=1)  # , ('is_crm_user', '=', True)
            if employee:
                location_rows = request.env['stock.location'].sudo().search(
                    [('usage', '=', 'internal'), ('state', '=', 'done')], order='name')
                locations = []
                for rec in location_rows:
                    vals = {
                        'id': rec.id,
                        'name': rec.name if rec.name else None,
                        'store_address': rec.store_address if rec.store_address else None,
                        'mobile': rec.mobile if rec.mobile else None,
                        'email': rec.email if rec.email else None
                    }
                    locations.append(vals)
                data = {
                    'status': 200,
                    'response': locations,
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/crm/lead/create', type='json', auth="public", methods=['POST'], csrf=False)
    def crm_create_lead(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                      "access_token":"{{access_token}}",
                                      "customer_id":"{{customer_id}}",
                                      "lead_name":"{{lead_name}}",
                                      "planned_revenue": 100,
                                      "probability":60,
                                      "date_deadline":"2022-05-30",
                                      "priority":"0",
                                      "expected_product_ids":"product_id1,product_id2,product_id3",
                                      "using_products":"pureit",
                                      "details":"lanshan 1550 needed",
                                      "check_in_time":"2022-05-30 14:20:00",
                                      "check_out_time":"2022-05-30 15:50:00",
                                      "visit_address":"geo location",
                                      "next_schedule":"2022-05-30",
                                      "visit_image1":"image 1",
                                      "visit_type_id": 1}}
        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       {
                        "email": "miron@gdlteamapp.com",
                        "customer_name": "Mr. abc",
                        "lead_name": "Purifier Sale",
                        "message": "Lead created successfully",
                        "access_token": "c75bd741-773b-4407-8581-64a67bb776f1"
                       }
                   ],
                   "message": "Success"
               }
            }
        """
        # "customer_mobile_no": "{{customer_mobile_no}}",
        # "customer_email": "{{customer_email}}",
        # "address": "{{address}}",

        if request.httprequest.method == 'POST':
            user_obj = request.env['res.users'].sudo()
            partner_obj = request.env['res.partner'].sudo()
            emp_obj = request.env['hr.employee'].sudo()
            crm_obj = request.env['crm.lead'].sudo()

            email = kw.get('email')
            access_token = kw.get('access_token')

            try:
                customer_id = int(kw.get('customer_id'))
            except:
                customer_id = 0

            lead_name = kw.get('lead_name')
            customer_name = ''  # kw.get('customer_name')
            customer_mobile_no = ''  # kw.get('customer_mobile_no')
            customer_email = ''  # kw.get('customer_email')

            planned_revenue = kw.get('planned_revenue') or 0
            probability = kw.get('probability') or 0
            date_deadline = kw.get('date_deadline') or None
            priority = kw.get('priority') or "0"

            # --------------
            expected_product_ids = str(kw.get('expected_product_ids'))
            using_products = kw.get('using_products')
            details = kw.get('details')
            check_in_time1 = kw.get('check_in_time')
            check_out_time1 = kw.get('check_out_time')
            visit_address = kw.get('visit_address')
            next_schedule1 = kw.get('next_schedule')

            visit_image1 = kw.get('visit_image1', None)
            try:
                visit_type_id = int(kw.get('visit_type_id'))
            except:
                visit_type_id = None

            try:
                check_in_time = datetime.strptime(str(check_in_time1), '%Y-%m-%d %H:%M:%S') - timedelta(hours=6)
                check_out_time = datetime.strptime(str(check_out_time1), '%Y-%m-%d %H:%M:%S') - timedelta(hours=6)
            except:
                check_in_time = None
                check_out_time = None

            try:
                next_schedule = datetime.strptime(str(next_schedule1), '%Y-%m-%d')
            except:
                next_schedule = None

            # ------------------
            try:
                planned_revenue = int(planned_revenue)
            except:
                planned_revenue = 0

            try:
                probability = int(probability)
            except:
                probability = 0

            try:
                date_deadline = datetime.strptime(str(date_deadline), "%Y-%m-%d")
            except:
                date_deadline = None

            employee = emp_obj.search(
                [('work_email', '=', email), ('is_crm_user', '=', True), ('access_token', '=', access_token)], limit=1)
            mobile_admin_id = ''
            if employee:
                if employee.user_id:
                    mobile_admin_id = employee.user_id.id
                else:
                    mobile_admin = user_obj.search([('login', '=', 'mobile@ogroni.com')], limit=1)
                    if mobile_admin:
                        mobile_admin_id = mobile_admin.id

                crm_employee_id = employee.id
                cust_obj = partner_obj.search([('id', '=', customer_id)], limit=1)
                if not cust_obj:
                    data = {
                        'status': 403,
                        'response': ['Invalid Customer!'],
                        'message': 'Failed!'
                    }

                    # customer_cr = "INSERT INTO res_partner (name, display_name, active, type, mobile, mobile_customer, mobile_customer_type, is_company, customer_rank, country_id,email) " \
                    #               "VALUES ('{0}', '{1}', '{2}', '{3}', '{4}', '{5}', '{6}', '{7}', '{8}', '{9}','{10}')"
                    #               .format(
                    #     customer_name, customer_name, True, 'contact', customer_mobile_no, True, 'retail', False, 1, 19,
                    #     customer_email)
                    #
                    # request.env.cr.execute(customer_cr)

                    # vals = {
                    #     'name':customer_name,
                    #     'display_name':customer_name,
                    #     'active':True,
                    #     'type':'contact',
                    #     'mobile':customer_mobile_no,
                    #     'mobile_customer':True,
                    #     'mobile_customer_type':'retail',
                    #     'is_company':True,
                    #     'customer_rank':1,
                    #     'country_id':19,
                    #     'email': customer_email,
                    #     'street': address,
                    #     'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    #     'registration_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    #     'lang': "en_US",
                    #     #'tz': "Asia/Dhaka",
                    #     'message_bounce': 0,
                    #     'invoice_warn': 'no-message',
                    #     'supplier_rank': 0,
                    #     'sale_warn': 'no-message',
                    #     'picking_warn': 'no-message',
                    #     'purchase_warn': 'no-message',
                    #     'color': 0,
                    #     #'partner_share': True,
                    #     'active': True,
                    #     #'create_uid': mobile_admin_id or None,
                    #     #'write_uid': mobile_admin_id or None
                    #     #'create_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    #     #'write_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    # }
                    # #partner_obj.write(vals)
                    #
                    # cust_obj = partner_obj.create(vals)

                else:
                    date = datetime.now()
                    # date = datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    type = 'opportunity'
                    cuid = mobile_admin_id
                    # print("----cuid-------",cuid)
                    # -------------
                    exp_prod_list = []
                    exp_product_ids = []
                    if expected_product_ids:
                        exp_prod_list = expected_product_ids.split(',')
                    for k in range(len(exp_prod_list)):
                        prod_id = exp_prod_list[k]
                        product_rec = request.env['product.product'].sudo().search(
                            [('id', '=', prod_id), ('app_sell', '=', True)], limit=1)
                        if product_rec:
                            exp_product_ids.append(prod_id)

                    # --------------
                    cr_vals = {
                        'type': type,
                        'name': lead_name,
                        'partner_id': cust_obj[0].id,
                        'email_from': cust_obj[0].email,
                        'phone': cust_obj[0].mobile,
                        'contact_name': cust_obj[0].name,
                        'planned_revenue': planned_revenue,
                        'probability': probability,
                        'date_deadline': date_deadline,
                        'priority': priority,
                        'active': True,
                        'create_uid': cuid or None,
                        'write_uid': cuid or None,
                        'representative_id': crm_employee_id,

                        'expected_product_ids': exp_product_ids,
                        'using_products': using_products,
                        'details': details,
                        'check_in_time': check_in_time,
                        'check_out_time': check_out_time,
                        'visit_address': visit_address,
                        'next_schedule': next_schedule,
                        'visit_image1': visit_image1,
                        'visit_type_id': visit_type_id
                        # 'create_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        # 'write_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    }
                    crm_obj.create(cr_vals)
                    crm_id = 0
                    if crm_obj:
                        crm_id = crm_obj.id

                    data = {
                        'status': 200,
                        'response': [
                            {
                                "id": crm_id,
                                "email": email,
                                "customer_name": cust_obj[0].name,
                                "lead_name": lead_name,
                                "message": "Lead created successfully"
                            }
                        ],
                        'message': 'Success'
                    }

            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v3/crm/lead/list', type='json', auth="none", methods=['POST'], csrf=False)
    def crm_lead_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                     "access_token":"{{access_token}}"}}
    
        Returns:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
               "status": 200,
               "response": [
                   {
                       "lead_list":[ 
                                { 
                            'type':......., 
                            'name':......, 
                            'partner_id':......., 
                            'email_from':......., 
                            'phone':........,
                            'contact_name':........,
                            'planned_revenue':........,
                            'probability':........,
                            'date_deadline':........,
                            'priority':........,
                            'stage':........
                        },
                        { 
                            'type':......., 
                            'name':......, 
                            'partner_id':......., 
                            'email_from':......., 
                            'phone':........,
                            'contact_name':........,
                            'planned_revenue':........,
                            'probability':........,
                            'date_deadline':........,
                            'priority':........,
                            'stage':........
                        },
            
                                ]
                   }
               ],
               "message": "Success"
            }
            }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            crm_obj = request.env['crm.lead'].sudo()

            email = kw.get('email')
            access_token = kw.get('access_token')

            employee = emp_obj.search(
                [('work_email', '=', email), ('is_crm_user', '=', True), ('access_token', '=', access_token)], limit=1)
            if employee:
                crm_leads = []
                lead_rows = crm_obj.search([('representative_id', '=', employee.id), ('active', '=', True)],
                                           order='id desc')
                for rec in lead_rows:
                    expprod_str = ''
                    for expprod in rec.expected_product_ids:
                        if expprod_str == '':
                            expprod_str = expprod.name
                        else:
                            expprod_str += ', ' + expprod.name

                    try:
                        check_in_time = rec.check_in_time + timedelta(hours=6)
                    except:
                        check_in_time = ''

                    try:
                        check_out_time = rec.check_out_time + timedelta(hours=6)
                    except:
                        check_out_time = ''

                    lead_vals = {
                        'type': rec.type,
                        'name': rec.name,
                        'partner_id': rec.partner_id.id if rec.partner_id else None,
                        'email_from': rec.email_from,
                        'phone': rec.phone,
                        'contact_name': rec.contact_name,
                        'planned_revenue': rec.planned_revenue,
                        'probability': rec.probability,
                        'date_deadline': rec.date_deadline,
                        'priority': rec.priority,
                        'stage': rec.stage_id.name if rec.stage_id else None,
                        'expected_product_ids': expprod_str,
                        'using_products': rec.using_products,
                        'details': rec.details,
                        'check_in_time': check_in_time,
                        'check_out_time': check_out_time,
                        'visit_address': rec.visit_address,
                        'next_schedule': rec.next_schedule or '',
                        'visit_image1': rec.visit_image1,
                        'visit_type_id': rec.visit_type_id.name if rec.visit_type_id else ''
                    }
                    crm_leads.append(lead_vals)

                data = {
                    'status': 200,
                    'response': [
                        {
                            "lead_list": crm_leads
                        }
                    ],
                    'message': 'Success!'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v3/employee/profile', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_employee_profile(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "employees": [
                            {
                                "name": "Md. Miron Ali- 383",
                                "emp_id": "383",
                                "biometric_id": "383",
                                "department": "Sales and Service",
                                "designation": "Sr.Technican",
                                "reporting_manager": "ABM Zahidul Islam",
                                "work_email": "miron@gdlteamapp.com",
                                "work_mobile": "01842088583",
                                "personal_mobile": "01842088583",
                                "nid": "5969004604",
                                "joining_date": "2019-10-03"
                            }
                        ]
                    }
                ],
                "message": "Success!"
            }
        }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            email = kw.get('email')
            access_token = kw.get('access_token')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)
            if employee:
                employees = []
                emp_dict = {
                    'name': employee[0].name,
                    'emp_id': employee[0].id_card_no,
                    'biometric_id': employee[0].device_user_id,
                    'department': employee[0].department_id.name if employee[0].department_id else None,
                    'designation': employee[0].job_id.name if employee[0].job_id else None,
                    'reporting_manager': employee[0].parent_id.name if employee[0].parent_id else None,
                    'work_email': employee[0].work_email,
                    'work_mobile': employee[0].mobile_phone,
                    'personal_mobile': employee[0].contact_no,
                    'nid': employee[0].nid,
                    'joining_date': employee[0].initial_employment_date
                    # 'image': employee[0].image_1920
                }
                employees.append(emp_dict)
                data = {
                    'status': 200,
                    'response': [
                        {
                            "employees": employees
                        }
                    ],
                    'message': 'Success!'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/payroll/payslip', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_payroll_payslip(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "payslips": [
                            {
                                "emp_name": "Md. Miron Ali- 383",
                                "emp_id": "383",
                                "department": "Sales and Service",
                                "designation": "Sr.Technican",
                                "slip_number": "SLIP/553",
                                "slip_name": "Salary Slip - Md. Miron Ali- 383 - May 2022",
                                "date_from": "2022-05-01",
                                "date_to": "2022-05-31",
                                "status": "Done",
                                "lines": [
                                    {
                                        "name": "Basic Salary",
                                        "category": "Basic",
                                        "type": "A",
                                        "amount": 7865.0
                                    },
                                    {
                                        "name": "House Rent Allowance",
                                        "category": "Allowance",
                                        "type": "A",
                                        "amount": 4719.0
                                    },
                                    {
                                        "name": "Conveyance Allowance",
                                        "category": "Allowance",
                                        "type": "A",
                                        "amount": 1573.0
                                    },
                                    {
                                        "name": "Medical Allowance",
                                        "category": "Allowance",
                                        "type": "A",
                                        "amount": 1573.0
                                    },
                                    {
                                        "name": "Gross",
                                        "category": "Gross",
                                        "type": "",
                                        "amount": 15730.0
                                    },
                                    {
                                        "name": "Provident Fund",
                                        "category": "Deduction",
                                        "type": "C",
                                        "amount": -1101.0
                                    },
                                    {
                                        "name": "Absence",
                                        "category": "Deduction",
                                        "type": "C",
                                        "amount": -507.42
                                    },
                                    {
                                        "name": "Net Salary",
                                        "category": "Net",
                                        "type": "D",
                                        "amount": 14121.58
                                    }
                                ]
                            }
                        ]
                    }
                ],
                "message": "Success!"
            }
        }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            payslip_obj = request.env['hr.payslip'].sudo()

            email = kw.get('email')
            access_token = kw.get('access_token')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)
            if employee:
                payslips = []
                payslips_rows = payslip_obj.search([('employee_id', '=', employee.id)], order='date_from desc')
                for rec in payslips_rows:
                    lines = []
                    for line in rec.line_ids:
                        if line.total != 0:
                            line_data = {
                                'name': line.name,
                                'category': line.category_id.name if line.category_id else None,
                                'type': str(line.cat_type).upper() if line.cat_type else '',
                                'amount': line.total
                            }
                            lines.append(line_data)

                    data_dict = {
                        'emp_name': employee[0].name,
                        'emp_id': employee[0].id_card_no,
                        'department': employee[0].department_id.name if employee[0].department_id else None,
                        'designation': employee[0].job_id.name if employee[0].job_id else None,
                        'slip_number': rec.number or None,
                        'slip_name': rec.name,
                        'date_from': rec.date_from,
                        'date_to': rec.date_to,
                        'status': dict(rec._fields['state'].selection).get(rec.state),
                        'lines': lines
                    }
                    payslips.append(data_dict)

                data = {
                    'status': 200,
                    'response': [
                        {
                            "payslips": payslips
                        }
                    ],
                    'message': 'Success!'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/leave/types', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_leave_types(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "types": [
                            {
                                "id": 8,
                                "name": "Casual Leave",
                                "allocation_count": 10.0,
                                "leave_count": 0.0,
                                "available": 10.0
                            },
                            {
                                "id": 9,
                                "name": "Medical Leave",
                                "allocation_count": 14.0,
                                "leave_count": 3.0,
                                "available": 11.0
                            },
                            {
                                "id": 12,
                                "name": "Co.L",
                                "allocation_count": 0,
                                "leave_count": 0,
                                "available": 0
                            },
                            {
                                "id": 13,
                                "name": "Unpaid Leave",
                                "allocation_count": 0,
                                "leave_count": 0,
                                "available": 0
                            },
                            {
                                "id": 14,
                                "name": "Paid Time Off",
                                "allocation_count": 0,
                                "leave_count": 0,
                                "available": 0
                            }
                        ]
                    }
                ],
                "message": "Success!"
            }
        }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            type_obj = request.env['hr.leave.type'].sudo()

            email = kw.get('email')
            access_token = kw.get('access_token')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)
            if employee:
                year = datetime.today().year
                start_date = date(year, 1, 1)
                end_date = date(year, 12, 31)
                employee_id = employee[0].id

                types = []
                lvtype_rows = type_obj.search([('year', '=', year)], order='sequence asc')
                for rec in lvtype_rows:
                    # ------------
                    leave_sql = """
                    SELECT type_id,sum(alloc_count) as allocation,sum(leave_count) as leave FROM (
                        SELECT hla.employee_id AS emp_id, hlt.id as type_id, COALESCE(SUM(hla.number_of_days), 0) AS alloc_count, 0 as leave_count
                            FROM hr_leave_type hlt
                            JOIN hr_leave_allocation hla ON hla.holiday_status_id = hlt.id
                            WHERE hla.state='validate' AND hlt.active='True' AND hlt.year = '{0}'
                            AND employee_id = {1}
                            AND hlt.id = {2}
                            GROUP BY hla.employee_id, hlt.id
                        UNION ALL
                        SELECT hl.employee_id AS emp_id, hlt.id as type_id,	0 as alloc_count, COALESCE(SUM(hl.number_of_days), 0) AS leave_count
                            FROM hr_leave_type hlt
                            JOIN hr_leave hl ON hl.holiday_status_id = hlt.id
                            WHERE hl.state='validate' AND hlt.active='True' AND hlt.year = '{0}'
                            AND employee_id = {1}
                            AND hlt.id = {2}
                            GROUP BY hl.employee_id, hlt.id
                        ) tbl
                    GROUP BY type_id
                    """.format(year, employee_id, rec.id)
                    request.env.cr.execute(leave_sql)
                    leave_res = request.env.cr.dictfetchall()
                    if leave_res:
                        allocation_count = leave_res[0]['allocation']
                        leave_count = leave_res[0]['leave']
                    else:
                        allocation_count = 0
                        leave_count = 0

                    # ----------------
                    data_dict = {
                        'id': rec.id,
                        'name': rec.name,
                        'allocation_count': allocation_count,
                        'leave_count': leave_count,
                        'available': allocation_count - leave_count
                    }
                    types.append(data_dict)

                data = {
                    'status': 200,
                    'response': [
                        {
                            "types": types
                        }
                    ],
                    'message': 'Success!'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/leave/create', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_leave_create(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}",
                                     "type_id":"{{type_id}}",
                                     "from_date":"{{yyyy-mm-dd}}",
                                     "to_date":"{{yyyy-mm-dd}}"}}

        Returns:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "id": 393,
                        "message": "Leave request submitted successfully"
                    }
                ],
                "message": "Success"
            }
        }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            type_obj = request.env['hr.leave.type'].sudo()
            leave_obj = request.env['hr.leave'].sudo()
            email = kw.get('email')
            access_token = kw.get('access_token')
            type_id = kw.get('type_id')
            from_date1 = kw.get('from_date')
            to_date1 = kw.get('to_date')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)
            if employee:
                employee_id = employee[0].id
                lvtype_row = type_obj.search([('id', '=', type_id)], limit=1)
                if not lvtype_row:
                    data = {
                        'status': 402,
                        'response': ['Invalid Leave Type!'],
                        'message': 'Unauthorized'
                    }
                else:
                    date_flag = True
                    try:
                        from_date = datetime.strptime(str(from_date1), '%Y-%m-%d')
                        to_date = datetime.strptime(str(to_date1), '%Y-%m-%d')
                        if from_date > to_date:
                            date_flag = False
                    except:
                        date_flag = False

                    if date_flag == False:
                        data = {
                            'status': 403,
                            'response': ['Invalid Leave Dates!'],
                            'message': 'Unauthorized'
                        }
                    else:
                        if from_date and to_date:
                            number_of_days = \
                                request.env['hr.leave'].sudo()._get_number_of_days(from_date, to_date, employee_id)[
                                    'days']
                        else:
                            number_of_days = 0

                        dict_vals = {
                            'name': lvtype_row.name,
                            'employee_id': employee_id,
                            'holiday_status_id': lvtype_row.id,
                            'request_date_from': from_date,
                            'request_date_to': to_date,
                            'date_from': from_date,
                            'date_to': to_date,
                            'number_of_days': number_of_days,
                            'job_id': employee[0].job_id.id if employee[0].job_id else None,
                            'work_location_id': employee[0].work_location_id.id if employee[
                                0].work_location_id else None
                        }
                        create_flag = True
                        try:
                            leave = leave_obj.create(dict_vals)
                        except:
                            create_flag = False

                        # ----------------
                        if create_flag == True:
                            data = {
                                'status': 200,
                                'response': [
                                    {
                                        "id": leave.id or None,
                                        "message": "Leave request submitted successfully"
                                    }
                                ],
                                'message': 'Success'
                            }
                        else:
                            data = {
                                'status': 404,
                                'response': ['Failed! Please check leave balance/date.'],
                                'message': 'Unauthorized'
                            }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/leave/details', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_leave_details(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "leaves": [
                            {
                                "emp_name": "Md. Miron Ali- 383",
                                "emp_id": "383",
                                "department": "Sales and Service",
                                "designation": "Sr.Technican",
                                "type": "Casual Leave",
                                "type_code": "CL",
                                "date_from": "2022-12-01",
                                "date_to": "2022-12-02",
                                "number_of_days": 2.0,
                                "status": "To Approve"
                            },
                            {
                                "emp_name": "Md. Miron Ali- 383",
                                "emp_id": "383",
                                "department": "Sales and Service",
                                "designation": "Sr.Technican",
                                "type": "Medical Leave",
                                "type_code": "ML",
                                "date_from": "2022-06-23",
                                "date_to": "2022-06-23",
                                "number_of_days": 1.0,
                                "status": "Approved"
                            }
                        ]
                    }
                ],
                "message": "Success!"
            }
        }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            leave_obj = request.env['hr.leave'].sudo()

            email = kw.get('email')
            access_token = kw.get('access_token')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)
            if employee:
                leaves = []
                leaves_rows = leave_obj.search([('employee_id', '=', employee.id)], order='request_date_from desc')
                for rec in leaves_rows:
                    lv_dict = {
                        'emp_name': employee[0].name,
                        'emp_id': employee[0].id_card_no,
                        'department': employee[0].department_id.name if employee[0].department_id else None,
                        'designation': employee[0].job_id.name if employee[0].job_id else None,
                        'type': rec.holiday_status_id.name if rec.holiday_status_id else None,
                        'type_code': rec.holiday_status_id.type_code if rec.holiday_status_id else None,
                        'date_from': rec.request_date_from,
                        'date_to': rec.request_date_to,
                        'number_of_days': rec.number_of_days,
                        'status': dict(rec._fields['state'].selection).get(rec.state),
                        'first_approve_reject': rec.first_approve_reject,
                        'second_approve_reject': rec.second_approve_reject
                    }
                    leaves.append(lv_dict)

                data = {
                    'status': 200,
                    'response': [
                        {
                            "leaves": leaves
                        }
                    ],
                    'message': 'Success!'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/leave/approve_reject', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_leave_approve_reject(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}",
                                     "leave_id":"{{id}}",
                                     "approver":"1/2",
                                     "action_type":"approve/reject"

        Returns:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "id": 393,
                        "message": "Leave approved/rejected successfully"
                    }
                ],
                "message": "Success"
            }
        }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            leave_obj = request.env['hr.leave'].sudo()
            email = kw.get('email')
            access_token = kw.get('access_token')
            try:
                leave_id = kw.get('leave_id')
            except:
                leave_id = 0

            approver = str(kw.get('approver'))
            action_type = kw.get('action_type')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)
            if employee:
                employee_id = employee[0].id
                lv_row = leave_obj.search([('id', '=', leave_id)], limit=1)
                if not lv_row:
                    data = {
                        'status': 402,
                        'response': ['Invalid Leave!'],
                        'message': 'failed'
                    }
                else:
                    if approver not in ['1', '2']:
                        data = {
                            'status': 403,
                            'response': ['Invalid Approver!'],
                            'message': 'failed'
                        }
                    else:
                        if action_type == 'approve':
                            if approver == '1':
                                lv_row.write(
                                    {'first_approve_reject': 'approve', 'first_approve_reject_id': employee_id})
                            elif approver == '2':
                                lv_row.write(
                                    {'second_approve_reject': 'approve', 'second_approve_reject_id': employee_id})
                            # -----------
                            data = {
                                'status': 200,
                                'response': [
                                    {
                                        "id": leave_id or None,
                                        "message": "Leave approved successfully"
                                    }
                                ],
                                'message': 'Success'
                            }
                        elif action_type == 'reject':
                            if approver == '1':
                                lv_row.write(
                                    {'first_approve_reject': 'reject', 'first_approve_reject_id': employee_id})
                            elif approver == '2':
                                lv_row.write(
                                    {'second_approve_reject': 'reject', 'second_approve_reject_id': employee_id})

                            # -----------
                            data = {
                                'status': 200,
                                'response': [
                                    {
                                        "id": leave_id or None,
                                        "message": "Leave rejected successfully"
                                    }
                                ],
                                'message': 'Success'
                            }
                        else:
                            data = {
                                'status': 404,
                                'response': ['Failed! Please check action type'],
                                'message': 'Failed'
                            }
                        # ----------------
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/leave/child_list', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_leave_child_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "leaves": [
                            {
                            "id": 123,
                                "emp_name": "Md. Miron Ali- 383",
                                "emp_id": "383",
                                "department": "Sales and Service",
                                "designation": "Sr.Technican",
                                "type": "Casual Leave",
                                "type_code": "CL",
                                "date_from": "2022-12-01",
                                "date_to": "2022-12-02",
                                "number_of_days": 2.0,
                                "status": "To Approve",
                                'first_approve_reject': '',
                                'second_approve_reject': ''
                            },
                            {
                            "id": 124,
                                "emp_name": "Md. Miron Ali- 383",
                                "emp_id": "383",
                                "department": "Sales and Service",
                                "designation": "Sr.Technican",
                                "type": "Medical Leave",
                                "type_code": "ML",
                                "date_from": "2022-06-23",
                                "date_to": "2022-06-23",
                                "number_of_days": 1.0,
                                "status": "Approved",
                                'first_approve_reject': '',
                                'second_approve_reject': ''
                            }
                        ]
                    }
                ],
                "message": "Success!"
            }
        }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            leave_obj = request.env['hr.leave'].sudo()

            email = kw.get('email')
            access_token = kw.get('access_token')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)
            if employee:
                leaves = []

                emp_objs = request.env['hr.employee'].sudo().search([('parent_id', 'child_of', [employee.id])])
                if emp_objs:
                    leaves_rows = leave_obj.search([('employee_id', 'in', emp_objs.ids)],
                                                   order='request_date_from desc')
                    for rec in leaves_rows:
                        lv_dict = {
                            'id': rec.id,
                            'emp_name': employee[0].name,
                            'emp_id': employee[0].id_card_no,
                            'department': employee[0].department_id.name if employee[0].department_id else None,
                            'designation': employee[0].job_id.name if employee[0].job_id else None,
                            'type': rec.holiday_status_id.name if rec.holiday_status_id else None,
                            'type_code': rec.holiday_status_id.type_code if rec.holiday_status_id else None,
                            'date_from': rec.request_date_from,
                            'date_to': rec.request_date_to,
                            'number_of_days': rec.number_of_days,
                            'status': dict(rec._fields['state'].selection).get(rec.state),
                            'first_approve_reject': rec.first_approve_reject,
                            'second_approve_reject': rec.second_approve_reject
                        }
                        leaves.append(lv_dict)

                data = {
                    'status': 200,
                    'response': [
                        {
                            "leaves": leaves
                        }
                    ],
                    'message': 'Success!'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    # ----------- IOM
    @http.route('/api/v3/iom/create', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_iom_create(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}",
                                     "date":"{{yyyy-mm-dd}}",
                                     "note":"text",
                                     "reason":"text"}

        Returns:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "id": 393,
                        "message": "IOM submitted successfully"
                    }
                ],
                "message": "Success"
            }
        }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            iom_obj = request.env['employee.iom'].sudo()
            email = kw.get('email')
            access_token = kw.get('access_token')

            date1 = kw.get('date')
            note = kw.get('note')
            reason = kw.get('reason')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)
            if employee:
                employee_id = employee[0].id

                if (date1 == "" or note == ""):
                    data = {
                        'status': 402,
                        'response': ['Required Date and Note!'],
                        'message': 'Required Date and Note'
                    }
                else:
                    date_flag = True
                    try:
                        iom_date = datetime.strptime(str(date1), '%Y-%m-%d')
                    except:
                        date_flag = False

                    if date_flag == False:
                        data = {
                            'status': 403,
                            'response': ['Invalid Date!'],
                            'message': 'Invalid Date'
                        }
                    else:
                        dict_vals = {
                            'employee_id': employee_id,
                            'date': iom_date,
                            'note': note,
                            'reason': reason
                        }
                        create_flag = True
                        try:
                            iom_rec = iom_obj.create(dict_vals)
                        except:
                            create_flag = False

                        # ----------------
                        if create_flag == True:
                            data = {
                                'status': 200,
                                'response': [
                                    {
                                        "id": iom_rec.id or None,
                                        "message": "IOM submitted successfully"
                                    }
                                ],
                                'message': 'Success'
                            }
                        else:
                            data = {
                                'status': 404,
                                'response': ['Failed!'],
                                'message': 'Failed'
                            }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/iom/details', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_iom_details(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "leaves": [
                            {
                                "emp_name": "Md. Miron Ali- 383",
                                "emp_id": "383",
                                "department": "Sales and Service",
                                "designation": "Sr.Technican",
                                'date': ...,
                                'note': ....,
                                'reason': ....,
                                'first_approval_status': ...,
                                'second_approval_status': ....,
                                'status': ....
                            }
                        ]
                    }
                ],
                "message": "Success!"
            }
        }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            iom_obj = request.env['employee.iom'].sudo()

            email = kw.get('email')
            access_token = kw.get('access_token')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)
            if employee:
                iom_list = []
                iom_rows = iom_obj.search([('employee_id', '=', employee.id)], order='date desc')
                for rec in iom_rows:
                    dict_data = {
                        'emp_name': employee[0].name,
                        'emp_id': employee[0].id_card_no,
                        'department': employee[0].department_id.name if employee[0].department_id else None,
                        'designation': employee[0].job_id.name if employee[0].job_id else None,
                        'date': rec.date,
                        'note': rec.note,
                        'reason': rec.reason,
                        'first_approval_status': rec.first_approve_reject,
                        'second_approval_status': rec.second_approve_reject,
                        'status': dict(rec._fields['state'].selection).get(rec.state)
                    }
                    iom_list.append(dict_data)

                data = {
                    'status': 200,
                    'response': [
                        {
                            "iom_list": iom_list
                        }
                    ],
                    'message': 'Success!'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/iom/approve_reject', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_iom_approve_reject(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}",
                                     "iom_id":"{{id}}",
                                     "approver":"1/2",
                                     "action_type":"approve/reject"

        Returns:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "id": 393,
                        "message": "IOM approved/rejected successfully"
                    }
                ],
                "message": "Success"
            }
        }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            iom_obj = request.env['employee.iom'].sudo()
            email = kw.get('email')
            access_token = kw.get('access_token')
            try:
                iom_id = kw.get('iom_id')
            except:
                iom_id = 0

            approver = str(kw.get('approver'))
            action_type = kw.get('action_type')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)
            if employee:
                employee_id = employee[0].id
                iom_row = iom_obj.search([('id', '=', iom_id)], limit=1)
                if not iom_row:
                    data = {
                        'status': 402,
                        'response': ['Invalid IOM!'],
                        'message': 'failed'
                    }
                else:
                    if approver not in ['1', '2']:
                        data = {
                            'status': 403,
                            'response': ['Invalid Approver!'],
                            'message': 'failed'
                        }
                    else:
                        if action_type == 'approve':
                            if approver == '1':
                                iom_row.write(
                                    {'first_approve_reject': 'approve', 'first_approve_reject_id': employee_id})
                            elif approver == '2':
                                iom_row.write(
                                    {'second_approve_reject': 'approve', 'second_approve_reject_id': employee_id})
                            # -----------
                            data = {
                                'status': 200,
                                'response': [
                                    {
                                        "id": iom_id or None,
                                        "message": "IOM approved successfully"
                                    }
                                ],
                                'message': 'Success'
                            }
                        elif action_type == 'reject':
                            if approver == '1':
                                iom_row.write(
                                    {'first_approve_reject': 'reject', 'first_approve_reject_id': employee_id})
                            elif approver == '2':
                                iom_row.write(
                                    {'second_approve_reject': 'reject', 'second_approve_reject_id': employee_id})

                            # -----------
                            data = {
                                'status': 200,
                                'response': [
                                    {
                                        "id": iom_id or None,
                                        "message": "IOM rejected successfully"
                                    }
                                ],
                                'message': 'Success'
                            }
                        else:
                            data = {
                                'status': 404,
                                'response': ['Failed! Please check action type'],
                                'message': 'Failed'
                            }
                        # ----------------
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/iom/child_list', type='json', auth="none", methods=['POST'], csrf=False)
    def employee_iom_child_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{employee_email}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "iom_list": [
                            {
                            "id": 123,
                                "emp_name": "Md. Miron Ali- 383",
                                "emp_id": "383",
                                "department": "Sales and Service",
                                "designation": "Sr.Technican",
                                'date': ...,
                                'note': ....,
                                'reason': ....,
                                'first_approval_status': ...,
                                'second_approval_status': ....,
                                'status': ....
                            },

                        ]
                    }
                ],
                "message": "Success!"
            }
        }
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            iom_obj = request.env['employee.iom'].sudo()

            email = kw.get('email')
            access_token = kw.get('access_token')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)
            if employee:
                iom_list = []

                emp_objs = request.env['hr.employee'].sudo().search([('parent_id', 'child_of', [employee.id])])
                if emp_objs:
                    iom_rows = iom_obj.search([('employee_id', 'in', emp_objs.ids)], order='date desc')
                    for rec in iom_rows:
                        dict_data = {
                            'id': rec.id,
                            'emp_name': employee[0].name,
                            'emp_id': employee[0].id_card_no,
                            'department': employee[0].department_id.name if employee[0].department_id else None,
                            'designation': employee[0].job_id.name if employee[0].job_id else None,
                            'date': rec.date,
                            'note': rec.note,
                            'reason': rec.reason,
                            'first_approval_status': rec.first_approve_reject,
                            'second_approval_status': rec.second_approve_reject,
                            'status': dict(rec._fields['state'].selection).get(rec.state)
                        }
                        iom_list.append(dict_data)

                data = {
                    'status': 200,
                    'response': [
                        {
                            "iom_list": iom_list
                        }
                    ],
                    'message': 'Success!'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    # ------------------- Live attendance Integration func
    def action_submit_attendance(self, employee_id, att_time):
        emp_id = employee_id
        att_datetime = att_time  # - timedelta(hours=6)
        device_obj = request.env['attendance.device'].sudo().search(
            [('is_allow_mobile_app', '=', True), ('state', '=', 'confirmed')], limit=1)
        if device_obj:
            device_id = device_obj.id
        else:
            return False

        # --------------
        user_attendance_obj = request.env['user.attendance'].sudo()
        att_device_user_obj = request.env['attendance.device.user'].sudo()
        att_state = request.env['attendance.state'].sudo().search([('code', '=', 255)], limit=1)

        # -------------- check employee
        work_location_id = None
        device_user_id = ''
        emp_obj = request.env['hr.employee'].sudo().search([('id', '=', emp_id)], limit=1)
        if emp_obj:
            device_user_id = emp_obj.device_user_id
            emp_name = emp_obj.name
            work_location_id = emp_obj.work_location_id.id if emp_obj.work_location_id else None
        else:
            return False

        # -------- Attendance device
        device_user_obj = att_device_user_obj.search([('device_id', '=', device_id), ('user_id', '=', device_user_id)],
                                                     limit=1)
        if not device_user_obj:
            device_user_obj = att_device_user_obj.create({
                'name': emp_name,
                'uid': device_user_id,  # device user rec/row unique id
                'user_id': device_user_id,
                'employee_id': emp_id,
                'device_id': device_id,
                'group_id': 0,
                'del_user': False
            })
            att_device_user_id = device_user_obj.id
        else:
            att_device_user_id = device_user_obj.id
            # ---------
            write_val = {}
            is_write = False
            if device_user_obj.name != emp_name:
                write_val['name'] = emp_name
                is_write = True
            device_emp_id = device_user_obj.employee_id.id if device_user_obj.employee_id else None
            if device_emp_id != emp_id:
                write_val['employee_id'] = emp_id
                is_write = True
            if is_write:
                device_user_obj.sudo().write(write_val)

        # ----------- user attendance
        user_attendance_row = user_attendance_obj.search(
            [('timestamp', '=', att_datetime), ('user_id', '=', att_device_user_id)], limit=1)
        if not user_attendance_row:
            vals = {
                'timestamp': att_datetime,
                'user_id': att_device_user_id,
                'status': att_state.code,
                'attendance_state_id': att_state.id,
                'attendance_type': '22',  # Mobile app
                'valid': True,
                'employee_id': emp_id,
                'work_location_id': work_location_id,
                'device_id': device_id,
            }
            user_attendance_obj.sudo().create(vals)
        # ----------------------------

        return True

    @http.route('/api/v3/employee/group', type='json', auth="none", methods=['POST'], csrf=False)
    def get_employee_groups(self, **kw):
        """
        REQUEST EXAMPLE
        {
            "jsonrpc": "2.0", 
            "params": {
                "email": "{{email}}",
                "access_token": "{{access_token}}"
            }
        }
        """
        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()

            email = kw.get('email')
            access_token = kw.get('access_token')

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

            if employee:

                group_recs = [(group.id, group.name) for group in employee.user_id.groups_id]

                data = {
                    'status': 200,
                    'response': group_recs,
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

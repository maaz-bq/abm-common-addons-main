from datetime import datetime, timedelta
import logging
from odoo import http
from odoo.http import request
from _datetime import date

_logger = logging.getLogger(__name__)


class TechnicianController(http.Controller):

    @http.route('/api/v1/technician/login', type='json', auth="none", methods=['POST'], csrf=False)
    def technician_login(self, **kw):
        """
        {"jsonrpc": "2.0",
        "params":{"email":"erp@ogroni.com", "password":"a"}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            email = kw.get('email')
            device_token = kw.get('device_token')
            #password = emp_obj.hash_password(kw.get('password'))
            password = kw.get('password')
            #technician = emp_obj.search(['&', ('work_email', '=', email), ('technician', '=', True)], limit = 1)
            technician = emp_obj.search([('work_email', '=', email)], limit = 1)
            if technician.password == password:
                access_token = emp_obj.get_access_token()
                technician.write({
                    'access_token': access_token,
                    'device_token': device_token,
                    'last_login_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                })

                data = {
                    'status': 200,
                    'response': [
                        {
                            "name": technician.name,
                            "phone": technician.work_phone,
                            "image": technician.image_512,
                            "email": email,
                            "access_token": access_token,
                            "is_technician":technician.technician,
                            "is_crm_user": technician.is_crm_user
                        }
                    ],
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Email or Password does not match'],
                    'message': 'Unauthorized'
                }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v1/technician/check-in', type='json', auth="none", methods=['POST'], csrf=False)
    def technician_check_in(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                     "latitude":"{{latitude}}",
                                     "longitude":"{{longitude}}",
                                     "address":"{{address}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':
            user_obj = request.env['res.users'].sudo()
            tech_obj = request.env['hr.employee'].sudo()
            tech_loc_obj = request.env['technician.location'].sudo()
            latitude = kw.get('latitude')
            longitude = kw.get('longitude')
            address = kw.get('address')
            email = kw.get('email')
            access_token = kw.get('access_token')
            date = datetime.now().strftime('%Y-%m-%d')
            time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            technician = tech_obj.search([('work_email', '=', email)], limit = 1) #, ('technician', '=', True)
            mobile_admin = user_obj.search([('login', '=', 'mobile@ogroni.com')], limit = 1)
            mobile_admin_id = ''
            if mobile_admin:
                mobile_admin_id = mobile_admin.id
                
            if technician.access_token == access_token:
                if latitude and longitude and address:
                    active_location = tech_loc_obj.search([('technician_id', '=', technician.id), ('date', '=', date)], limit = 1)
                    if active_location:
                        data = {
                            'status': 401,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token
                                }
                            ],
                            'message': ['Already checked in today [{0}]'.format(date)],
                        }
                    else:
                        tech_location = {
                            'in_latitude': latitude,
                            'in_longitude': longitude,
                            'in_address': address,
                            'in_time': time,
                            'status': True,
                            'date': date,
                            'create_uid': mobile_admin_id,
                            'write_uid': mobile_admin_id
                        }
                        technician.write({
                            'location_ids': [(0, 0, tech_location)],
                            'last_login_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                            'latitude': latitude,
                            'longitude': longitude,
                            'write_uid': mobile_admin.id,
                        })

                        data = {
                            'status': 200,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token
                                }
                            ],
                            'message': 'Success!'
                        }
                else:
                    data = {
                        'status': 400,
                        'response': "Bad Request. Any of 'latitude/longitude/address' parameter is missing."
                    }
            else:
                data = {
                    'status': 401,
                    'response': ['Email or Password does not match'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v1/technician/check-out', type='json', auth="none", methods=['POST'], csrf=False)
    def technician_check_out(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                     "latitude":"{{latitude}}",
                                     "longitude":"{{longitude}}",
                                     "address":"{{address}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            [type]: [description]
        """
        
        if request.httprequest.method == 'POST':
            user_obj = request.env['res.users'].sudo()
            tech_obj = request.env['hr.employee'].sudo()
            tech_loc_obj = request.env['technician.location'].sudo()
            latitude = kw.get('latitude')
            longitude = kw.get('longitude')
            address = kw.get('address')
            email = kw.get('email')
            access_token = kw.get('access_token')
            date = datetime.now().strftime('%Y-%m-%d')
            time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            technician = tech_obj.search([('work_email', '=', email)], limit = 1) #, ('technician', '=', True)
            mobile_admin = user_obj.search([('login', '=', 'mobile@ogroni.com')], limit = 1)
            mobile_admin_id = ''
            if mobile_admin:
                mobile_admin_id = mobile_admin.id
                
            if technician.access_token == access_token:
                if latitude and longitude and address:
                    active_location = tech_loc_obj.search([('technician_id', '=', technician.id), ('date', '=', date), ('status', '=', True)], limit = 1)
                    if not active_location:
                        data = {
                            'status': 401,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token
                                }
                            ],
                            'message': ['Required checked in today [{0}]'.format(date)],
                        }
                    else:
                        tech_location = {
                            'out_latitude': latitude,
                            'out_longitude': longitude,
                            'out_address': address,
                            'out_time': time,
                            'write_uid': mobile_admin_id,
                            'status': False,
                        }
                        active_location.write(tech_location)
                        technician.write({'latitude': None, 'longitude': None})

                        data = {
                            'status': 200,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token
                                }
                            ],
                            'message': 'Success!'
                        }
                else:
                    data = {
                        'status': 400,
                        'response': "Bad Request. Any of 'latitude/longitude/address' parameter is missing."
                    }
            else:
                data = {
                    'status': 401,
                    'response': ['Email or Password does not match'],
                    'message': 'Unauthorized'
                }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data
    
    @http.route('/api/v1/technician/attendance_list', type='json', auth="none", methods=['POST'], csrf=False)
    def technician_attendance_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':
            tech_obj = request.env['hr.employee'].sudo()
            tech_loc_obj = request.env['technician.location'].sudo()
            email = kw.get('email')
            access_token = kw.get('access_token')
            date = datetime.now().strftime('%Y-%m-%d')
            time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            technician = tech_obj.search([('work_email', '=', email)], limit = 1)#, ('technician', '=', True)
            if technician.access_token == access_token:
                att_rows = tech_loc_obj.search([('technician_id', '=', technician.id)], order = 'date desc')
                attendances = []
                for row in att_rows:                
                    att_dict = {
                        'date': row.date,
                        'in_time': row.in_time,
                        'in_address': row.in_address,
                        'out_time': row.out_time,
                        'out_address': row.out_address                            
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
                    'response': ['Email or Password does not match'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data
    
    @http.route('/api/v1/technician/location-track', type='json', auth="none", methods=['POST'], csrf=False)
    def technician_check_location_track(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                     "latitude":"{{latitude}}",
                                     "longitude":"{{longitude}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':
            tech_obj = request.env['hr.employee'].sudo()
            tech_loc_obj = request.env['technician.location'].sudo()
            latitude = kw.get('latitude')
            longitude = kw.get('longitude')
            date = datetime.now().strftime('%Y-%m-%d')
            email = kw.get('email')
            access_token = kw.get('access_token')
            
            technician = tech_obj.search([('work_email', '=', email)], limit = 1) #, ('technician', '=', True)
            if technician.access_token == access_token:
                if latitude and longitude:
                    active_location = tech_loc_obj.search(
                        [('technician_id', '=', technician.id), ('date', '=', date), ('status', '=', True)])
                    if not active_location:
                        data = {
                            'status': 401,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token
                                }
                            ],
                            'message': ['Required checked in today [{0}]'.format(date)],
                        }
                    else:
                        technician.write({
                            'latitude': latitude,
                            'longitude': longitude,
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
                        'response': "Bad Request. Any of 'latitude/longitude' parameter is missing."
                    }
            else:
                data = {
                    'status': 401,
                    'response': ['Email or Password does not match'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v1/technician/so/list', type='json', auth="none", methods=['POST'], csrf=False)
    def technician_so_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':
            tech_obj = request.env['hr.employee'].sudo()
            so_obj = request.env['sale.order'].sudo()
            email = kw.get('email')
            access_token = kw.get('access_token')

            technician = tech_obj.search([('work_email', '=', email), ('technician', '=', True)], limit = 1)

            if technician.access_token == access_token:
                so = so_obj.search([('technician_name', '=', technician.id)])
                orders = []
                for order in so:
                    rec = {}
                    partner = order.partner_id
                    rec['so_id'] = order.id
                    rec['order_no'] = order.name
                    rec['customer_name'] = partner.name
                    rec['customer_mobile'] = partner.mobile
                    rec['mobile'] = order.partner_mobile
                    rec['order_date'] = order.date_order
                    rec['warranty_expiry_date'] = order.warranty_expiry_date
                    rec['payment_type'] = order.payment_type
                    rec['gdl_zone'] = order.gdl_zone.name
                    rec['reference_no'] = order.reference_ss.name if order.reference_ss else None
                    rec['service_products'] = {'product_name': prod_rec.name for prod_rec in
                                               order.service_products.product}
                    rec['product_problem1'] = {'problem_name': 'Motor Malfunction', 'active': order.product_problem1}
                    rec['product_problem2'] = {'problem_name': 'Machine Makes Noise', 'active': order.product_problem2}
                    rec['product_problem3'] = {'problem_name': 'PP Got Dark/Black', 'active': order.product_problem3}
                    rec['product_problem4'] = {'problem_name': 'Water Clogged', 'active': order.product_problem4}
                    rec['product_problem5'] = {'problem_name': 'Water Leak', 'active': order.product_problem5}
                    rec['product_problem6'] = {'problem_name': 'Tasteless Water', 'active': order.product_problem6}
                    rec['product_problem7'] = {'problem_name': 'Dirty Water', 'active': order.product_problem7}
                    rec['product_problem8'] = {'problem_name': 'Low Water Pressure', 'active': order.product_problem8}
                    rec['product_problem9'] = {'problem_name': 'Bad Smelling Water', 'active': order.product_problem9}
                    rec['product_problem10'] = {'problem_name': 'Filter Needs to be Change', 'active': order.product_problem10}
                    rec['product_problem11'] = {'problem_name': 'Circuit Problem', 'active': order.product_problem11}
                    rec['product_problem12'] = {'problem_name': 'Low Tank Pressure', 'active': order.product_problem12}
                    rec['product_problem13'] = {'problem_name': 'Excess Wastage Water', 'active': order.product_problem13}
                    rec['product_problem14'] = {'problem_name': 'Address Changing', 'active': order.product_problem14}
                    rec['order_status'] = order.state
                    rec['amount_untaxed'] = order.amount_untaxed
                    rec['amount_tax'] = order.amount_tax
                    rec['amount_total'] = order.amount_total

                    rec['address'] = ''
                    if partner.street:
                        rec['address'] += partner.street
                    if partner.street2:
                        rec['address'] += ", " + partner.street2
                    if partner.city:
                        rec['address'] += ", " + partner.city
                    if partner.state_id:
                        rec['address'] += ", " + partner.state_id.name
                    if partner.zip:
                        rec['address'] += ", " + partner.zip
                    if partner.country_id:
                        rec['address'] += ", " + partner.country_id.name

                    orders.append(rec)

                data = {
                    'status': 200,
                    'response': [
                        {
                            "orders": orders,
                            "access_token": access_token
                        }
                    ],
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Email does not match'],
                    'message': 'Unauthorized'
                }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v1/technician/so/details', type='json', auth="none", methods=['POST'], csrf=False)
    def technician_so_details(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                     "access_token":"{{access_token}}",
                                     "so_id:":...}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':
            tech_obj = request.env['hr.employee'].sudo()
            service_obj = request.env['sale.order'].sudo()
            tech_loc_obj = request.env['technician.service.order.location'].sudo()
            email = kw.get('email')            
            so_id = kw.get('so_id')
            access_token = kw.get('access_token')
            date = datetime.now().strftime('%Y-%m-%d')            
            technician = tech_obj.search([('work_email', '=', email), ('technician', '=', True)], limit = 1)
            
            if technician.access_token == access_token:
                so = service_obj.search([('technician_name', '=', technician.id), ('id', '=', so_id)], limit = 1)
                service_running = False
                ss_obj = tech_loc_obj.search([('technician_id', '=', technician.id), ('date', '=', date), ('so_order_id', '=', so_id), ('status', '=', True)], order = 'id desc', limit = 1)
                if ss_obj:
                    service_running = True
                    
                orders = []
                for order in so:
                    rec = {}
                    partner = order.partner_id
                    rec['order_no'] = order.name
                    rec['customer_name'] = partner.name
                    rec['customer_mobile'] = partner.mobile
                    rec['mobile'] = order.partner_mobile
                    rec['order_date'] = order.date_order
                    rec['warranty_expiry_date'] = order.warranty_expiry_date
                    rec['payment_type'] = order.payment_type
                    rec['gdl_zone'] = order.gdl_zone.name
                    rec['reference_no'] = order.reference_ss.name
                    rec['order_status'] = order.state
                    rec['amount_untaxed'] = order.amount_untaxed
                    rec['amount_tax'] = order.amount_tax
                    rec['amount_total'] = order.amount_total
                    rec['service_running'] = service_running
                    
                    rec['address'] = ''
                    if partner.street:
                        rec['address'] += partner.street
                    if partner.street2:
                        rec['address'] += ", " + partner.street2
                    if partner.city:
                        rec['address'] += ", " + partner.city
                    if partner.state_id:
                        rec['address'] += ", " + partner.state_id.name
                    if partner.zip:
                        rec['address'] += ", " + partner.zip
                    if partner.country_id:
                        rec['address'] += ", " + partner.country_id.name

                    rec['order_line'] = []
                    for line in order.order_line:
                        oline = {}
                        oline['product_name'] = line.product_id.name
                        oline['name'] = line.name
                        oline['price_unit'] = line.price_unit
                        oline['quantity'] = line.product_uom_qty
                        oline['price_subtotal'] = line.price_subtotal
                        oline['price_total'] = line.price_total
                        oline['price_total'] = line.price_total
                        rec['order_line'].append(oline)

                    orders.append(rec)

                data = {
                    'status': 200,
                    'response': [
                        {
                            "orders": orders,
                            "access_token": access_token
                        }
                    ],
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Email does not match'],
                    'message': 'Unauthorized'
                }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v1/technician/so/start', type='json', auth="none", methods=['POST'], csrf=False)
    def technician_service_order_start(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                     "so_id":"{{service_order_id}}",
                                     "address":"{{address}}",
                                     "ss_no":"{{service_schedule_no}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':
            user_obj = request.env['res.users'].sudo()
            tech_obj = request.env['hr.employee'].sudo()
            tech_loc_obj = request.env['technician.service.order.location'].sudo()
            service_obj = request.env['service.schedule'].sudo()
            
            so_id = kw.get('so_id')
            ss_no = kw.get('ss_no')
            # so_latitude = kw.get('latitude')
            # so_longitude = kw.get('longitude')
            so_address = kw.get('address')
            email = kw.get('email')
            access_token = kw.get('access_token')
            date = datetime.now().strftime('%Y-%m-%d')
            #time = (datetime.now() - timedelta(hours=6)).strftime('%Y-%m-%d %H:%M:%S')
            time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            dt_time = datetime.now()
            dt_time_str = datetime.now() + timedelta(hours=6)

            technician = tech_obj.search([('work_email', '=', email), ('technician', '=', True)], limit = 1)
            mobile_admin = user_obj.search([('login', '=', 'mobile@ogroni.com')], limit = 1)
            mobile_admin_id = ''
            if mobile_admin:
                mobile_admin_id = mobile_admin.id
                
            if technician.access_token == access_token:
                if so_id and so_address:
                    so = tech_loc_obj.search(
                        [('technician_id', '=', technician.id), ('date', '=', date), ('so_order_id', '=', so_id)], limit = 1)
                    if so:
                        data = {
                            'status': 401,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token
                                }
                            ],
                            'message': 'Technician is already on the way for service on [{0}]'.format(date),
                        }
                    else:
                        tech_location = {
                            'so_order_id': so_id,
                            # 'so_start_latitude': so_latitude,
                            # 'so_start_longitude': so_longitude,
                            'so_start_address': so_address,
                            'so_start_time': dt_time_str,
                            'status': True,
                            'date': date,
                            'create_uid': mobile_admin_id,
                            'write_uid': mobile_admin_id
                        }
                        technician.write({
                            'so_location_ids': [(0, 0, tech_location)],
                            # 'so_latitude': so_latitude,
                            # 'so_longitude': so_longitude,
                            'write_uid': mobile_admin_id
                        })
                        
                        #-------------
                        service_rec = service_obj.search([('name', '=', ss_no)], limit=1)
                        if service_rec:
                            service_rec.write({'start_dtime':dt_time})
                        #-----------
                        
                        data = {
                            'status': 200,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token
                                }
                            ],
                            'message': 'Technician is on the way for service.'
                        }
                else:
                    data = {
                        'status': 400,
                        'response': "Bad Request. Any of 'so_id/address' parameter is missing."
                    }
            else:
                data = {
                    'status': 401,
                    'response': ['Email or Password does not match'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v1/technician/so/end', type='json', auth="none", methods=['POST'], csrf=False)
    def technician_service_order_end(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                     "so_id":"{{service_order_id}}",
                                     "ss_no":"{{service_schedule_no}}",
                                     "address":"{{address}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            [type]: [description]
        """
        
        if request.httprequest.method == 'POST':
            user_obj = request.env['res.users'].sudo()
            tech_obj = request.env['hr.employee'].sudo()
            tech_loc_obj = request.env['technician.service.order.location'].sudo()
            service_obj = request.env['service.schedule'].sudo()
            so_id = kw.get('so_id')
            ss_no = kw.get('ss_no')
            
            # so_latitude = kw.get('latitude')
            # so_longitude = kw.get('longitude')
            so_address = kw.get('address')
            email = kw.get('email')
            access_token = kw.get('access_token')
            date = datetime.now().strftime('%Y-%m-%d')
            #time = (datetime.now() - timedelta(hours=6)).strftime('%Y-%m-%d %H:%M:%S')
            time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            dt_time = datetime.now()
            dt_time_str = datetime.now() + timedelta(hours=6)

            technician = tech_obj.search(['&', ('work_email', '=', email), ('technician', '=', True)], limit = 1)
            mobile_admin = user_obj.search([('login', '=', 'mobile@ogroni.com')], limit = 1)
            mobile_admin_id = ''
            if mobile_admin:
                mobile_admin_id = mobile_admin.id
                
            if technician.access_token == access_token:
                if so_id and so_address:
                    so = tech_loc_obj.search([('technician_id', '=', technician.id), ('date', '=', date), ('so_order_id', '=', so_id),('status', '=', True)], limit = 1)
                    if not so:
                        data = {
                            'status': 401,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token
                                }
                            ],
                            'message': 'Technician already provided the service today [{0}]'.format(date),
                        }
                    else:
                        tech_location = {
                            # 'so_end_latitude': so_latitude,
                            # 'so_end_longitude': so_longitude,
                            'so_end_address': so_address,
                            'so_end_time': dt_time_str,
                            'write_uid': mobile_admin_id,
                            'status': False,
                        }
                        so.write(tech_location)
                        # technician.write({'latitude': None, 'longitude': None})
                        
                        #-------------
                        service_rec = service_obj.search([('name', '=', ss_no)], limit=1)
                        if service_rec:
                            service_rec.write({'end_dtime':dt_time})
                        #-----------
                        
                        data = {
                            'status': 200,
                            'response': [
                                {
                                    "email": email,
                                    "access_token": access_token
                                }
                            ],
                            'message': 'Service is successfully done!'
                        }
                else:
                    data = {
                        'status': 400,
                        'response': "Bad Request. Any of 'so_id/address' parameter is missing."
                    }
            else:
                data = {
                    'status': 401,
                    'response': ['Email or Password does not match'],
                    'message': 'Unauthorized'
                }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data
    
    
    @http.route('/api/v1/technician/lead/create', type='json', auth="public", methods=['POST'], csrf=False)
    def technician_create_lead(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                              "customer_name":"{{customer_name}}",
                                              "customer_mobile_no":"{{customer_mobile_no}}",
                                              "customer_email":"{{customer_email}}",
                                              "lead_name":"{{lead_name}}",
                                              "address":"{{address}}",
                                              "planned_revenue": 100,
                                              "probability":60,
                                              "date_deadline":"2022-05-30",
                                              "priority":"0",
                                              "access_token":"{{access_token}}"}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':
            user_obj = request.env['res.users'].sudo()
            partner_obj = request.env['res.partner'].sudo()
            tech_obj = request.env['hr.employee'].sudo()
            crm_obj = request.env['crm.lead'].sudo()

            email = kw.get('email')
            access_token = kw.get('access_token')
            lead_name = kw.get('lead_name')
            customer_name = kw.get('customer_name')
            customer_mobile_no = kw.get('customer_mobile_no')
            customer_email = kw.get('customer_email')
            address = kw.get('address')
            planned_revenue = kw.get('planned_revenue') or 0
            probability = kw.get('probability') or 0
            date_deadline = kw.get('date_deadline') or None
            priority = kw.get('priority') or "0"
            
            try:
                planned_revenue = int(planned_revenue)
            except:
                planned_revenue = 0
                
            try:
                probability = int(probability)
            except:
                probability = 0
                
            try:
                date_deadline = datetime.strptime(str(date_deadline),"%Y-%m-%d")
            except:
                date_deadline = None
            
            emp_obj = tech_obj.search([('work_email', '=', email), ('is_crm_user', '=', True)], limit = 1)
            mobile_admin = user_obj.search([('login', '=', 'mobile@ogroni.com')], limit = 1)
            mobile_admin_id = ''
            if mobile_admin:
                mobile_admin_id = mobile_admin.id
                #print("----mobile_admin_id-------",mobile_admin_id)
            if emp_obj.access_token == access_token:
                crm_employee_id = emp_obj.id
                cust_obj = partner_obj.search([('mobile', '=', customer_mobile_no)], limit = 1)
                if not cust_obj:
                    # customer_cr = "INSERT INTO res_partner (name, display_name, active, type, mobile, mobile_customer, mobile_customer_type, is_company, customer_rank, country_id,email) " \
                    #               "VALUES ('{0}', '{1}', '{2}', '{3}', '{4}', '{5}', '{6}', '{7}', '{8}', '{9}','{10}')"
                    #               .format(
                    #     customer_name, customer_name, True, 'contact', customer_mobile_no, True, 'retail', False, 1, 19,
                    #     customer_email)
                    #
                    # request.env.cr.execute(customer_cr)
                    
                    vals = {
                        'name':customer_name,
                        'display_name':customer_name,
                        'active':True,
                        'type':'contact',
                        'mobile':customer_mobile_no,
                        'mobile_customer':True,
                        'mobile_customer_type':'retail',
                        'is_company':True,
                        'customer_rank':1,
                        'country_id':19,
                        'email': customer_email,
                        'street': address,
                        'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'registration_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'lang': "en_US",
                        #'tz': "Asia/Dhaka",
                        'message_bounce': 0,
                        'invoice_warn': 'no-message',
                        'supplier_rank': 0,
                        'sale_warn': 'no-message',
                        'picking_warn': 'no-message',
                        'purchase_warn': 'no-message',
                        'color': 0,
                        #'partner_share': True,
                        'active': True
                        #'create_uid': mobile_admin_id,
                        #'write_uid': mobile_admin_id,
                        #'create_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        #'write_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    }
                    #partner_obj.write(vals)
                    
                    cust_obj = partner_obj.create(vals)
                    
                if cust_obj:
                    date = datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    type = 'opportunity'
                    cuid = mobile_admin_id
                    #print("----cuid-------",cuid)
                    
                    cr_vals = {
                        'type': type,
                        'name': lead_name,
                        'partner_id': cust_obj[0].id,
                        'email_from': customer_email,
                        'phone':customer_mobile_no,                        
                        'contact_name': cust_obj[0].name,
                        'planned_revenue':planned_revenue,
                        'probability':probability,
                        'date_deadline':date_deadline,    
                        'priority':priority,                    
                        'active': True,                      
                        'create_uid': cuid or None,
                        'write_uid': cuid or None,
                        'representative_id': crm_employee_id
                        #'create_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        #'write_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    }
                    crm_obj.create(cr_vals)
                    
                    data = {
                        'status': 200,
                        'response': [
                            {
                                "email": email,
                                "customer_name": cust_obj[0].name,
                                "lead_name": lead_name,
                                "message": "Lead created successfully",
                                "access_token": access_token
                            }
                        ],
                        'message': 'Success'
                    }
                else:
                    data = {
                        'status': 402,
                        'response': ['Customer creation error!'],
                        'message': 'Failed!'
                    }
            else:
                data = {
                    'status': 401,
                    'response': ['Email does not match'],
                    'message': 'Unauthorized'
                }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data
    
    @http.route('/api/v1/technician/lead/list', type='json', auth="none", methods=['POST'], csrf=False)
    def technician_lead_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':
            tech_obj = request.env['hr.employee'].sudo()
            crm_obj = request.env['crm.lead'].sudo()
            
            email = kw.get('email')
            access_token = kw.get('access_token')
            
            emp_obj = tech_obj.search([('work_email', '=', email), ('is_crm_user', '=', True)], limit = 1)
            
            if emp_obj.access_token == access_token:
                crm_leads = []
                lead_rows = crm_obj.search([('representative_id', '=', emp_obj.id),('active', '=', True)], order = 'id desc')
                for rec in lead_rows:
                    lead_vals = {
                        'type': rec.type,
                        'name': rec.name,
                        'partner_id': rec.partner_id.id if rec.partner_id else None,
                        'email_from': rec.email_from,
                        'phone':rec.phone,                        
                        'contact_name': rec.contact_name,
                        'planned_revenue': rec.planned_revenue,
                        'probability': rec.probability,
                        'date_deadline': rec.date_deadline,                        
                        'priority': rec.priority,
                        'stage': rec.stage_id.name if rec.stage_id else None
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
                    'response': ['Email does not match'],
                    'message': 'Unauthorized'
                }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v2/shop_list', type='json', auth="none", methods=['POST'], csrf=False)
    def get_shop_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{technician_email}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            [type]: [description]
        """
        
        if request.httprequest.method == 'POST':
            tech_obj = request.env['hr.employee'].sudo()
            
            email = kw.get('email')
            access_token = kw.get('access_token')
            
            emp_obj = tech_obj.search([('work_email', '=', email)], limit = 1)  #, ('is_crm_user', '=', True)
            
            if emp_obj.access_token == access_token:
                location_rows = request.env['stock.location'].sudo().search([('usage', '=', 'internal'),('state', '=', 'done')], order='name')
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
                    'response': ['Unauthorized'], 
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405, 
                'response': ['Method Not Allowed'], 
                'message': 'Method Not Allowed'
                }        
        return data
    
    
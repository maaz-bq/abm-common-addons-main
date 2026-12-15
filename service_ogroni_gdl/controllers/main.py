import datetime
import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class Customer(http.Controller):

    @http.route('/api/v1/customer/create', type='json', auth="none", methods=['POST'], csrf=False)
    def customer_create(self, **kw):
        """
                
        {"jsonrpc": "2.0", "params":{"name": "testmob5",  "mobile":"01817535299", "password":"123456", "email":"abc@gmail.com", "otp": "123456"}}

        Returns:
            id: customer_id
        """

        if request.httprequest.method == 'POST':

            if kw.get('mobile') and kw.get('password'):

                partner_obj = request.env['res.partner'].sudo()
                customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit=1)

                otp_obj = request.env['customer.otp'].sudo()                
                customer_otp = otp_obj.search([('name', '=', kw.get('mobile'))], limit=1)
                
                if customer:
                    data = {
                        'status': 400,
                        'response': [
                            {
                                'id': customer.id
                            }
                        ],
                        'message': 'Customer already exists'
                    }
                elif customer_otp.otp != kw.get('otp'):
                    data = {
                        'status': 401,
                        'response': ['OTP does not match'],
                        'message': 'OTP does not match'
                    }
                else:
                    #password = partner_obj.hash_password(kw.get('password'))
                    password = kw.get('password')
                    
                    pricelist_id = ''
                    pricelist_obj = request.env['product.pricelist'].sudo().search([('name', '=', 'Default Pricelist- BDT')], limit=1)
                    if pricelist_obj:
                        pricelist_id = pricelist_obj.id
                    
                    country_id = 19
                    country = request.env['res.country'].sudo().search([('code', '=', 'BD')], limit=1)
                    if country:
                        country_id = country[0].id
                        
                    customer_create_query = "INSERT INTO res_partner (name, display_name, active, type, mobile, password, mobile_customer, mobile_customer_type, is_company, customer_rank, country_id, is_from_mobile) VALUES ('{0}', '{1}', '{2}', '{3}', '{4}', '{5}', '{6}', '{7}', '{8}', '{9}', '{10}', '{11}')".format(
                         kw.get('name', None), kw.get('name', None), True, 'contact', kw.get('mobile'), password, True, kw.get('customer_type', 'retail'), False, 1, country_id, True)
                    request.env.cr.execute(customer_create_query)
                    
                    # new_customer = partner_obj.sudo().create({
                    #         'name':kw.get('name', None),
                    #         'display_name':kw.get('name', None),
                    #         'active':True,
                    #         'type':'contact',
                    #         'mobile':kw.get('mobile'),
                    #         'password': password,                            
                    #         'mobile_customer': True,
                    #         'mobile_customer_type': kw.get('customer_type', 'retail'),
                    #         'is_company': False,
                    #         'customer_rank': 1,
                    #         'country_id': country_id               
                    #         })
                    
                    new_customer_id = ''
                    new_customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit=1)
                    if new_customer:
                        new_customer_id = new_customer.id
                        
                    mobile_admin_id = ''
                    mobile_admin = partner_obj.search([('email', '=', 'mobile@ogroni.com')])
                    if mobile_admin:
                        mobile_admin_id = mobile_admin.id
                        
                    vals = {
                        'lang': "en_US",
                        'tz': "Asia/Dhaka",
                        'email': kw.get('email'),
                        # 'street': kw.get('address', None),
                        # 'city': kw.get('area', None),
                        # 'division': kw.get('division', None),
                        # 'district': kw.get('district', None),
                        # 'gdl_zone': kw.get('zone', None),
                        # 'assigned_kam': kw.get('assigned_kam', None),
                        'commercial_partner_id': new_customer_id,
                        'create_date': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'greeting_sms': False,
                        'color': 0,
                        'partner_share': True,
                        'create_uid': mobile_admin_id,
                        'write_uid': mobile_admin_id,
                        'message_bounce': 0,
                        'invoice_warn': 'no-message',
                        'supplier_rank': 0,
                        'sale_warn': 'no-message',
                        'picking_warn': 'no-message',
                        'purchase_warn': 'no-message',
                        'property_product_pricelist': pricelist_id
                    }
                    
                    new_customer.write(vals)
                    
                    data = {
                        'status': 200,
                        'response': [
                            {
                                'id': new_customer_id
                            }
                        ],
                        'message': 'Success'
                    }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v1/customer/update', type='json', auth="none", methods=['POST'], csrf=False)
    def customer_update(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"a6d8535f-eacc-4347-8999-cafd91d447d0", "name": "billal og office", "email":"billal.og@gmail.com", "address1":"sector 6", "address2":"Uttara", "post_code": "1234",  "city": "False","division": "False", "district": "False","gdl_zone": "False", "assigned_kam": "False", "customer_type": "retail", "profile_image": Image}}
        
        """
        
        if request.httprequest.method == 'POST':
            partner_obj = request.env['res.partner'].sudo()
            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)
            if customer and customer.customer_access_token == kw.get('access_token'):
                vals = dict()
                if 'name' in kw:
                    vals['name'] = kw.get('name')
                    vals['display_name'] = kw.get('name')
                if 'email' in kw:
                    vals['email'] = kw.get('email')
                if 'address1' in kw:
                    vals['street'] = kw.get('address1')
                if 'address2' in kw:
                    vals['street2'] = kw.get('address2')
                if 'post_code' in kw:
                    vals['zip'] = kw.get('post_code')
                if 'city' in kw:
                    vals['city'] = kw.get('city')
                if 'division' in kw:
                    vals['division'] = kw.get('division')
                if 'district' in kw:
                    vals['district'] = kw.get('district')
                if 'gdl_zone' in kw:
                    vals['gdl_zone'] = kw.get('gdl_zone')
                if 'assigned_kam' in kw:
                    vals['assigned_kam'] = kw.get('assigned_kam')
                if 'customer_type' in kw:
                    vals['mobile_customer_type'] = kw.get('customer_type')
                if 'profile_image' in kw:
                    vals['image_1920'] = kw.get('profile_image')

                customer.write(vals)

                data = {
                    'status': 200,
                    'response': [
                        {
                            "id": customer.id
                        }
                    ],
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 404,
                    'response': ['Not Found'],
                    'message': 'Customer does not exists'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v1/customer/login', type='json', auth="none", methods=['POST'], csrf=False)
    def customer_login(self, **kw):
        """
        http://127.0.0.1:8069/api/v1/customer/login        
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "password":"123456"}}
        
        Returns:
            {
                "jsonrpc": "2.0",
                "id": null,
                "result": {
                    "status": 200,
                    "response": [
                        {
                            "id": 6369,
                            "access_token": "0498d1a9-ec6f-447d-be5a-d990609bbc68"
                        }
                    ],
                    "message": "Success"
                }
            }
        """

        if request.httprequest.method == 'POST':
            partner_obj = request.env['res.partner'].sudo()

            mobile = kw.get('mobile')
            #password = partner_obj.hash_password(kw.get('password'))
            password = kw.get('password')

            customer = partner_obj.search(['&', ('mobile', '=', mobile), ('mobile_customer', '=', True)], limit=1)

            if customer.password == password:

                customer_access_token = partner_obj.get_customer_access_token()

                customer.write({
                    'customer_access_token': customer_access_token,
                    'last_login_time': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                })

                if not customer.greeting_sms:
                    sms_obj = request.env['customer.otp'].sudo()
                    cus_sms = "Welcome to the world of Water Solution! Please accept heartiest wishes from the Service and Maintenance team of Green Dot Limited"
                    con_sms = "A new customer - {0} with the mobile no. {1} has been registered through the app.".format(customer.name, customer.mobile)
                    cus_mobile = [customer.mobile]
                    con_mobile = [val.mobile for val in
                                  request.env['sms.recipient'].sudo().search([('status', '=', 'True')])]

                    cus_resp = sms_obj.send_custom_sms(cus_mobile, cus_sms)
                    con_resp = sms_obj.send_custom_sms(con_mobile, con_sms)

                    if cus_resp and con_resp:
                        customer.write({
                            'greeting_sms': True,
                            'registration_time': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                            'last_login_time': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        })

                data = {
                    'status': 200,
                    'response': [
                        {
                            "id": customer.id,
                            "access_token": customer_access_token,
                            "name":customer.name or None,
                            "email":customer.email or None,
                            "image":customer.image_1920 or None
                        }
                    ],
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 401,
                    'response': ['Mobile or Password does not match'],
                    'message': 'Unauthorized'
                }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v1/customer/reset_password', type='json', auth="none", methods=['POST'], csrf=False) #auth="user"
    def reset_password(self, **kw):
        """
        http://127.0.0.1:8069/api/v1/customer/reset_password
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "old_password":"123456", "new_password":"654321", "access_token":"12a89420-ef73-4ec9-97a7-58474592af8d"}}
        
        Returns:
        ----------
        {
            "jsonrpc": "2.0",
            "id": null,
            "result": {
                "status": 200,
                "response": [
                    {
                        "id": 6369
                    }
                ],
                "message": "Success"
            }
        }
        """

        if request.httprequest.method == 'POST':

            partner_obj = request.env['res.partner'].sudo()

            #old_password = partner_obj.hash_password(kw.get('old_password'))
            old_password = kw.get('old_password')
            
            customer = partner_obj.search(['&', '&', ('mobile', '=', kw.get('mobile')), ('password', '=', old_password),('mobile_customer', '=', True)], limit=1)

            if customer and customer.customer_access_token == kw.get('access_token'):
                #new_password = partner_obj.hash_password(kw.get('new_password'))
                new_password = kw.get('new_password')
                
                vals = {
                    'password': new_password
                }

                customer.write(vals)

                data = {
                    'status': 200,
                    'response': [{"id": customer.id}],
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 404,
                    'response': ['Not Found'],
                    'message': 'Customer does not exists'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v1/customer/forget_password', type='json', auth="none", methods=['POST'], csrf=False) #auth="user"
    def forget_password(self, **kw):
        """
        http://127.0.0.1:8069/api/v1/customer/forget_password
        
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "otp":"1111", "new_password":"111111"}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':

            partner_obj = request.env['res.partner'].sudo()
            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit=1)

            #new_password = partner_obj.hash_password(kw.get('new_password'))
            new_password = kw.get('new_password')
            
            if customer:
                otp_obj = request.env['customer.otp'].sudo()

                customer_otp = otp_obj.search([('name', '=', kw.get('mobile'))], limit=1)

                if customer_otp.otp != kw.get('otp'):
                    data = {
                        'status': 401,
                        'response': ['OTP does not match'],
                        'message': 'OTP does not match'
                    }
                else:
                    vals = {
                        'password': new_password
                    }

                    customer.write(vals)

                    data = {
                        'status': 200,
                        'response': [
                            {
                                'id': customer.id
                            }
                        ],
                        'message': 'Success'
                    }
            else:
                data = {
                    'status': 404,
                    'response': ['Not Found'],
                    'message': 'Customer does not exists'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data
    
    @http.route('/api/v1/customer_info', type='json', auth="none", methods=['POST'], csrf=False)
    def customer_info(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"a6d8535f-eacc-4347-8999-cafd91d447d0"}}
        """        
        if request.httprequest.method == 'POST':
            customer_rec = request.env['res.partner'].sudo().search([('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)
            if customer_rec and customer_rec.customer_access_token == kw.get('access_token'):
                customer = []
                vals = {
                    'id': customer_rec.id,
                    'name': customer_rec.name if customer_rec.name else None,
                    'mobile': customer_rec.mobile if customer_rec.mobile else None,
                    'email': customer_rec.email if customer_rec.email else None,
                    'address1': str(customer_rec.street) if customer_rec.street else None,
                    'address2': str(customer_rec.street2) if customer_rec.street2 else None,
                    'post_code': str(customer_rec.zip) if customer_rec.zip else None,
                    'city': str(customer_rec.city) if customer_rec.city else None,
                    'division': str(customer_rec.division) if customer_rec.division else None,
                    'district': str(customer_rec.district) if customer_rec.district else None,
                    'gdl_zone': str(customer_rec.gdl_zone) if customer_rec.gdl_zone else None,
                    'assigned_kam': str(customer_rec.assigned_kam) if customer_rec.assigned_kam else None,
                    'customer_type': str(customer_rec.mobile_customer_type) if customer_rec.mobile_customer_type else None,
                    'sales_person': customer_rec.user_id.name if customer_rec.user_id else None,
                    'profile_image': customer_rec.image_1920 if customer_rec.image_1920 else None
                }
                customer.append(vals)

                data = {
                    'status': 200,
                    'response': customer,
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 404,
                    'response': ['Not Found'],
                    'message': 'Customer does not exists'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v1/send_otp', type='json', auth="none", methods=['POST'], csrf=False) #auth="user",
    def get_otp(self, **kw):
        """
        http://127.0.0.1:8069/api/v1/send_otp
        
        {"jsonrpc": "2.0","params": {"mobile": "01842088583"}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':
            otp_obj = request.env['customer.otp'].sudo()
            partner_obj = request.env['res.partner'].sudo()

            if 'mobile' in kw:
                mobile = partner_obj.sanitize_number(kw.get('mobile'))
                #otp_obj.delete_otp(mobile)
                otp = otp_obj.generate_otp(mobile)
                otp_obj.send_otp_by_sms(mobile, otp)
                data = {
                    'status': 200,
                    'response': [
                        {
                            'status': 'Success'
                        }
                    ],
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 500,
                    'response': [
                        {
                            'status': 'Params ERROR'
                        }
                    ],
                    'message': 'Params Error'
                }

        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    # not require now
    @http.route('/api/v1/customer_list', type='json', auth="none", methods=['GET'], csrf=False)
    def customer_list(self):
        """

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'GET':

            customers_rec = request.env['res.partner'].sudo().search([('mobile_customer', '=', True)])
            customers = []

            for rec in customers_rec:
                vals = {
                    'id': rec.id,
                    'name': rec.name,
                    'mobile': rec.mobile,
                    'email': rec.email,
                    'address': str(rec.street) + str(rec.street2) + str(rec.city) + str(rec.zip)
                }

                customers.append(vals)

            data = {
                'status': 200,
                'response': customers,
                'message': 'Success'
            }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

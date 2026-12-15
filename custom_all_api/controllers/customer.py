from datetime import datetime, timedelta
import logging
from odoo import http
from odoo.http import request
from _datetime import date

_logger = logging.getLogger(__name__)


class CustomerController(http.Controller):

    @http.route('/api/v3/customer/create', type='json', auth="none", methods=['POST'], csrf=False)
    def customer_create(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"emp_email":"miron@gdlteamapp.com",
        "access_token":"a4e07864-cb9f-4d67-9f45-cea22f757110",
        "name": "testmob1",
        "mobile":"01817535111",
        "email":"testmob1@gmail.com",
        "division_id": 1,
        "district_id": 64,
        "thana_id": 519,
        "postcode_id": 2914
         }}

        Returns:
            id: customer_id
        """

        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            user_obj = request.env['res.users'].sudo()

            emp_email = kw.get('emp_email')
            access_token = kw.get('access_token')

            mobile_admin_id = ''
            employee = emp_obj.search([('work_email', '=', emp_email), ('access_token', '=', access_token)], limit = 1)
            if employee:
                if employee.user_id:
                    mobile_admin_id = employee.user_id.id
                else:
                    mobile_admin = user_obj.search([('login', '=', 'mobile@ogroni.com')], limit=1)
                    if mobile_admin:
                        mobile_admin_id = mobile_admin.id

                if kw.get('mobile') and kw.get('name'):
                    partner_obj = request.env['res.partner'].sudo()
                    customer = partner_obj.search([('mobile', '=', kw.get('mobile'))], limit=1)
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
                    else:
                        # password = partner_obj.hash_password(kw.get('password'))
                        password = '123123'

                        pricelist_id = ''
                        pricelist_obj = request.env['product.pricelist'].sudo().search(
                            [('name', '=', 'Default Pricelist- BDT')], limit=1)
                        if pricelist_obj:
                            pricelist_id = pricelist_obj.id

                        #---------------
                        division_name=''
                        district_name = ''
                        thana_name = ''
                        postcode_name = ''
                        try:
                            division_id = int(kw.get('division_id'))
                        except:
                            division_id = None
                        try:
                            district_id = int(kw.get('district_id'))
                        except:
                            district_id = None
                        try:
                            thana_id = int(kw.get('thana_id'))
                        except:
                            thana_id = None
                        try:
                            postcode_id = int(kw.get('postcode_id'))
                        except:
                            postcode_id = None

                        div_rows = request.env['division'].sudo().search([('id', '=', division_id)], limit=1)
                        if not div_rows:
                            division_id = None
                        else:
                            division_name = div_rows.name

                        dis_rows = request.env['district'].sudo().search([('id', '=', district_id),('division_id', '=', division_id)], limit=1)
                        if not dis_rows:
                            district_id = None
                        else:
                            district_name = dis_rows.name
                        tha_rows = request.env['district.thana'].sudo().search([('id', '=', thana_id),('district_id', '=', district_id)], limit=1)
                        if not tha_rows:
                            thana_id = None
                        else:
                            thana_name = tha_rows.name
                        post_rows = request.env['postcode'].sudo().search([('id', '=', postcode_id),('thana_id', '=', thana_id)], limit=1)
                        if not post_rows:
                            postcode_id = None
                        else:
                            postcode_name = post_rows.name

                        street2 = ''
                        if thana_id:
                            street2 = street2 + 'Upazila/Thana- ' + thana_name
                        if postcode_id:
                            street2 = street2 + ', P.O- ' + postcode_name
                        if district_id:
                            street2 = street2 + ', Dist.- ' + district_name
                        if division_id:
                            street2 = street2 + ', Div.- ' + division_name

                        #----------------
                        country_id = 19
                        country = request.env['res.country'].sudo().search([('code', '=', 'BD')], limit=1)
                        if country:
                            country_id = country[0].id

                        customer_create_query = "INSERT INTO res_partner (name, display_name, active, type, mobile, password, mobile_customer, mobile_customer_type, is_company, customer_rank, country_id, is_from_mobile) VALUES ('{0}', '{1}', '{2}', '{3}', '{4}', '{5}', '{6}', '{7}', '{8}', '{9}', '{10}', '{11}')".format(
                            kw.get('name', None), kw.get('name', None), True, 'contact', kw.get('mobile'), password, False, kw.get('customer_type', 'retail'), False, 1, country_id, True)
                        request.env.cr.execute(customer_create_query)

                        new_customer_id = ''
                        new_customer = partner_obj.search([('mobile', '=', kw.get('mobile'))], limit=1)
                        if new_customer:
                            new_customer_id = new_customer.id

                            vals = {
                                'lang': "en_US",
                                'tz': "Asia/Dhaka",
                                'email': kw.get('email'),
                                'vendor_type': 'local',
                                'division_id': division_id,
                                'district_id': district_id,
                                'thana_id': thana_id,
                                'postcode_id': postcode_id,
                                'street2': street2,
                                # 'assigned_kam': kw.get('assigned_kam', None),
                                'commercial_partner_id': new_customer_id,
                                'create_date': datetime.now(),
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
                                'status': 402,
                                'response': ['Failed!'],
                                'message': 'Customer Creation Failed!'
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

    @http.route('/api/v3/division_list', type='json', auth="none", methods=['POST'], csrf=False)
    def division_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{}}

        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       {
                           "id": 1,
                           "name": "Dhaka"
                       },
                       {
                           "id": 2,
                           "name": "Rajshahi"
                       }
                   ],
                   "message": "Success"
               }
            }
        """

        if request.httprequest.method == 'POST':
            rows = request.env['division'].sudo().search([],order='name asc')
            data_list = []
            for rec in rows:
                vals = {
                    'id': rec.id,
                    'name': rec.name
                }
                data_list.append(vals)
            data = {
                'status': 200,
                'response': data_list,
                'message': 'Success'
            }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/district_list', type='json', auth="none", methods=['POST'], csrf=False)
    def district_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"division_id":"{{division_id}}"}}

        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       {
                           "id": 1,
                           "name": "Dhaka"
                       },
                       {
                           "id": 2,
                           "name": "Rajshahi"
                       }
                   ],
                   "message": "Success"
               }
            }
        """
        if request.httprequest.method == 'POST':
            try:
                division_id = int(kw.get('division_id'))
            except:
                division_id = 0

            rows = request.env['district'].sudo().search([('division_id', '=', division_id)], order='name asc')
            data_list = []
            for rec in rows:
                vals = {
                    'id': rec.id,
                    'name': rec.name
                }
                data_list.append(vals)
            data = {
                'status': 200,
                'response': data_list,
                'message': 'Success'
            }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/thana_list', type='json', auth="none", methods=['POST'], csrf=False)
    def thana_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"district_id":"{{district_id}}"}}

        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       {
                           "id": 1,
                           "name": "Dhaka"
                       },
                       {
                           "id": 2,
                           "name": "Rajshahi"
                       }
                   ],
                   "message": "Success"
               }
            }
        """
        if request.httprequest.method == 'POST':
            try:
                district_id = int(kw.get('district_id'))
            except:
                district_id = 0

            rows = request.env['district.thana'].sudo().search([('district_id', '=', district_id)], order='name asc')
            data_list = []
            for rec in rows:
                vals = {
                    'id': rec.id,
                    'name': rec.name
                }
                data_list.append(vals)
            data = {
                'status': 200,
                'response': data_list,
                'message': 'Success'
            }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/postcode_list', type='json', auth="none", methods=['POST'], csrf=False)
    def postcode_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"thana_id":"{{thana_id}}"}}

        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       {
                           "id": 1,
                           "name": "Dhaka"
                       },
                       {
                           "id": 2,
                           "name": "Rajshahi"
                       }
                   ],
                   "message": "Success"
               }
            }
        """
        if request.httprequest.method == 'POST':
            try:
                thana_id = int(kw.get('thana_id'))
            except:
                thana_id = 0

            rows = request.env['postcode'].sudo().search([('thana_id', '=', thana_id)], order='name asc')
            data_list = []
            for rec in rows:
                vals = {
                    'id': rec.id,
                    'name': rec.name
                }
                data_list.append(vals)
            data = {
                'status': 200,
                'response': data_list,
                'message': 'Success'
            }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v3/customer', type='json', auth="none", methods=['POST'], csrf=False)
    def get_customer_list(self, **kw):
        """
        REQUEST EXAMPLE
        {
            "jsonrpc": "2.0", 
            "params": {
                "email": "{{email}}",
                "access_token": "{{access_token}}"
                "customer": "{{customer}}",
            }
        }
        """
        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            
            email = kw.get('email')
            access_token = kw.get('access_token')

            if not email or not access_token:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }

                return data

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

            if employee:
                customer = kw.get('customer')

                search_domains = [('customer_rank', '>', 0), '|', ('company_id', '=', False), ('company_id', '=', employee.user_id.company_id.id)]

                if customer:
                    search_domains.append(('name', 'ilike', customer))

                context = {'res_partner_search_mode': 'customer', 'show_address': 1, 'show_vat': True}
                fields_to_read = ['id', 'name', 'property_product_pricelist']
                customer_recs = request.env['res.partner'].with_context(**context).with_user(employee.user_id).search_read(search_domains, fields=fields_to_read)

                data = {
                    'status': 200,
                    'response': customer_recs,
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

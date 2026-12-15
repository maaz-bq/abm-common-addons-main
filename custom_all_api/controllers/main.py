from datetime import datetime, timedelta

import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class CommonApi(http.Controller):
    @http.route('/api/v3/get_time', type='json', auth="none", methods=['POST'], csrf=False)
    def get_srv_datetime(self, **kw):
        dt_time = datetime.now() + timedelta(hours=6)  # .strftime('%Y-%m-%d %H:%M:%S')
        data = {
                    'status': 200,
                    'response': dt_time,
                    'message': 'Success'
                }

        return data

    # @http.route('/api/v3/customer_ftr_list1?ftr_val=<string:ftr_val>', type='http', auth="none", methods=['GET'])
    # def customer_ftr_list1(self,ftr_val, **kw):
    #     """
    #     {"jsonrpc": "2.0", "params":{"ftr_val":"{{ftr_val}}"}}
    #
    #     Returns:
    #         {
    #            "jsonrpc": "2.0",
    #            "id": null,
    #            "result": {
    #                "status": 200,
    #                "response": [
    #                    {
    #                        "id": 7331,
    #                        "name": "Bachelor's Enterprise",
    #                        "mobile": "01719539186",
    #                        "email": false,
    #                        "address": "Mirpur-10FalseFalseFalse"
    #                    },
    #                    {
    #                        "id": 4577,
    #                        "name": "Benaroshi Kuti",
    #                        "mobile": "01719581127",
    #                        "email": false,
    #                        "address": "Benaroshi Pally , Mirpur-10.FalseDhakaFalse"
    #                    },
    #                    {
    #                        "id": 1172,
    #                        "name": "Jewel Sarker",
    #                        "mobile": "01719512813",
    #                        "email": false,
    #                        "address": "196/4,Staff Road Officers  Quarter, Dhaka CantonmentFalseDhaka1206"
    #                    },
    #                    {
    #                        "id": 7605,
    #                        "name": "Mr. Shawon",
    #                        "mobile": "01719555554",
    #                        "email": false,
    #                        "address": "Gulshan DCC MarketFalseFalseFalse"
    #                    },
    #                    {
    #                        "id": 4610,
    #                        "name": "Rimu Ruku",
    #                        "mobile": "01719599705",
    #                        "email": false,
    #                        "address": "RangpurFalseDhakaFalse"
    #                    }
    #                ],
    #                "message": "Success"
    #            }
    #         }
    #     """
    #
    #     if request.httprequest.method == 'GET':
    #         #ftr_val = str(kw.get('ftr_val'))
    #
    #         customers_rec = request.env['res.partner'].sudo().search(['|',('name', 'ilike', ftr_val),('mobile', 'ilike', ftr_val)])
    #         customers = []
    #
    #         for rec in customers_rec:
    #             vals = {
    #                 'id': rec.id,
    #                 'name': rec.name,
    #                 'mobile': rec.mobile,
    #                 'email': rec.email,
    #                 'address': str(rec.street) + str(rec.street2) + str(rec.city) + str(rec.zip)
    #             }
    #             customers.append(vals)
    #
    #         data = {
    #             'status': 200,
    #             'response': customers,
    #             'message': 'Success'
    #         }
    #     else:
    #         data = {
    #             'status': 405,
    #             'response': ['Method Not Allowed'],
    #             'message': 'Method Not Allowed'
    #         }
    #
    #     return data
        
    @http.route('/api/v3/customer_ftr_list', type='json', auth="none", methods=['POST'], csrf=False)
    def customer_ftr_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"ftr_val":"{{ftr_val}}"}}
                                     
        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       {
                           "id": 7331,
                           "name": "Bachelor's Enterprise",
                           "mobile": "01719539186",
                           "email": false,
                           "address": "Mirpur-10FalseFalseFalse"
                       },
                       {
                           "id": 4577,
                           "name": "Benaroshi Kuti",
                           "mobile": "01719581127",
                           "email": false,
                           "address": "Benaroshi Pally , Mirpur-10.FalseDhakaFalse"
                       },
                       {
                           "id": 1172,
                           "name": "Jewel Sarker",
                           "mobile": "01719512813",
                           "email": false,
                           "address": "196/4,Staff Road Officers  Quarter, Dhaka CantonmentFalseDhaka1206"
                       },
                       {
                           "id": 7605,
                           "name": "Mr. Shawon",
                           "mobile": "01719555554",
                           "email": false,
                           "address": "Gulshan DCC MarketFalseFalseFalse"
                       },
                       {
                           "id": 4610,
                           "name": "Rimu Ruku",
                           "mobile": "01719599705",
                           "email": false,
                           "address": "RangpurFalseDhakaFalse"
                       }
                   ],
                   "message": "Success"
               }
            }
        """

        if request.httprequest.method == 'POST':
            ftr_val = str(kw.get('ftr_val'))
            
            customers_rec = request.env['res.partner'].sudo().search(['|',('name', 'ilike', ftr_val),('mobile', 'ilike', ftr_val)])
            customers = []
            
            for rec in customers_rec:
                vals = {
                    'id': rec.id,
                    'name': rec.name,
                    'mobile': rec.mobile,
                    'email': rec.email or '',
                    'address': str(rec.street) + str(rec.street2)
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
    
    @http.route('/api/v3/product_ftr_list', type='json', auth="none", methods=['POST'], csrf=False)
    def product_ftr_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"ftr_val":"{{ftr_val}}"}}
                                     
        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       {
                           "id": 11152,
                           "name": "0-100 PSI Pressure Meter(Back Connection)-1034",
                           "price": 600.0,
                           "sku": "100452",
                           "category": "Electromagnetic Equipment",
                           "detail": null,
                           "image": null,
                           "brand": null,
                           "complain_product": true
                       },
                       {
                           "id": 11153,
                           "name": "0-100 PSI Pressure Meter(Straight Connection)-1036",
                           "price": 500.0,
                           "sku": "100453",
                           "category": "Electromagnetic Equipment",
                           "detail": null,
                           "image": null,
                           "brand": null,
                           "complain_product": false
                       }
                   ],
                   "message": "Success"
               }
            }
        """

        if request.httprequest.method == 'POST':
            ftr_val = str(kw.get('ftr_val'))
            
            products_rec = request.env['product.product'].sudo().search([('app_sell', '=', True),'|',('name', 'ilike', ftr_val),('product_code', 'ilike', ftr_val)])
            
            products = []    
            for rec in products_rec:
                vals = {
                    'id': rec.id,
                    'name': rec.name_for_app_ecom if rec.name_for_app_ecom else rec.name or None,
                    'price': rec.list_price if rec.list_price else None,
                    'sku': rec.product_code or None,
                    'category': rec.categ_id.name if rec.categ_id else None,
                    'detail': rec.description if rec.description else None,
                    'image': rec.image_1920 if rec.image_1920 else None,
                    'brand': rec.brand.name if rec.brand else None,
                    'complain_product': rec.complain_product if rec.complain_product else False
                }    
                products.append(vals)
            data = {
                'status': 200, 
                'response': products, 
                'message': 'Success'
            }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v3/product_list', type='json', auth="none", methods=['POST'], csrf=False)
    def product_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"email":"{{emp_email}}",
                                     "access_token":"{{access_token}}"}}

        Returns:
            {
               "jsonrpc": "2.0",
               "id": null,
               "result": {
                   "status": 200,
                   "response": [
                       {
                           "id": 11152,
                           "name": "0-100 PSI Pressure Meter(Back Connection)-1034",
                           "price": 600.0,
                           "sku": "100452",
                           "category": "Electromagnetic Equipment",
                           "detail": null,
                           "image": null,
                           "brand": null,
                           "complain_product": true
                       },
                       {
                           "id": 11153,
                           "name": "0-100 PSI Pressure Meter(Straight Connection)-1036",
                           "price": 500.0,
                           "sku": "100453",
                           "category": "Electromagnetic Equipment",
                           "detail": null,
                           "image": null,
                           "brand": null,
                           "complain_product": false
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
                                      limit=1)  # , ('employee', '=', True)
            if employee:
                products_rec = request.env['product.product'].sudo().search([('app_sell', '=', True)])

                products = []
                for rec in products_rec:
                    vals = {
                        'id': rec.id,
                        'name': rec.name_for_app_ecom if rec.name_for_app_ecom else rec.name or None,
                        'price': rec.list_price if rec.list_price else None,
                        'sku': rec.product_code or None,
                        'category': rec.categ_id.name if rec.categ_id else None,
                        'detail': rec.description if rec.description else None,
                        'image': rec.image_1920 if rec.image_1920 else None,
                        'brand': rec.brand.name if rec.brand else None,
                        'complain_product': rec.complain_product if rec.complain_product else False
                    }
                    products.append(vals)
                data = {
                    'status': 200,
                    'response': products,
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
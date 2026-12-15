import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class ProductController(http.Controller):
    @http.route('/api/v3/product/stock', type='json', auth="none", methods=['POST'], csrf=False)
    def get_products(self, **kw):
        """
        REQUEST EXAMPLE
        {
            "jsonrpc": "2.0", 
            "params": {
                "email": "{{email}}",
                "access_token": "{{access_token}}",
                "category_id": "{{category_id}}",
                "product_name": "{{product_name}}"
            }
        }
        """
        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            
            email = kw.get('email')
            access_token = kw.get('access_token')
            
            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

            if not email or not access_token:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }

                return data

            if employee:
                search_domains = [('active', '=', True)]
                
                category_id = kw.get('category_id')
                product_name = kw.get('product_name')

                if category_id:
                    search_domains.append(('categ_id', '=', category_id))
                
                if product_name:
                    search_domains.extend(['|', ('name', 'ilike', product_name), ('product_code', 'ilike', product_name)])

                try:
                    fields_to_read = kw.get('fields_to_read')
                    if not fields_to_read:
                        fields_to_read = ["id", "name", "list_price", "categ_id", "active"]

                        ACCESS_TO_PRODUCT_COST_GROUP = "Access to product costs"
                        if ACCESS_TO_PRODUCT_COST_GROUP in employee.user_id.groups_id.mapped('name'):
                            fields_to_read.extend(["standard_price", "other_cost"])

                    product_recs = request.env['product.product'].with_user(employee.user_id).search_read(search_domains, fields=fields_to_read)

                    data = {
                        'status': 200,
                        'response': product_recs,
                        'message': 'Success'
                    }
                except Exception as e:
                    message = str(e).split(",")[0].strip("('") or str(e)
                    print(e)
                    data = {
                        'status': 500,
                        'response': [str(e)],
                        'message': message
                    }

                    return data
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

    @http.route('/api/v3/product/stock/<int:product_id>', type='json', auth="none", methods=['POST'], csrf=False)
    def get_current_stock(self, **kw):
        """
        REQUEST EXAMPLE
        {
            "jsonrpc": "2.0", 
            "params": {
                "email": "{{email}}",
                "access_token": "{{access_token}}",
                "product_id": "{{product_id}}"
            }
        }
        """
        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            
            email = kw.get('email')
            access_token = kw.get('access_token')
            
            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

            if not email or not access_token:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }

                return data

            if employee:
                search_domains = [('location_id.usage', '=', 'internal')]
                
                product_id = kw.get('product_id')
                if product_id is None:
                    data = {
                        'status': 400,
                        'response': ['Invalid product ID'],
                        'message': 'Invalid'
                    }

                    return data

                search_domains.append(('product_id', '=', product_id))

                location_id = kw.get('location_id')
                if location_id:
                    search_domains.append(('location_id', '=', location_id))

                try:
                    fields_to_read = kw.get('fields_to_read')
                    if not fields_to_read:
                        fields_to_read = ["id", "display_name", "location_id", "quantity", "product_uom_id"]

                    product_stock_recs = request.env['stock.quant'].with_user(employee.user_id).search_read(search_domains, fields=fields_to_read)

                    data = {
                        'status': 200,
                        'response': product_stock_recs,
                        'message': 'Success'
                    }
                except Exception as e:
                    message = str(e).split(",")[0].strip("('") or str(e)
                    data = {
                        'status': 500,
                        'response': [str(e)],
                        'message': message
                    }

                    return data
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

    @http.route('/api/v3/product/category', type='json', auth="none", methods=['POST'], csrf=False)
    def get_product_categories(self, **kw):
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

            if not email or not access_token:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }

                return data

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

            if employee:
                try:
                    fields_to_read = kw.get('fields_to_read')
                    if not fields_to_read:
                        fields_to_read = ["id", "name"]

                    product_category_recs = request.env['product.category'].with_user(employee.user_id).search_read(fields=fields_to_read)

                    data = {
                        'status': 200,
                        'response': product_category_recs,
                        'message': 'Success'
                    }
                except Exception as e:
                    message = str(e).split(",")[0].strip("('") or str(e)
                    data = {
                        'status': 500,
                        'response': [str(e)],
                        'message': message
                    }

                    return data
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

    @http.route('/api/v3/product/pricelist', type='json', auth="none", methods=['POST'], csrf=False)
    def get_product_pricelist(self, **kw):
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

            if not email or not access_token:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }

                return data

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

            if employee:
                try:
                    search_domains = ['|', ('company_id', '=', False), ('company_id', '=', employee.user_id.company_id.id)]
                    
                    fields_to_read = kw.get('fields_to_read')
                    if not fields_to_read:
                        fields_to_read = ["id", "name"]

                    product_pricelist_recs = request.env['product.pricelist'].with_user(employee.user_id).search_read(search_domains, fields=fields_to_read)

                    data = {
                        'status': 200,
                        'response': product_pricelist_recs,
                        'message': 'Success'
                    }
                
                except Exception as e:
                    message = str(e).split(",")[0].strip("('") or str(e)
                    data = {
                        'status': 500,
                        'response': [str(e)],
                        'message': message
                    }

                    return data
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

import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class StockController(http.Controller):
    @http.route('/api/v3/stock/location', type='json', auth="none", methods=['POST'], csrf=False)
    def get_stock_location(self, **kw):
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
                    search_domains = [('active', '=', True), ('state', '=', 'done'), ('usage', '=', 'internal')]

                    fields_to_read = kw.get('fields_to_read')
                    if not fields_to_read:
                        fields_to_read = ["id", "name"]

                    stock_location_recs = request.env['stock.location'].with_user(employee.user_id).search_read(search_domains, fields=fields_to_read)

                    data = {
                        'status': 200,
                        'response': stock_location_recs,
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

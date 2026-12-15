import logging

from odoo.tools.translate import _
from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)

class Invoice(http.Controller):

    @http.route('/api/v1/invoices', type='json', auth="none", methods=['POST'], csrf=False)
    def get_customer_invoices(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"a6d8535f-eacc-4347-8999-cafd91d447d0", "inv_type":"INV/RINV/ALL"}}
        """

        if request.httprequest.method == 'POST':
            partner_obj = request.env['res.partner'].sudo()
            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)

            if customer and customer.customer_access_token == kw.get('access_token'):
                invoice_obj = request.env['account.move'].sudo()
                
                inv_type = str(kw.get('inv_type')).upper()
                
                if inv_type == 'INV':
                    invoice_rows = invoice_obj.search([('type', '=', 'out_invoice'),('partner_id', '=', customer.id)], order='id desc')
                elif inv_type == 'RINV':
                    invoice_rows = invoice_obj.search([('type', '=', 'out_refund'),('partner_id', '=', customer.id)], order='id desc')
                else:
                    invoice_rows = invoice_obj.search([('type', 'in', ['out_invoice','out_refund']),('partner_id', '=', customer.id)], order='id desc')
                    
                invoices = []
                for rec in invoice_rows:
                    inv_type = ''
                    if rec.type == 'out_invoice':
                        inv_type = 'INV'
                    elif rec.type == 'out_refund':
                        inv_type = 'RINV'
                    
                    vals = {
                        'invoice_id': rec.id,
                        'number': rec.name if rec.name else None,
                        'invoice_date': rec.invoice_date if rec.invoice_date else None,
                        'sale_person': rec.invoice_user_id.name if rec.invoice_user_id else None,
                        'sale_team': rec.team_id.name if rec.team_id else None,
                        'reference': rec.ref if rec.ref else None,
                        'sale_ref': rec.order_id.name if rec.order_id else None,                        
                        'due_date': rec.invoice_date_due,
                        'total': rec.amount_total_signed,
                        'paid_amount': rec.payment_amount,
                        'due_amount': rec.amount_residual_signed,
                        'status': rec.state if rec.state else None,
                        'payment': rec.invoice_payment_state if rec.invoice_payment_state else None,
                        'inv_type': inv_type
                    }
                    invoices.append(vals)
                    
                data = {
                    'status': 200,
                    'response': invoices,
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 404,
                    'response': ['Not Found'],
                    'message': 'Customer/Dealer does not exists'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data

    @http.route('/api/v1/invoices/details', type='json', auth="none", methods=['POST'], csrf=False)
    def get_customer_invoices_details(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"0232212123", "access_token":"asdf232-sew-23sdsd2", "invoice_id": 1}}
        
        """
        if request.httprequest.method == 'POST':
            partner_obj = request.env['res.partner'].sudo()
            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1 )
            if customer and customer.customer_access_token == kw.get('access_token'):
                invoice_detail_obj = request.env['account.move'].sudo()
                invoice_detail_rec = invoice_detail_obj.search([('id', '=', int(kw.get('invoice_id')))])
                if invoice_detail_rec:
                    detail_obj = request.env['account.move'].sudo()
                    invoice_row = detail_obj.search([('id', '=', int(kw.get('invoice_id')))], limit = 1)
                    invoice_details = []
                    for rec in invoice_row:
                        inv_type = ''
                        if rec.type == 'out_invoice':
                            inv_type = 'INV'
                        elif rec.type == 'out_refund':
                            inv_type = 'RINV'
                        
                        vals = {
                            'invoice_id': rec.id,
                            'number': rec.name if rec.name else None,
                            'invoice_date': rec.invoice_date if rec.invoice_date else None,
                            'name': rec.invoice_partner_display_name if rec.invoice_date else None,
                            'mobile': rec.partner_id.mobile if rec.partner_id else None,
                            'email': rec.partner_id.email if rec.partner_id else None,
                            'sale_person': rec.invoice_user_id.name if rec.invoice_user_id else None,
                            'sale_team': rec.team_id.name if rec.team_id else None,
                            'reference': rec.ref if rec.ref else None,
                            'sale_ref': rec.order_id.name if rec.order_id else None,
                            'due_date': rec.invoice_date_due,
                            'total': rec.amount_total if rec.amount_total else None,
                            'paid_amount': rec.payment_amount,
                            'due_amount': rec.amount_residual_signed,
                            'status': rec.state if rec.state else None,
                            'payment': rec.invoice_payment_state if rec.invoice_payment_state else None,
                            'inv_type': inv_type,
                            'address1': str(rec.partner_id.street) if rec.partner_id else None,
                            'address2': str(rec.partner_id.street2) if rec.partner_id else None,
                            'city': str(rec.partner_id.city) if rec.partner_id else None,
                            'post_code': str(rec.partner_id.zip) if rec.partner_id else None,
                            'contact_no': str(rec.partner_id.mobile) if rec.partner_id else None                                            
                        }

                        invoice_details.append(vals)
                        products = []
                        for line in rec.invoice_line_ids:
                            products.append({
                                'name': line.product_id.name,
                                'details': line.name,
                                'quantity': line.quantity,
                                'uom': str(line.product_uom_id.name) if line.product_uom_id else '',
                                'unit_price': line.price_unit,
                                'total_price': line.price_subtotal
                            })
                        vals['products'] = products
                    data = {
                        'status': 200,
                        'response': invoice_details,
                        'message': 'Success'
                    }
                else:
                    data = {
                        'status': 404,
                        'response': ['Invoice does not exists'],
                        'message': 'Invoice does not exists'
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
    
    @http.route('/api/v1/customer/advance', type='json', auth="none", methods=['POST'], csrf=False)
    def get_customer_advance(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"a6d8535f-eacc-4347-8999-cafd91d447d0"}}
        """

        if request.httprequest.method == 'POST':
            partner_obj = request.env['res.partner'].sudo()
            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)

            if customer and customer.customer_access_token == kw.get('access_token'):
                advance_acc_id = customer.customer_advance_account_id.id if customer.customer_advance_account_id else None
                partner_id = customer.id
                advance_balance = sum(request.env['account.move.line'].sudo().search([('account_id', '=', advance_acc_id), ('parent_state', '=', 'posted'), ('partner_id', '=', partner_id)]).mapped('balance'))
                balances = []
                vals = {
                        'advance_balance': advance_balance or 0,
                        }
                balances.append(vals)
                
                data = {
                    'status': 200,
                    'response': balances,
                    'message': 'Success'
                }
            else:
                data = {
                    'status': 404,
                    'response': ['Not Found'],
                    'message': 'Customer/Dealer does not exists'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }
        return data
    
    
    # @http.route('/api/v1/invoice_details', type='json', auth="none", methods=['POST'], csrf=False)
    # def get_customer_invoice_details(self, **kw):
    #     """
    #     {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"a6d8535f-eacc-4347-8999-cafd91d447d0"}}
    #     """
    #
    #     if request.httprequest.method == 'POST':
    #
    #         partner_obj = request.env['res.partner'].sudo()
    #
    #         customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)])
    #
    #         if customer and customer.customer_access_token == kw.get('access_token'):
    #
    #             invoice_obj = request.env['sale.order'].sudo()
    #
    #             invoice_rec = invoice_obj.search([('partner_id', '=', customer.id)])
    #             orders = []
    #             for rec in invoice_rec:
    #                 # invoice_address =  str(rec.partner_invoice_id.street)+str(rec.partner_invoice_id.street2)+str(rec.partner_invoice_id.city)+str(rec.partner_invoice_id.zip)
    #                 # shipping_address = str()+str()+str()+str()
    #                 vals = {
    #                     'id': rec.id,
    #                     'customer': rec.partner_id.name if rec.partner_id.name else None,
    #                     'order_no': rec.name if rec.name else None,
    #                     'order_date': rec.date_order if rec.date_order else None,
    #                     'state': rec.state if rec.state else None,
    #                     'note': rec.note if rec.note else None,
    #                     'order_total': rec.amount_total if rec.amount_total else None,
    #                     'warranty_expiry_date': rec.warranty_expiry_date if rec.warranty_expiry_date else None,
    #                     'installation_address': {
    #                         'address1': str(rec.partner_shipping_id.street) if rec.partner_shipping_id.street else None,
    #                         'address2': str(
    #                             rec.partner_shipping_id.street2) if rec.partner_shipping_id.street2 else None,
    #                         'city': str(rec.partner_shipping_id.city) if rec.partner_shipping_id.city else None,
    #                         'post_code': str(rec.partner_shipping_id.zip) if rec.partner_shipping_id.zip else None,
    #                         'contact_no': str(
    #                             rec.partner_shipping_id.mobile) if rec.partner_shipping_id.mobile else None
    #                     },
    #                 }
    #
    #                 # products
    #                 products = []
    #                 for line in rec.order_line:
    #                     products.append({
    #                         'product_id': line.product_id.id,
    #                         'name': line.product_id.name if line.product_id.name else None,
    #                         'quantity': line.product_uom_qty if line.product_uom_qty else None
    #                     })
    #                 vals['products'] = products
    #                 # service schedules
    #                 ss_obj = request.env['service.schedule'].sudo()
    #                 sss = ss_obj.search([('order_no', '=', rec.id)])
    #                 service_schedules = []
    #
    #                 for ss in sss:
    #                     ss_vals = {
    #                         'id': ss.id,
    #                         'name': ss.name if ss.name else None,
    #                         'order': ss.order_no.name if ss.order_no.name else None,
    #                         'service_date': ss.service_date if ss.service_date else None,
    #                         'technician_name': ss.technician_name.name if ss.technician_name else None,
    #                         'detail': ss.service_detail if ss.service_detail else None,
    #                         'state': str(ss.state).title() if ss.state else None,
    #                         'gdl_zone': ss.gdl_zone.name if ss.gdl_zone else None,
    #                         'warranty_expiry_date': ss.warranty_expiry_date if ss.warranty_expiry_date else None,
    #                         'payment_type': str(ss.payment_type).title() if ss.payment_type else None,
    #                         'customer_remark': ss.customer_remark if ss.customer_remark else None
    #                     }
    #                     ss_products = []
    #                     for line in ss.schedule_line:
    #                         ss_products.append({
    #                             'name': line.name.name if line.name else None,
    #                             'quantity': line.quantity if line.quantity else None
    #                         })
    #                     ss_vals['service_products'] = ss_products
    #
    #                     service_schedules.append(ss_vals)
    #
    #                 vals['service_schedules'] = service_schedules
    #
    #                 orders.append(vals)
    #
    #             data = {
    #                 'status': 200,
    #                 'response': orders,
    #                 'message': 'Success'
    #             }
    #         else:
    #             data = {
    #                 'status': 404,
    #                 'response': ['Not Found'],
    #                 'message': 'Customer does not exists'
    #             }
    #     else:
    #         data = {
    #             'status': 405,
    #             'response': ['Method Not Allowed'],
    #             'message': 'Method Not Allowed'
    #         }
    #     return data
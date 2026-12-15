import logging

from odoo.tools.translate import _
from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class Order(http.Controller):

    @http.route('/api/v1/category_list', type='json', auth="none", methods=['POST'], csrf=False)
    def get_categories(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"a6d8535f-eacc-4347-8999-cafd91d447d0"}}
        """        
        if request.httprequest.method == 'POST':
            customer_rec = request.env['res.partner'].sudo().search([('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)
            if customer_rec and customer_rec.customer_access_token == kw.get('access_token'):
                category_rec = request.env['product.category'].sudo().search([('app_sell', '=', True)], order = 'name')
                categories = []    
                for rec in category_rec:
                    vals = {
                        'id': rec.id,
                        'name': rec.name if rec.name else None
                    }
                    categories.append(vals)
                data = {
                    'status': 200, 
                    'response': categories, 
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
    
    @http.route('/api/v1/category/product_list', type='json', auth="none", methods=['POST'], csrf=False)
    def get_category_products(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"27384fa6-b3f4-4b8b-98fe-409aa6f41177", "category_id":11}}
        """        
        if request.httprequest.method == 'POST':
            customer_rec = request.env['res.partner'].sudo().search([('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)
            if customer_rec and customer_rec.customer_access_token == kw.get('access_token'):
                
                category_id = kw.get('category_id', False)    
                if category_id:
                    products_rec = request.env['product.product'].sudo().search([('app_sell', '=', True), ('categ_id', '=', category_id)])
                    products = []
                    for rec in products_rec:
                        vals = {
                            'id': rec.id,
                            'name': rec.name_for_app_ecom if rec.name_for_app_ecom else rec.name,
                            'price': rec.list_price if rec.list_price else None,
                            'sku': rec.default_code if rec.default_code else None,
                            'category': rec.categ_id.name if rec.categ_id.name else None,
                            'detail': rec.description if rec.description else None,
                            'image': rec.image_1920 if rec.image_1920 else None,
                            'brand': rec.brand.name if rec.brand.name else None,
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
                        'status': 404, 
                        'response': ['Not Found'], 
                        'message': 'Category does not exists'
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
    
    @http.route('/api/v1/products_list', type='json', auth="none", methods=['POST'], csrf=False)
    def get_products(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"a6d8535f-eacc-4347-8999-cafd91d447d0"}}
        """        
        if request.httprequest.method == 'POST':
            customer_rec = request.env['res.partner'].sudo().search([('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)
            if customer_rec and customer_rec.customer_access_token == kw.get('access_token'):
                # TODO: return products from product.product (check first)
                products_rec = request.env['product.product'].sudo().search([('app_sell', '=', True)])
                products = []    
                for rec in products_rec:
                    vals = {
                        'id': rec.id,
                        'name': rec.name_for_app_ecom if rec.name_for_app_ecom else rec.name,
                        'price': rec.list_price if rec.list_price else None,
                        'sku': rec.default_code if rec.default_code else None,
                        'category': rec.categ_id.name if rec.categ_id.name else None,
                        'detail': rec.description if rec.description else None,
                        'image': rec.image_1920 if rec.image_1920 else None,
                        'brand': rec.brand.name if rec.brand.name else None,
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

    @http.route('/api/v1/complain/products', type='json', auth="user", methods=['POST'], csrf=False)
    def get_complain_products(self):
        """
        {"jsonrpc": "2.0", "params":{}}

        Returns:
            [type]: [description]
        """

        if request.httprequest.method == 'POST':

            # TODO: return products from product.product (check first)
            products_rec = request.env['product.product'].search(
                [('complain_product', '=', True)])
            products = []

            try:
                for rec in products_rec:
                    vals = {
                        'id': rec.id,
                        # 'name': rec.name if rec.name else None,
                        'name': rec.name_for_app_ecom if rec.name_for_app_ecom else None,
                        'price': rec.list_price if rec.list_price else None,
                        'sku': rec.default_code if rec.default_code else None,
                        'category': rec.categ_id.name if rec.categ_id else None,
                        'detail': rec.description if rec.description else None,
                        'image': None, # rec.image_1920 if rec.image_1920 else None,
                        'brand': rec.brand.name if rec.brand.name else None,
                        'complain_product': rec.complain_product if rec.complain_product else False
                    }

                    products.append(vals)

                data = {
                    'status': 200,
                    'response': products,
                    'message': 'Success'
                }
            except Exception as e:
                data = {
                    'status': 500,
                    'response': ['error'],
                    'message': _(e)
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data
    
    @http.route('/api/v1/order/create', type='json', auth="public", methods=['POST'], csrf=False)
    def create_order(self, **kw):
        """
        { "jsonrpc": "2.0", "params": { "mobile": "01817535299", "access_token": "2a4cfa3e-a047-4b0e-bb26-6269d2096f66", "payment_method": "COD", "billing_address": { "address1": "Gazipur", "address2": "Gazipur", "city": "Gazipur", "post_code": "1410", "contact_no": "09223233434" }, "delivery_address": { "address1": "Gazipur", "address2": "Gazipur", "city": "Gazipur", "post_code": "1410", "contact_no": "09223233434" }, "products": [ { "product_id": "2", "quantity": "1" } ] } }
        
        """

        if request.httprequest.method == 'POST':
            
            # TODO: return products from product.product (check first)
            """
            partner_id = customer_id
            partner_invoice_id = customer_id
            partner_shipping_id = customer_id
            pricelist_id = 2 (BDT)

            order_line = [
                product_id = 5,
                product_uom_qty = 1,

                (optional)
                price_unit = product.list_price
                tax_id = if_any
                name = product.name
            ]
            """

            partner_obj = request.env['res.partner'].sudo()

            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)

            if customer and customer.customer_access_token == kw.get('access_token'):

                sale_order_obj = request.env['sale.order'].sudo()
                sale_order_line_obj = request.env['sale.order.line'].sudo()
                product_obj = request.env['product.product'].sudo()
                price_list_obj = request.env['product.pricelist'].sudo()
                price_list_bdt = price_list_obj.search([('name', '=', 'Default Pricelist- BDT')])
                
                inv_contract = kw.get('billing_address').get('contact_no', False)
                delivery_contract = kw.get('delivery_address').get('contact_no', False)
                                
                inv_customer = partner_obj.search([('mobile', '=', inv_contract)], limit = 1)
                if not inv_customer:
                    # create partner invoice address
                    inv_add_vals = {
                        'name': customer.name,
                        'display_name': customer.name,
                        'parent_id': customer.id,
                        'lang': 'en_US',
                        'active': True,
                        # 'function': 'Order Clerk',
                        'type': 'invoice',
                        'street': kw.get('billing_address').get('address1', False),
                        'street2': kw.get('billing_address').get('address2', False),
                        'city': kw.get('billing_address').get('city', False),
                        'zip': kw.get('billing_address').get('post_code', False),
                        'mobile': kw.get('billing_address').get('contact_no', False),
                        'country_id': 19,
                        'is_company': False,
                        'color': 0,
                        'partner_share': True,
                        'commercial_partner_id': customer.id,
                        'commercial_company_name': customer.name,
                        'invoice_warn': 'no-message',
                        'supplier_rank': 0,
                        'customer_rank': 0,
                        'picking_warn': 'no-message',
                        'sale_warn': 'no-message',
                        'purchase_warn': 'no-message',
                        'mobile_customer': False
                    }
                    inv_customer = partner_obj.create(inv_add_vals)                    
                else:                    
                    writevals = {}
                    street = kw.get('billing_address').get('address1', False)                    
                    street2 = kw.get('billing_address').get('address2', False)
                    city = kw.get('billing_address').get('city', False)
                    zip = kw.get('billing_address').get('post_code', False)
                    if street:
                        writevals['street'] = street
                    if street2:
                        writevals['street2'] = street2
                    if city:
                        writevals['city'] = city
                    if zip:
                        writevals['zip'] = zip
                    
                    if street or street2 or city or zip:
                        inv_customer.write(writevals)
                        
                partner_invoice_id = inv_customer.id
                delivery_address = ''
                delivery_customer = partner_obj.search([('mobile', '=', delivery_contract)], limit = 1)                
                if not delivery_customer:
                    # create partner delivery address
                    delivery_add_vals = {
                        'name': customer.name,
                        'display_name': customer.name,
                        'parent_id': customer.id,
                        'lang': 'en_US',
                        'active': True,
                        # 'function': 'Order Clerk',
                        'type': 'delivery',
                        'street': kw.get('delivery_address').get('address1', False),
                        'street2': kw.get('delivery_address').get('address2', False),
                        'city': kw.get('delivery_address').get('city', False),
                        'zip': kw.get('delivery_address').get('post_code', False),
                        'mobile': kw.get('delivery_address').get('contact_no', False),
                        'country_id': 19,
                        'is_company': False,
                        'color': 0,
                        'partner_share': True,
                        'commercial_partner_id': customer.id,
                        'commercial_company_name': customer.name,
                        'invoice_warn': 'no-message',
                        'supplier_rank': 0,
                        'customer_rank': 0,
                        'picking_warn': 'no-message',
                        'sale_warn': 'no-message',
                        'purchase_warn': 'no-message',
                        'mobile_customer': False
                    }
                    delivery_customer = partner_obj.create(delivery_add_vals)
                    
                    street = kw.get('delivery_address').get('address1', False)                    
                    street2 = kw.get('delivery_address').get('address2', False)
                    city = kw.get('delivery_address').get('city', False)
                    zip = kw.get('delivery_address').get('post_code', False)                    
                    if street:
                        #delwritevals['street'] = street
                        delivery_address = str(street)
                    if street2:
                        #delwritevals['street2'] = street2
                        delivery_address += ','+ str(street2)
                    if city:
                        #delwritevals['city'] = city
                        delivery_address += ','+ str(city)
                    if zip:
                        #delwritevals['zip'] = zip
                        delivery_address += ','+ str(zip)
                        
                else:
                    delwritevals = {}
                    street = kw.get('delivery_address').get('address1', False)                    
                    street2 = kw.get('delivery_address').get('address2', False)
                    city = kw.get('delivery_address').get('city', False)
                    zip = kw.get('delivery_address').get('post_code', False)
                    
                    if street:
                        delwritevals['street'] = street
                        delivery_address = str(street)
                    if street2:
                        delwritevals['street2'] = street2
                        delivery_address += ','+ str(street2)
                    if city:
                        delwritevals['city'] = city
                        delivery_address += ','+ str(city)
                    if zip:
                        delwritevals['zip'] = zip
                        delivery_address += ','+ str(zip)
                    
                    if street or street2 or city or zip:
                        delivery_customer.write(delwritevals)
                        
                    # delivery_customer.write({
                    #     'street': kw.get('delivery_address').get('address1', False),
                    #     'street2': kw.get('delivery_address').get('address2', False),
                    #     'city': kw.get('delivery_address').get('city', False),
                    #     'zip': kw.get('delivery_address').get('post_code', False)
                    # })
                
                partner_shipping_id = delivery_customer.id
                
                vals = {
                    'partner_id': customer.id,
                    'partner_invoice_id': partner_invoice_id,
                    'partner_shipping_id': partner_shipping_id,
                    'pricelist_id': price_list_bdt.id,
                    'payment_method': kw.get('payment_method', False),
                    'so_for': 'service_order',
                    'delivery_address': delivery_address
                }
                
                order = sale_order_obj.create(vals)

                for product in kw.get('products'):
                    prod = product_obj.search([('id', '=', product.get('product_id'))], limit = 1)
                    sale_order_line_obj.create({
                        'name': _(prod.name),
                        'product_id': prod.id,
                        'product_uom_qty': product.get('quantity'),
                        'price_unit': prod.list_price,
                        'order_id': order.id,
                        'company_id': order.company_id.id,
                    })

                data = {
                    'status': 200, 
                    'response': [
                        {
                            "id": order.id,
                            'order_no': order.name if order.name else None
                        }
                    ], 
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
    
    @http.route('/api/v1/orders', type='json', auth="none", methods=['POST'], csrf=False)
    def get_customer_orders(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"a6d8535f-eacc-4347-8999-cafd91d447d0"}}
        """

        if request.httprequest.method == 'POST':

            partner_obj = request.env['res.partner'].sudo()
            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)

            if customer and customer.customer_access_token == kw.get('access_token'):

                order_obj = request.env['sale.order'].sudo()

                order_rec = order_obj.search([('partner_id', '=', customer.id)], order = 'id desc')
                orders = []
                for rec in order_rec:                    
                    #invoice_address =  str(rec.partner_invoice_id.street)+str(rec.partner_invoice_id.street2)+str(rec.partner_invoice_id.city)+str(rec.partner_invoice_id.zip)
                    #shipping_address = str()+str()+str()+str()
                    vals = {
                        'id': rec.id,
                        'customer': rec.partner_id.name if rec.partner_id.name else None,
                        'order_no': rec.name if rec.name else None,
                        'order_date': rec.date_order if rec.date_order else None,
                        'state': rec.state if rec.state else None,
                        'note': rec.note if rec.note else None,
                        'order_total': rec.amount_total if rec.amount_total else None,
                        'warranty_expiry_date': rec.warranty_expiry_date if rec.warranty_expiry_date else None,
                        'installation_address': {
                            'address1': str(rec.partner_shipping_id.street) if rec.partner_shipping_id.street else None,
                            'address2': str(rec.partner_shipping_id.street2) if rec.partner_shipping_id.street2 else None,
                            'city': str(rec.partner_shipping_id.city) if rec.partner_shipping_id.city else None,
                            'post_code': str(rec.partner_shipping_id.zip) if rec.partner_shipping_id.zip else None,
                            'contact_no': str(rec.partner_shipping_id.mobile) if rec.partner_shipping_id.mobile else None
                        },
                    }

                    # products
                    products = []
                    for line in rec.order_line:
                        products.append({
                            'product_id': line.product_id.id,
                            'name': line.product_id.name if line.product_id.name else None,
                            'quantity': line.product_uom_qty if line.product_uom_qty else None
                        })
                    vals['products'] = products
                    # service schedules
                    ss_obj = request.env['service.schedule'].sudo()
                    sss = ss_obj.search([('order_no', '=', rec.id)])
                    service_schedules = []

                    for ss in sss:
                        ss_vals = {
                            'id': ss.id,
                            'name': ss.name if ss.name else None,
                            'order': ss.order_no.name if ss.order_no.name else None,
                            'service_date': ss.service_date if ss.service_date else None,
                            'technician_name': ss.technician_name.name if ss.technician_name else None,
                            'detail': ss.service_detail if ss.service_detail else None,
                            'state': str(ss.state).title() if ss.state else None,
                            'gdl_zone': ss.gdl_zone.name if ss.gdl_zone else None,
                            'warranty_expiry_date': ss.warranty_expiry_date if ss.warranty_expiry_date else None,
                            'payment_type': str(ss.payment_type).title() if ss.payment_type else None,
                            'customer_remark': ss.customer_remark if ss.customer_remark else None
                        }
                        ss_products = []
                        for line in ss.schedule_line:
                            ss_products.append({
                                'name': line.name.name if line.name else None,
                                'quantity': line.quantity if line.quantity else None
                            })
                        ss_vals['service_products'] = ss_products
                        
                        service_schedules.append(ss_vals)

                    vals['service_schedules'] = service_schedules

                    orders.append(vals)

                data = {
                    'status': 200,
                    'response': orders, 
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
    
    @http.route('/api/v1/shop_list', type='json', auth="none", methods=['POST'], csrf=False)
    def get_shop_list(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"a6d8535f-eacc-4347-8999-cafd91d447d0"}}
        """        
        if request.httprequest.method == 'POST':
            customer_rec = request.env['res.partner'].sudo().search([('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)
            if customer_rec and customer_rec.customer_access_token == kw.get('access_token'):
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

import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)

class Service(http.Controller):

    @http.route('/api/v1/customer/services', type='json', auth="none", methods=['POST'], csrf=False)
    def get_customer_service(self, **kw):
        """
       {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"a6d8535f-eacc-4347-8999-cafd91d447d0", "ss_status":"pending"}}
       #"confirm","incomplete","pending","cancel","done"
        
        """        
        if request.httprequest.method == 'POST':
            partner_obj = request.env['res.partner'].sudo()
            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)
            if customer and customer.customer_access_token == kw.get('access_token'):
                ss_state = kw.get('ss_status')
                #"confirm","incomplete","pending","cancel","done"
                service_obj = request.env['service.schedule'].sudo()
                
                service_rec = service_obj.search([('customer', '=', customer.id),('state', '=', ss_state)])
                services = []
                
                for rec in service_rec:
                    products = []
                    vals = {
                        'id': rec.id,
                        'name': rec.name,
                        'customer': rec.customer.name if rec.customer.name else None,
                        'order_no': rec.order_no.name if rec.order_no else None,
                        'complain_order_no': str(rec.independent_order_sc.name) if rec.independent_order_sc else None,
                        'service_date': rec.service_date if rec.service_date else None,
                        'early_service_reason': rec.early_service_reason if rec.early_service_reason else None,
                        'preferred_schedule': rec.preferred_schedule if rec.preferred_schedule else None,
                        'detail': rec.service_detail if rec.service_detail else None,
                        'technician_name': rec.technician_name.name if rec.technician_name else None,
                        'payment_type': str(rec.payment_type).title() if rec.payment_type else None,
                        'state': str(rec.state).title() if rec.state else None,
                        'order_id': rec.order_no.id if rec.order_no else None,
                        'early_service_from': rec.early_service_from.id if rec.early_service_from else rec.id,
                        'delivery_address': rec.delivery_address
                    }
                    
                    installation_address = {
                        'address1': str(rec.installation_address.street) if rec.installation_address.street else None,
                        'address2': rec.installation_address.street2 if rec.installation_address.street2 else None,
                        'city': rec.installation_address.city if rec.installation_address.city else None,
                        'zip': rec.installation_address.zip if rec.installation_address.zip else None,
                        'mobile': rec.installation_address.mobile if rec.installation_address.mobile else None
                    }
                    vals['installation_address'] = installation_address
                    
                    for line in rec.schedule_line:
                        products.append({
                            # 'product_id': line.name.id,
                            'name': line.name.name if line.name else None,
                            'quantity': line.quantity if line.quantity else None
                        })
                        
                    vals['service_products'] = products
                    
                    # main products
                    main_products = list()
                    for mp in rec.ss_products:
                        mp_vals = {
                            'main_product_id': mp.product.id,
                            'main_product': mp.product.name,
                            'quantity': mp.quantity
                        }
                        main_products.append(mp_vals)
                    vals['main_products'] = main_products

                    # get service feedback
                    feedback = list()
                    feedback_obj = request.env['customer.feedback'].sudo()
                    feedback_rec = feedback_obj.search([('ss_no', '=', rec.id)])

                    for feed_rec in feedback_rec:
                        feed_vals = {
                            'id': feed_rec.id,
                            'rating': feed_rec.rating if feed_rec.rating else None,
                            'comment': feed_rec.comment if feed_rec.comment else None,
                            'customer': feed_rec.customer.name if feed_rec.customer.name else None,
                            # 'order_no': feed_rec.so_no.name if feed_rec.so_no.name else None,
                            'service_no': feed_rec.ss_no.name if feed_rec.ss_no.name else None,
                            'comment_from_service': str(feed_rec.comment_from_service) if feed_rec.comment_from_service else None
                        }
                        feedback.append(feed_vals)
                        
                    vals['feedbacks'] = feedback

                    services.append(vals)

                data = {
                    'status': 200, 
                    'response': services, 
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
    
    @http.route('/api/v1/order/services', type='json', auth="none", methods=['POST'], csrf=False)
    def get_customer_order_services(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"0232212123", "access_token":"asdf232-sew-23sdsd2", "order_id": "15"}}
        
        """

        if request.httprequest.method == 'POST':
            partner_obj = request.env['res.partner'].sudo()

            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)

            if customer and customer.customer_access_token == kw.get('access_token'):

                service_obj = request.env['service.schedule'].sudo()

                service_rec = service_obj.search([('order_no', '=', int(kw.get('order_id')))])
                
                services = []

                for rec in service_rec:
                    products = []
                    vals = {
                        'id': rec.id,
                        'customer': rec.customer.name if rec.customer.name else None,
                        'order_no': rec.order_no.name if rec.order_no.name else None,
                        'service_date': rec.service_date if rec.service_date else None,
                        'early_service_reason': rec.early_service_reason if rec.early_service_reason else None,
                        'preferred_schedule': rec.preferred_schedule if rec.preferred_schedule else None,
                        'detail': rec.service_detail if rec.service_detail else None,
                        'technician_name': rec.technician_name.name if rec.technician_name.name else None,
                        'state': str(rec.state).title() if rec.state else None,
                        'warranty_expiry_date': rec.warranty_expiry_date if rec.warranty_expiry_date else None
                    }
                    
                    for line in rec.schedule_line:
                        products.append({
                            'name': line.name.name if line.name.name else None,
                            'quantity': line.quantity if line.quantity else None
                        })

                    vals['products'] = products

                    services.append(vals)

                data = {
                    'status': 200, 
                    'response': services, 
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

    @http.route('/api/v1/order/feedbacks', type='json', auth="none", methods=['POST'], csrf=False)
    def get_customer_feedback(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"0232212123", "access_token":"asdf232-sew-23sdsd2", "order_id": 3, "service_id": 10}}
        
        """
        if request.httprequest.method == 'POST':
            partner_obj = request.env['res.partner'].sudo()
            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)
            if customer and customer.customer_access_token == kw.get('access_token'):
                sale_order_obj = request.env['sale.order'].sudo()
                
                order_id =''
                if kw.get('order_id'):
                    try:
                        order_id = int(kw.get('order_id'))
                    except:
                        order_id = ''
                
                
                service_obj = request.env['service.schedule'].sudo()                
                service_id = 0
                if kw.get('service_id'):
                    try:
                        service_id = int(kw.get('service_id'))
                    except:
                        service_id = ''
                        
                # if sale_order or service:
                feedback_obj = request.env['customer.feedback'].sudo()
                # feedback_rec = feedback_obj.search([('customer', '=', customer.id)])
                
                domain = []
                if customer:
                    domain.append(('customer', '=', customer.id))
                if order_id:
                    sale_order = sale_order_obj.search([('id', '=', order_id)], limit = 1)
                    if sale_order:              
                        domain.append(('so_no', '=', sale_order.id))
                if service_id:
                    service = service_obj.search([('id', '=', service_id)], limit = 1)
                    if service:
                        domain.append(('ss_no', '=', service.id))
                        
                feedback_rec = feedback_obj.search(domain)
                feedbacks = []
                for rec in feedback_rec:
                    vals = {
                        'id': rec.id,
                        'rating': rec.rating if rec.rating else None,
                        'comment': rec.comment if rec.comment else None,
                        'customer': rec.customer.name if rec.customer.name else None,
                        'order_no': rec.so_no.name if rec.so_no.name else None,
                        'service_no': rec.ss_no.name if rec.ss_no.name else None,
                    }
                    feedbacks.append(vals)
                data = {
                    'status': 200, 
                    'response': feedbacks, 
                    'message': 'Success'
                }
                # else:
                #     data = {
                #         'status': 404,
                #         'response': ['Order/Service does not exists'], 
                #         'message': 'Order/Service does not exists'
                #     }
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
    
    @http.route('/api/v1/feedback/create', type='json', auth="none", methods=['POST'], csrf=False)
    def post_customer_feedback(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"a6d8535f-eacc-4347-8999-cafd91d447d0", "rating":"3", "comment":"comment1", "order_id": "4", "service_id": "10"}}
        
        """

        if request.httprequest.method == 'POST':
            partner_obj = request.env['res.partner'].sudo()
            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)
            if customer and customer.customer_access_token == kw.get('access_token'):
                # check: order and service exists
                """
                sale_order_obj = request.env['sale.order'].sudo()
                sale_order = sale_order_obj.search([('id', '=', int(kw.get('order_id')))])
                if sale_order:
                """
                service_obj = request.env['service.schedule'].sudo()
                service = service_obj.search([('id', '=', int(kw.get('service_id')))])
                if service:
                    feedback_obj = request.env['customer.feedback'].sudo()
                    # create feedback
                    vals = {
                        'rating': kw.get('rating'),
                        'comment': kw.get('comment'),
                        'customer': customer.id,
                        'so_no': kw.get('order_id', None),
                        'ss_no': kw.get('service_id', None)
                    }
                    feedback = feedback_obj.sudo().create(vals)
                    data = {
                        'status': 200, 
                        'response': [
                            {
                                "id": feedback.id
                            }
                        ], 
                        'message': 'Success'
                    }
                else:
                    data = {
                        'status': 404,
                        'response': ['Service does not exists'], 
                        'message': 'Service does not exists'
                    }
                """
                else:
                    data = {
                        'status': 404,
                        'response': ['Order does not exists'], 
                        'message': 'Order does not exists'
                    }
                """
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

    @http.route('/api/v1/complain/create', type='json', auth="public", methods=['POST'], csrf=False)
    def post_customer_complain(self, **kw):
        """
        { "jsonrpc": "2.0", "params": { "mobile": "01842088583", "access_token": "a6d8535f-eacc-4347-8999-cafd91d447d0", 
        "installation_address": { "address1": "Gazipur", "address2": "Gazipur", "city": "Gazipur", "post_code": "1410", "contact_no": "09223233434" },
        "product_problems": { "motor_malfunction": True, "machine_makes_noise": True, "pp_got_dark_black": False, "water_clogged": False, "water_leak": False,
        "tasteless_water": False, "dirty_water": False, "low_water_pressure": False, "bad_smelling_water": False, "filter_needs_to_be_change": False, "circuit_problem": False,
        "low_tank_pressure": False,"excess_wastage_water": False,"address_changing": False,"complain_details": False,"payment_type": "free or paid",
        ,"complain_image1": Image,"complain_image2": Image,"complain_image3": Image,"early_service_from":schedule_id, "product_id":product_id }}        
        """
        if request.httprequest.method == 'POST':
            partner_obj = request.env['res.partner'].sudo()
            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)
            if customer and customer.customer_access_token == kw.get('access_token'):
                complain_obj = request.env['service.schedule'].sudo()
                # create partner installation address
                country_id = 19
                country = request.env['res.country'].sudo().search([('code', '=', 'BD')], limit=1)
                if country:
                    country_id = country[0].id
                
                inst_contact_no = kw.get('installation_address').get('contact_no', False)
                
                
                inst_customer = partner_obj.search([('mobile', '=', inst_contact_no)], limit = 1)
                if not inst_customer:
                    installation_add_vals = {
                        'name': customer.name,
                        'display_name': customer.name,
                        'parent_id': customer.id,
                        'lang': 'en_US',
                        'active': True,
                        # 'function': 'Order Clerk',
                        'type': 'delivery',
                        'street': kw.get('installation_address').get('address1', False),
                        'street2': kw.get('installation_address').get('address2', False),
                        'city': kw.get('installation_address').get('city', False),
                        'zip': kw.get('installation_address').get('post_code', False),
                        'mobile': kw.get('installation_address').get('contact_no', False),
                        'country_id': country_id,
                        'is_company': False,
                        'color': 0,
                        'partner_share': True,
                        'commercial_partner_id': customer.id,
                        'commercial_company_name': customer.name,
                        'invoice_warn': 'no-message',
                        'supplier_rank': 0,
                        'customer_rank': 1,
                        'picking_warn': 'no-message',
                        'sale_warn': 'no-message',
                        'purchase_warn': 'no-message'
                        #'create_uid':2,
                        #'write_uid':2,
                        #'message_attachment_count': 0,
                        #'message_follower_ids': [(0, 0, {'res_model': 'res.partner', 'partner_id': 1, 'subtype_ids': [(6, 0, [1])]})]
                    }
                    #print(installation_add_vals)
                    inst_customer = partner_obj.create(installation_add_vals)
                    inst_customer_id = inst_customer.id
                else:
                    inst_customer_id = inst_customer.id
                
                
                #'type': 'contact',
                
                # installation_add.write({
                #     'street': kw.get('installation_address').get('address1', False),
                #     'street2': kw.get('installation_address').get('address2', False),
                # })
                
                vals = {
                    'customer': customer.id,
                    'installation_address': inst_customer_id,
                    'product_problem1': kw.get('product_problems').get('motor_malfunction', False),
                    'product_problem2': kw.get('product_problems').get('machine_makes_noise', False),
                    'product_problem3': kw.get('product_problems').get('pp_got_dark_black', False),
                    'product_problem4': kw.get('product_problems').get('water_clogged', False),
                    'product_problem5': kw.get('product_problems').get('water_leak', False),
                    'product_problem6': kw.get('product_problems').get('tasteless_water', False),
                    'product_problem7': kw.get('product_problems').get('dirty_water', False),
                    'product_problem8': kw.get('product_problems').get('low_water_pressure', False),
                    'product_problem9': kw.get('product_problems').get('bad_smelling_water', False),
                    'product_problem10': kw.get('product_problems').get('filter_needs_to_be_change', False),
                    'product_problem11': kw.get('product_problems').get('circuit_problem', False),
                    'product_problem12': kw.get('product_problems').get('low_tank_pressure', False),
                    'product_problem13': kw.get('product_problems').get('excess_wastage_water', False),
                    'product_problem14': kw.get('product_problems').get('address_changing', False),
                    'product_problem15': kw.get('product_problems').get('motor_leakage', False),
                    'product_problem16': kw.get('product_problems').get('hot_water_problem', False),
                    'product_problem17': kw.get('product_problems').get('cold_water_problem', False),
                    'product_problem18': kw.get('product_problems').get('wastage_off', False),
                    'product_problem19': kw.get('product_problems').get('low_tank_pressure', False),
                    'product_problem20': kw.get('product_problems').get('uv_problem', False),
                    'product_problem21': kw.get('product_problems').get('machine_light_off', False),
                    'product_problem22': kw.get('product_problems').get('re_installation', False),
                    'product_problem23': kw.get('product_problems').get('installation', False),
                    'product_problem24': kw.get('product_problems').get('extra_pipe', False),
                    
                    'customer_remark': kw.get('complain_details', None),
                    'service_type': 'complain',
                    'complain_from': 'app',
                    'payment_type': kw.get('payment_type', 'paid'),
                    'complain_image1': kw.get('complain_image1', False),
                    'complain_image2': kw.get('complain_image2', False),
                    'complain_image3': kw.get('complain_image3', False),
                    'early_service_from': kw.get('early_service_from', False),
                    # 'early_service_reason': kw.get('early_service_reason', False),
                }
                complain = complain_obj.create(vals)
                main_product_id = kw.get('product_id', False)
                if main_product_id:
                    ssp_obj = request.env['service.schedule.product.line'].sudo()
                    ssp_vals = {
                        'product': main_product_id,
                        'quantity': 1,
                        'state': 'pending',
                        'schedule_id': complain.id
                    }
                    ssp = ssp_obj.sudo().create(ssp_vals)
                data = {
                    'status': 200, 
                    'response': [
                        {
                            "id": complain.id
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
    
    @http.route('/api/v1/customer/complains', type='json', auth="none", methods=['POST'], csrf=False)
    def get_customer_complains(self, **kw):
        """
        {"jsonrpc": "2.0", "params":{"mobile":"01842088583", "access_token":"a6d8535f-eacc-4347-8999-cafd91d447d0"}} 
        """
        if request.httprequest.method == 'POST':
            partner_obj = request.env['res.partner'].sudo()
            customer = partner_obj.search(['&', ('mobile', '=', kw.get('mobile')), ('mobile_customer', '=', True)], limit = 1)
            if customer and customer.customer_access_token == kw.get('access_token'):
                complain_obj = request.env['service.schedule'].sudo()
                complains_rec = complain_obj.search(['&', ('customer', '=', customer.id), ('service_type', '=', 'complain')], order = 'id desc')                
                complains = []
                for complain in complains_rec:
                    installation_address = ""
                    if complain.installation_address:
                        installation_address += complain.installation_address.street if complain.installation_address.street else ''
                        installation_address += ", " + complain.installation_address.street2 if complain.installation_address.street2 else ''
                        installation_address += ", " + complain.installation_address.city if complain.installation_address.city else ''
                        
                    vals = {
                        'id': complain.id,
                        'complain_order_no': str(complain.independent_order_sc.name) if complain.independent_order_sc else None,
                        'customer': complain.customer.name,
                        'installation_address': installation_address,
                        'ref_sales_order': complain.order_no.name if complain.order_no else None,
                        'gdl_zone': complain.gdl_zone.name if complain.gdl_zone else None,
                        'warranty_expiry_date': complain.warranty_expiry_date if complain.warranty_expiry_date else None,
                        'service_mode': complain.payment_type if complain.payment_type else None,
                        'service_date': complain.service_date if complain.service_date else None,
                        'technician_name': complain.technician_name.name if complain.technician_name else None,
                        # 'main_product': 'main product name',
                        # 'problems': 'lots of problems',
                        'complain_detail': complain.customer_remark if complain.customer_remark else None,
                        'image1': complain.complain_image1 if complain.complain_image1 else None,
                        'image2': complain.complain_image2 if complain.complain_image2 else None,
                        'image3': complain.complain_image3 if complain.complain_image3 else None
                    }
                    
                    # main products
                    main_products = list()
                    for mp in complain.ss_products:
                        mp_vals = {
                            'main_product_id': mp.product.id,
                            'main_product': mp.product.name,
                            'quantity': mp.quantity
                        }
                        main_products.append(mp_vals)
                    vals['main_products'] = main_products
                    
                    # product problems
                    problem_list = list()
                    if complain.product_problem1:
                        problem_list.append("Motor Malfunction")
                    if complain.product_problem2:
                        problem_list.append("Machine Makes Noise")
                    if complain.product_problem3:
                        problem_list.append("PP Got Dark/Black")
                    if complain.product_problem4:
                        problem_list.append("Water Clogged")
                    if complain.product_problem5:
                        problem_list.append("Water Leak")
                    if complain.product_problem6:
                        problem_list.append("Tasteless Water")
                    if complain.product_problem7:
                        problem_list.append("Dirty Water")
                    if complain.product_problem8:
                        problem_list.append("Low Water Pressure")
                    if complain.product_problem9:
                        problem_list.append("Bad Smelling Water")
                    if complain.product_problem10:
                        problem_list.append("Filter Needs to be Change")
                    if complain.product_problem11:
                        problem_list.append("Circuit Problem")
                    if complain.product_problem12:
                        problem_list.append("Low Tank Pressure")
                    if complain.product_problem13:
                        problem_list.append("Excess Wastage Water")
                    if complain.product_problem14:
                        problem_list.append("Address Changing")

                    vals['problems'] = problem_list

                    complains.append(vals)
                
                data = {
                    'status': 200,
                    'response': complains, 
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
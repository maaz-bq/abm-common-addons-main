import datetime

from odoo import fields, models, _


# ------------------- Reschedule Service ---------------------
class RescheduleService(models.Model):
    _name = "reschedule.service"
    _description = "Reschedule Service"

    reschedule_date = fields.Date(string='Early/Extra Service Date')
    reschedule_reason = fields.Selection([
        ('customer_is_not_available', 'Customer is Not Available'),
        ('phone_unreachable', 'Phone Unreachable'),
        ('electricity_failure', 'Electricity Failure'),
        ('water_supply_problem', 'Water Supply Problem'),
        ('proper_parts_missing', 'Proper Parts Missing'),
        ], string='Service Failure Reschedule', copy=False, index=True, help="Service Failure Reschedule")

    
    def reschedule_service(self):
        service_obj = self.env['service.schedule'].sudo()
        service_prod_obj = self.env['service.schedule.product.line'].sudo()
        service_line_obj = self.env['service.schedule.line'].sudo()
        
        ss = service_obj.browse(self._context.get('active_ids'))
        # schedule_vals = {
        #     'state': 'cancel',
        #     'reschedule_date': self._context.get('reschedule_date')
        # }
        # ss.write(schedule_vals)
        
        # if ss.order_no:
        #     order_no = ss.order_no.id            
            # ss_reschedule = service_obj.search(['&', ('order_no', '=', ss.order_no.id), ('state', '=', 'pending')], order='id')
            # # today_date = today_date + datetime.timedelta(days=91)
            # early_service_date = datetime.datetime.strptime(self._context.get('reschedule_date'), '%Y-%m-%d').date()
            # reschedule_date = early_service_date
            # for service in ss_reschedule:
            #     reschedule_date = reschedule_date + datetime.timedelta(days=91)
            #     if service.warranty_expiry_date:
            #         if reschedule_date < service.warranty_expiry_date:
            #             ss_vals = {
            #                 'service_date': reschedule_date.strftime('%Y-%m-%d')
            #             }
            #         else:
            #             ss_vals = {
            #                 'payment_type': 'paid',
            #                 'service_date': reschedule_date.strftime('%Y-%m-%d')
            #             }
            #     else:
            #         ss_vals = {
            #             'payment_type': 'paid',
            #             'service_date': reschedule_date.strftime('%Y-%m-%d')
            #         }
            #     service.write(ss_vals)

        #--------------- New server schedule create
        schedule_vals = {
            'customer': ss.customer.id,
            'service_date':self.reschedule_date,
            'service_type': 'rescheduled',
            'order_no': ss.order_no.id if ss.order_no else None,
            'state': 'pending',
            'gdl_zone': ss.gdl_zone.id if ss.gdl_zone else None,
            'installation_address': ss.installation_address.id if ss.installation_address else None,
            'delivery_address': ss.delivery_address,
            'payment_type': 'free',
            'product': ss.product.id if ss.product else None,
            'reschedule_from': ss.reschedule_from.id if ss.reschedule_from else None
        }
        service = service_obj.create(schedule_vals)        
        for ss_prod in ss.ss_products:
            service_prod_obj.create({
                'schedule_id': service.id,
                'product': ss_prod.product.id if ss_prod.product else None,
                'quantity': ss_prod.quantity
            })
            
        for ss_line in ss.schedule_line:
            service_line_obj.create({
                'schedule_id': service.id,
                'product': ss_line.product.id if ss_line.product else None,
                'name': ss_line.name.id if ss_line.name else None,
                'quantity': ss_line.quantity
            })
        
        
        """
        ss.write({
            'service_type': 'rescheduled',
            'state': 'rescheduled',
            'reschedule_reason':  self._context.get('reschedule_reason')
        })
        """
        # reschedule all the pending services
        return True
    
    def x_reschedule_service(self):

        # {'lang': 'en_US', 'tz': 'Asia/Dhaka', 'uid': 2, 'allowed_company_ids': [1], 'active_model': 'service.schedule', 'active_id': 31, 'active_ids': [31], 'reschedule_date': '2020-10-14', 'reschedule_reason': 'electricity_failure'}

        # sp_obj =  self.env['service.package'].sudo()
        # spl_obj =  self.env['service.package.line'].sudo()
        service_obj = self.env['service.schedule'].sudo()
        # service_line_obj = self.env['service.schedule.line'].sudo()

        # ss = service_obj.search([('id', 'in', self._context.get('active_ids'))])
        ss = service_obj.browse(self._context.get('active_ids'))
        schedule_vals = {
            'state': 'cancel',
            'reschedule_date': self._context.get('reschedule_date')
        }
        ss.write(schedule_vals)

        if ss.order_no:
            ss_reschedule = service_obj.search(['&', ('order_no', '=', ss.order_no.id), ('state', '=', 'pending')], order='id')

            # today_date = today_date + datetime.timedelta(days=91)
            early_service_date = datetime.datetime.strptime(self._context.get('reschedule_date'), '%Y-%m-%d').date()
            reschedule_date = early_service_date
            for service in ss_reschedule:
                reschedule_date = reschedule_date + datetime.timedelta(days=91)

                if service.warranty_expiry_date:
                    if reschedule_date < service.warranty_expiry_date:

                        ss_vals = {
                            'service_date': reschedule_date.strftime('%Y-%m-%d')
                        }
                    else:
                        ss_vals = {
                            'payment_type': 'paid',
                            'service_date': reschedule_date.strftime('%Y-%m-%d')
                        }
                else:
                    ss_vals = {
                        'payment_type': 'paid',
                        'service_date': reschedule_date.strftime('%Y-%m-%d')
                    }

                service.write(ss_vals)

        """
        schedule_vals = {
            'customer': ss.partner_id.id,
            'order_no': ss.order_no.id,
            'state': 'pending',
            'gdl_zone': ss.gdl_zone.id,
            'installation_address': ss.installation_address.id,
            'payment_type': 'free',
            'product': ss.product_id.id,
            'reschedule_from': ss.reschedule_from.id

        }

        service = service_obj.create(schedule_vals)

        for ss_line in ss.schedule_line:
            service_line_obj.create({
                'schedule_id': service.id,
                # 'product': sp_prod.id,
                'name': ss_line.name,
                'quantity': ss_line.quantity
            })

        ss.write({
            'service_type': 'rescheduled',
            'state': 'rescheduled',
            'reschedule_reason':  self._context.get('reschedule_reason')
        })
        """
        # reschedule all the pending services
        return True
    
    
    
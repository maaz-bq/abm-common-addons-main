from odoo import models, fields, _
from odoo.exceptions import UserError


class SmsServiceOrder(models.Model):
    _inherit = 'sale.order'
    _description = 'SMS Service Order to Customer'

    sms_service_order_sent = fields.Boolean(string='Sent SMS Service Order', default=False)

    def service_order_sms_notification(self):
        self.write({'sms_service_order_sent': True})

        template_obj = self.env['sms.template.custom'].search([('type', '=', 'service'), ('is_active', '=', True)],
                                                              limit=1)
        if template_obj:
            sms_obj = self.env['sms.outbox.details']

            sms_text = template_obj.sms_format
            cus_name = self.partner_id.name

            service_date = self.reference_ss.service_date.strftime("%d-%b-%Y") if self.reference_ss.service_date else None
            technician_name = self.technician_name.name if self.technician_name.name else ''
            technician_mobile = self.technician_name.mobile_phone if self.technician_name.mobile_phone else ''

            final_sms = sms_text.replace('$customer_name', cus_name).replace('$sale_amount', str(self.amount_total)).replace('$order_no', str(self.name)).replace('$service_date', service_date).replace('$technician_name', technician_name).replace('$technician_mobile', technician_mobile)

            mobile = ''
            if self.partner_id.mobile:
                mobile = self.partner_id.mobile
            else:
                raise UserError(_('Required Customer Mobile No.'))

            sms_data = {'module_name': '9',
                        'source_ref': 'Order: ' + self.name,
                        'mobile_no': self.partner_id.mobile,
                        'msg_body': final_sms,
                        'is_header_sent': template_obj.is_header_sent,
                        'is_footer_sent': template_obj.is_footer_sent,
                        'header_text': template_obj.header_text,
                        'footer_text': template_obj.footer_text
                        }
            sms_obj.sudo().create(sms_data)

        return True
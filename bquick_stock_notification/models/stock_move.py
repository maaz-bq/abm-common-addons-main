import base64
from odoo import models, fields
from datetime import timedelta

import logging

_logger = logging.getLogger(__name__)

class StockMove(models.Model):
    _inherit = 'stock.move'

    alert_sent = fields.Boolean('Low Stock Alert Sent', default=False, copy=False)

    def write(self, vals):
        res = super(StockMove, self).write(vals)

        # Check if stock move is being marked as "Done"
        if 'state' in vals and vals['state'] == 'done':
            moves_to_update = []
            for move in self:
                if move.location_id.send_instant_stock_alerts and not move.alert_sent:
                    try:
                        company_name = self.env.company.name

                        product_ids = self.mapped('product_id')
                        low_stock_products = product_ids.filtered(lambda p: p.minimum_stock_qty > 0 and p.qty_available < p.minimum_stock_qty)

                        if low_stock_products:
                            recipients = move.location_id.stock_alert_recipient_list
                            move._check_low_stock_alert_whatsapp(company_name, low_stock_products, recipients)
                            move._check_low_stock_alert_mail(company_name, low_stock_products, recipients)

                        moves_to_update.append(move.id)
                    except Exception as e:
                        _logger.info("STOCK MOVE ERROR for move %s - %s", move.id, e)

            if moves_to_update:
                self.browse(moves_to_update).write({'alert_sent': True})

        return res

    def _check_low_stock_alert_mail(self, company_name, low_stock_products, recipients):
        """Send a consolidated low stock alert email."""
        recipient_emails = ','.join(recipients.mapped('email'))

        if not recipient_emails:
            return  # No recipients, no emails to send

        # Construct the body for all low-stock products
        product_details = ""
        for product in low_stock_products:
            product_details += f"""
                <p><strong>Product Name:</strong> {product.name}</p>
                <p><strong>Current Stock:</strong> {product.qty_available}</p>
                <p><strong>Minimum Required:</strong> {product.minimum_stock_qty}</p>
                <p>-------------------------</p>
            """

        subject = ""
        if len(low_stock_products) == 1:
            subject = f"Low Stock Alert - {low_stock_products[0].name} Below Minimum Stock"
        else:
            subject = f"Low Stock Alert - {len(low_stock_products)} Products Below Minimum Stock"

        company_name = self.env.company.name

        mail_values = {
            'subject': subject,
            'body_html': f"""
                <p>Dear {company_name} Team,</p>
                <p>The following products are below their minimum stock levels:</p>
                {product_details}
                <p>Please restock ASAP!</p>
            """,
            'email_to': recipient_emails,
        }

        mail = self.env['mail.mail'].create(mail_values)
        scheduled_time = fields.Datetime.now() + timedelta(hours=6, minutes=10)
        mail.write({'scheduled_date': scheduled_time})
        self.env['mail.mail'].send([mail.id])

    def _check_low_stock_alert_whatsapp(self, company_name, low_stock_products, recipients):
        """Send a consolidated low stock alert whatsapp."""
        # Get all users who opted in for stock alerts
        employee_whatsapp_number = recipients.mapped("whatsapp_number")
        employee_whatsapp_number = ["88" + number for number in employee_whatsapp_number if number]

        if not employee_whatsapp_number:
            return  # No recipients

        # Construct the body for all low-stock products
        product_details = ""
        for product in low_stock_products:
            product_details += f"""
                Product Name: {product.name}
                Current Stock: {product.qty_available}
                Minimum Required: {product.minimum_stock_qty}
                -------------------------
            """

        text_message = f"""
                Dear {company_name} Team,
                The following products are below their minimum stock levels:
                {product_details}
                Please restock ASAP!
            """

        messages = []
        for number in employee_whatsapp_number:
            messages.append(
                {
                    "number": number, 
                    "text_message": text_message,   
                }
            )

        self.env["whatsapp.message.sender"].send_multiple_whatsapp_messages(messages)

    def inventory_minimum_stock_report_pdf_binary(self, location_id):
        wizard = self.env['inventory.minimum.stock.report.wizard'].create({
                'product_id': None,
                'location_id': location_id,
            })  
        
        product_id = wizard.product_id
        location_id = wizard.location_id

        # get data from sql
        data = wizard.inventory_minimum_stock_report_sql(product_id, location_id)

        report = self.env.ref('custom_stock.inventory_minimum_stock_report_tmpl')

        pdf_content, _ = report.render_qweb_pdf(wizard.ids, data=data)

        return pdf_content

    def send_whatsapp_message(self):
        locations = self.env['stock.location'].search([('send_weekly_stock_alerts', '=', True)])
        company_name = self.env.company.name

        for location in locations:
            receiver_numbers = location.mapped('stock_alert_recipient_list.whatsapp_number')
            employee_whatsapp_number = [numbers for numbers in receiver_numbers if numbers]
            employee_whatsapp_number = ["88" + number for number in employee_whatsapp_number if number]

            pdf_binary = self.inventory_minimum_stock_report_pdf_binary(location.id)

            messages = []
            for number in employee_whatsapp_number:
                messages.append(
                    {
                        "number": number, 
                        "text_message": f"Here is your weekly stock report for {company_name}.", 
                        "filename": "Inventory Minimum Stock Report - Weekly.pdf", 
                        "pdf_binary": pdf_binary
                        
                    }
                )

            self.env["whatsapp.message.sender"].send_multiple_whatsapp_messages(messages)

    def send_inventory_report_email(self):
        
        locations = self.env['stock.location'].search([('send_weekly_stock_alerts', '=', True)])
        
        company_name = self.env.company.name
        
        for location in locations:
            receiver_emails = location.mapped('stock_alert_recipient_list.email')
            email_addresses = [email for email in receiver_emails if email]
            pdf_binary = self.inventory_minimum_stock_report_pdf_binary(location.id)
            
            if not email_addresses:
                continue
            attachment = self.env['ir.attachment'].create({
                'name': 'Inventory Minimum Stock Report - Weekly.pdf',
                'type': 'binary',
                'datas': base64.b64encode(pdf_binary),
                'res_model': 'res.users',
                'mimetype': 'application/pdf',
            })
            
            mail_values = {
                'subject': 'Weekly Inventory Minimum Stock Report',
                'body_html': f'<p>Hello,<br/>Here is your weekly stock report for {company_name}.</p>',
                'email_to': ','.join(email_addresses),
                'attachment_ids': [(4, attachment.id)],
            }

            self.env['mail.mail'].create(mail_values).send()

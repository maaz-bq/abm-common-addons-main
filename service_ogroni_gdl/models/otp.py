import math
import random

from odoo import api, fields, models, _


class CustomerOTP(models.Model):
    _name = 'customer.otp'
    _description = "Customer OTP"

    name = fields.Char(string='Mobile')
    otp = fields.Char(string='OTP')

    def generate_otp(self, mobile):

        # Declare a digits variable   
        # which stores all digits  
        digits = "0123456789"
        OTP = ""

        # length of password can be chaged 
        # by changing value in range 
        for i in range(6):
            OTP += digits[math.floor(random.random() * 10)]

        customer = self.search([('name', '=', mobile)], limit=1)
        # OTP = "123456"

        if customer:
            vals = {
                'otp': OTP
            }

            customer.sudo().write(vals)
        else:
            # send sms to customer
            # resp.status_code : 200
            # resp = self.send_otp_by_sms(mobile, OTP)

            vals = {
                'name': mobile,
                'otp': OTP
            }

            customer.sudo().create(vals)

        return OTP

    def send_otp_by_sms(self, mobile, OTP):
        """
        
        """

        sms_api_obj = self.env['sms.api'].sudo()

        otp_msg = "Your verification code is-{0} \nGreen Dot Limited".format(OTP)

        resp = sms_api_obj.custom_send_sms_api(mobile, otp_msg)

        return resp

    def delete_otp(self, mobile):

        customer = self.search([('name', '=', mobile)], limit = 1)
        customer.sudo().unlink()
        return True

    def send_custom_sms(self, mobiles, sms_msg):
        """
        Send messages with single concern or multiple concern
        """

        sms_api_obj = self.env['sms.api'].sudo()
        for mobile in mobiles:
            resp = sms_api_obj.custom_send_sms_api(mobile, sms_msg)

        return resp

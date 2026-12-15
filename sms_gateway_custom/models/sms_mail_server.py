from odoo import api, fields, models, _

import requests


class SMSMailServer(models.Model):
    _name = "sms.mail.server"
    _description = "SMS Mail Server"
    _rec_name = "description"
    
    @api.model
    def get_reference_type(self):
        return ['SSL Wireless', 'Route Mobile']

    @api.model
    def _get_mob_no(self):
        user_obj = self.env['res.users'].browse([self._uid])
        return user_obj.mob_number

    @api.model
    def _set_mob_no(self):
        user_obj = self.env['res.users'].browse([self._uid])
        user_obj.write({'mob_number': self.user_mobile_no})
    
    gateway = fields.Selection([
                            ("routemobile", "Route Mobile"),
                            ("boomcast", "Boom Cast")                                
                            ],
                           string="Gateway", required=True, help="""Route Mobile Parameters: urls,username,password,message-type,dlr,source. [destination,message];
                           Boom Cast Parameters: send_urls, user_name, password [destination,message]""")
    
    description = fields.Char(string="Description", required=True)    
    sequence = fields.Integer(string='Priority', help="Default Priority will be 0. Auto SMS will be sent from  priority=0.")
    sms_debug = fields.Boolean(string="Debugging",
                               help="If enabled, the error message of sms gateway will be written to the log file")
    user_mobile_no = fields.Char(string="Mobile No.", help="Eleven digit mobile number with country code(e.g +88)")
    # gateway = fields.Selection('get_reference_type')
    #gateway = fields.Char(string="Gateway", required=True)
    ssl_url = fields.Char(string="URL", widget="url", required=True)
    ssl_user_name = fields.Char(string="User Name", required=True, help="The username of the HTTP account.")
    ssl_password = fields.Char(string="Password", required=True, help = "The password of the HTTP account.")
    
    #-----extra for routemobile
    msg_type = fields.Selection([
                                ("0", "Plain text (GSM 3.38 Character encoding)"),
                                ("1", "Flash (GSM 3.38 Character encoding)"),
                                ("2", "Unicode"),
                                ("3", "Reserved"),
                                ("4", "WAP Push"),
                                ("5", "Plain text (ISO-8859-1 Character encoding)"),
                                ("6", "Unicode Flash"),
                                ("7", "Flash (ISO-8859-1 Character encoding)")
                                ],
                               string="Message Type", help="It indicates the type of message. Values for type include")    
    dlr = fields.Selection([
                            ("0", "No delivery report required"),
                            ("1", "Delivery report required")                                
                            ],
                           string="DLR", help="Indicates whether the client wants delivery report for this message. The values for dlr include:")
    msg_source = fields.Char(string="Source", help="""The source address that should appear in the message.
                                                             Max Length of 18 if numeric.
                                                             Max Length of 11 if alphanumeric.
                                                            To prefix the plus sign (+) to the sender’s address when the message
                                                            is displayed on their cell phone, please prefix the plus sign to your
                                                            sender’s address while submitting the message (note the plus sign
                                                            should be URL encoded). Additional restrictions on this field may be
                                                            enforced by the SMSC.""")    
    #----------
    
    ssl_sid_new = fields.Many2one('sms.mail.sender', string="Sender ID", required=True)
    
    ssl_sid = fields.Selection([("green_dot", "Green Dot"), ("ogroni", "Ogroni"), ("top_ten", "Top Ten")],
                               string="Sender Id", default='ogroni')#not used
    
    
    
    def test_conn_ssl(self):
        self.ensure_one()
        gateway = self.gateway
        mobile_number = self.user_mobile_no

        mob_numbers_list = mobile_number.split(",")
        sms_text = "This is e test SMS, sent from ERP. Test by Ogroni Informatix Limited"
        # data = {
        #     "user": self.ssl_user_name,
        #     "pass": self.ssl_password,
        #     "sid": self.ssl_sid_new,
        # }

        try:
            send_urls = self.ssl_url
            user_name = self.ssl_user_name
            password = self.ssl_password  
            msg_type = self.msg_type          
            dlr = self.dlr
            source = self.msg_source
                        
            mob_no = ''
            
            for mob_no in mob_numbers_list:

                if len(mob_no) >= 13:
                    mob_no = mob_no
                else:
                    tmp_mob = mob_no[-11:]
                    mob_no = str('+88') + str(tmp_mob)
                    # mob_no = str(tmp_mob)
                
                request_url= ''
                if gateway == 'routemobile':
                    request_url = '{0}?username={1}&password={2}&type={3}&dlr={4}&destination={5}&source={6}&message={7}'.format(send_urls, user_name, password, msg_type, dlr, mob_no, source, sms_text)
                elif gateway == 'boomcast':
                    msg_type = 'TEXT'
                    request_url = "{0}&userName={1}&password={2}&MsgType={3}&receiver={4}&message={5}".format(send_urls, user_name, password, msg_type, mob_no, sms_text)
                else:
                    pass
                # numbers = self.format_mobile_numbers(numbers)
                if request_url:
                    resp = requests.post(request_url)
                    response_content = resp._content.decode('utf-8')

        except Exception as e:
            print(e)

        return True


class SmsApi(models.AbstractModel):
    _inherit = 'sms.api'

    """
    @api.model
    def _send_sms(self, numbers, message):

        response = self.custom_send_sms_api(numbers, message)
        status = response.status_code

        sms_response = {
                        'res_id': message.get('res_id'),
                        'state': 'success' if status == 200 else 'server_error',
                        'credit': 1
                        }

        return sms_response
    """

    @api.model
    def _send_sms_batch(self, messages):
        """ Send SMS using IAP in batch mode

        :param messages: list of SMS to send, structured as dict [{
            'res_id':  integer: ID of sms.sms,
            'number':  string: E164 formatted phone number,
            'content': string: content to send
        }]

        :return: return of /iap/sms/1/send controller which is a list of dict [{
            'res_id': integer: ID of sms.sms,
            'state':  string: 'insufficient_credit' or 'wrong_number_format' or 'success',
            'credit': integer: number of credits spent to send this SMS,
        }]

        :raises: normally none
        """

        response_list = list()

        for message in messages:
            number = str('+88') + str(message.get('number'))[-11:]
            sms_text = message.get('content')
            
            response = self.custom_send_sms_api(number, sms_text)
            #status = response.status_code
            state = ''
            if response:
                resList = response.split(':')
                if resList[0] == 'success':
                    state  = 'success'
                else:
                    state  = 'server_error'
            
            response_list.append({
                'res_id': message.get('res_id'),
                'state': state,
                'credit': 1
            })
            
        return response_list
    
    def custom_send_sms_api(self, numbers, message):
        #sms_server = self.env['sms.mail.server'].browse(1)
        sms_server_obj = self.env['sms.mail.server'].search([('sequence', '=', 0)],limit=1)
        if sms_server_obj:
            gateway = sms_server_obj.gateway
            send_urls = sms_server_obj.ssl_url
            user_name = sms_server_obj.ssl_user_name
            password = sms_server_obj.ssl_password
            msg_type = sms_server_obj.msg_type          
            dlr = sms_server_obj.dlr
            source = sms_server_obj.msg_source
            
            #dlr = 1
            #smstype = 'TEXT'
            #source = 'Ogroni'
            
            # numbers = '01673561755|01717782151'
            # numbers = self.format_mobile_numbers(numbers)
            numbers = str('+88') + str(numbers)[-11:]
            
            request_url= ''
            if gateway == 'routemobile':
                request_url = '{0}?username={1}&password={2}&type={3}&dlr={4}&destination={5}&source={6}&message={7}'.format(send_urls, user_name, password, msg_type, dlr, numbers, source, message)
                response = requests.post(request_url)
                result = ''
                if response.status_code == 200:
                    response_content = response._content.decode('utf-8')
                    respList = response_content.split('|')
                    if str(respList[0]) == '1701':
                        result = 'success:' + str(respList[2])
                    else:
                        result = 'failed:ErrorCode '+ str(respList[0])
                else:
                    result = 'failed:server_error'
                    
                return result
            
            elif gateway == 'boomcast':
                msg_type = 'TEXT'
                request_url = "{0}&userName={1}&password={2}&MsgType={3}&receiver={4}&message={5}".format(send_urls, user_name, password, msg_type, numbers, message)
                response = requests.post(request_url)
                result = ''
                if response.status_code == 200:
                    result = 'success:NA'
                else:
                    result = 'failed:server_error'
                    
                return result
            else:
                pass
                
            # if request_url:
            #     resp = requests.post(request_url)
            #     response_content = resp._content.decode('utf-8')
            #     return resp
                
        #request_url = "{0}&userName={1}&password={2}&MsgType={3}&receiver={4}&message={5}".format(send_urls, user_name, password, smstype, numbers, message)
        #resp = requests.post(request_url)
        #response_content = resp._content.decode('utf-8')
        
    def format_mobile_numbers(self, numbers):
        numbers_str = ''
        for number in numbers:
            numbers_str += str(number)[-11:] + "|"

        if numbers_str.endswith("|"):
            numbers_str = numbers_str[:-1]
        
        return numbers_str
        
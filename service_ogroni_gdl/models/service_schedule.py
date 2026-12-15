import datetime
import base64
from num2words import num2words
from odoo import api, fields, models, _, exceptions
from odoo.exceptions import ValidationError


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    parts_label = fields.Many2one('parts.label', string='Parts Label', help='Such as, PP')
    so_for = fields.Selection([
        ('schedule', 'Schedule'),
        ('complain', 'Complain'),
        ('service_order', 'Service Order'),
    ], string='SO for Service', copy=False, index=True, default='', help="SO for Schedule or Complain service")


class SaleOrder(models.Model):
    _inherit = "sale.order"

    warranty_expiry_date = fields.Date(string='Warranty Expiry Date')
    service_created = fields.Boolean(string='Service Created', default=False)
    payment_method = fields.Char(string='Payment Method')
    service_schedules = fields.One2many('service.schedule', 'order_no', string='Service Schedules')
    gdl_zone = fields.Many2one('gdl.zone', string='GDL Zone')
    reference_ss = fields.Many2one('service.schedule', string='Reference SS', ondelete='set null')
    reference_so = fields.Many2one('sale.order', string='Reference SO', ondelete='set null')
    technician_name = fields.Many2one('hr.employee', string='Technician Name', readonly=False)
    eligible_for_warranty = fields.Boolean(string='Eligible for Warranty', default=True)
    eligible_for_free_service = fields.Boolean(string='Eligible for Free Service', default=True)
    brand_set = fields.Boolean(string='Brand Set', default=False)
    partner_mobile = fields.Char(string='Mobile', related='partner_id.mobile')
    partner_secondary_mobile = fields.Char(string='Secondary Mobile', related='partner_id.secondary_mobile')
    service_products = fields.One2many(string='Service Products', related='reference_ss.ss_products')
    product_problem1 = fields.Boolean(string='Motor Malfunction', default=False,
                                      related='reference_ss.product_problem1')
    product_problem2 = fields.Boolean(string='Machine Makes Noise', default=False,
                                      related='reference_ss.product_problem2')
    product_problem3 = fields.Boolean(string='PP Got Dark/Black', default=False,
                                      related='reference_ss.product_problem3')
    product_problem4 = fields.Boolean(string='Water Clogged', default=False, related='reference_ss.product_problem4')
    product_problem5 = fields.Boolean(string='Water Leak', default=False, related='reference_ss.product_problem5')
    product_problem6 = fields.Boolean(string='Tasteless Water', default=False, related='reference_ss.product_problem6')
    product_problem7 = fields.Boolean(string='Dirty Water', default=False, related='reference_ss.product_problem7')
    product_problem8 = fields.Boolean(string='Low Water Pressure', default=False,
                                      related='reference_ss.product_problem8')
    product_problem9 = fields.Boolean(string='Bad Smelling Water', default=False,
                                      related='reference_ss.product_problem9')
    product_problem10 = fields.Boolean(string='Filter Needs to be Change', default=False,
                                       related='reference_ss.product_problem10')
    product_problem11 = fields.Boolean(string='Circuit Problem', default=False,
                                       related='reference_ss.product_problem11')
    product_problem12 = fields.Boolean(string='Low Tank Pressure', default=False,
                                       related='reference_ss.product_problem12')
    product_problem13 = fields.Boolean(string='Excess Wastage Water', default=False,
                                       related='reference_ss.product_problem13')
    product_problem14 = fields.Boolean(string='Address Changing', default=False, related='reference_ss.product_problem14')

    product_problem15 = fields.Boolean(string='Motor leakage', default=False , related='reference_ss.product_problem15')
    product_problem16 = fields.Boolean(string='Hot water problem', default=False, related='reference_ss.product_problem16')
    product_problem17 = fields.Boolean(string='Cold water problem', default=False, related='reference_ss.product_problem17')
    product_problem18 = fields.Boolean(string='Wastage off', default=False, related='reference_ss.product_problem18')
    product_problem19 = fields.Boolean(string='Low tank pressure', default=False, related='reference_ss.product_problem19')
    product_problem20 = fields.Boolean(string='UV problem', default=False, related='reference_ss.product_problem20')
    product_problem21 = fields.Boolean(string='Machine light off', default=False, related='reference_ss.product_problem21')
    product_problem22 = fields.Boolean(string='Re-Installation', default=False, related='reference_ss.product_problem22')
    product_problem23 = fields.Boolean(string='Installation', default=False, related='reference_ss.product_problem23')
    product_problem24 = fields.Boolean(string='Extra pipe', default=False, related='reference_ss.product_problem24')

    technician_service_order_location_id = fields.One2many('technician.service.order.location', 'so_order_id',
                                                           string='Technician Service Order Location')
    so_start_address = fields.Char(string='Start Address', compute='_get_so_location', ondelete='set null')
    so_end_address = fields.Char(string='End Address', compute='_get_so_location', ondelete='set null')
    so_start_time = fields.Char(string='Start Time', compute='_get_so_location', ondelete='set null')
    so_end_time = fields.Char(string='End Time', compute='_get_so_location', ondelete='set null')
    payment_type = fields.Selection([
        ('free', 'Free'),
        ('paid', 'Paid'),
    ], string='Service Mode', index=True, default='')
    so_for = fields.Selection([
        ('schedule', 'Schedule'),
        ('complain', 'Complain'),
        ('service_order', 'Service Order'),
    ], string='SO for Service', copy=False, index=True, default='', help="SO for Schedule or Complain service")

    def action_service_time(self):
        tree_view = self.env.ref('service_ogroni_gdl.view_technician_so_location_tree')
        return {
            'name': _('Service Time'),
            'view_mode': 'tree',
            'res_model': 'technician.service.order.location',
            'views': [(tree_view.id, 'tree')],
            'domain': [('technician_id', '=', self.technician_name.id), ('so_order_id', '=', self.id)],
            'type': 'ir.actions.act_window',
        }

    def _get_so_location(self):
        for loc in self:
            if loc.id == loc.technician_service_order_location_id.so_order_id:
                loc.update({
                    'so_start_address': loc.technician_service_order_location_id.so_start_address,
                    'so_end_address': loc.technician_service_order_location_id.so_end_address,
                    'so_start_time': loc.technician_service_order_location_id.so_start_time,
                    'so_end_time': loc.technician_service_order_location_id.so_end_time,
                })
            else:
                loc.update({
                    'so_start_address': '',
                    'so_end_address': '',
                    'so_start_time': '',
                    'so_end_time': '',
                })

    def brand_set_confirm(self):

        self.write({'brand_set': True})

        return True

    def create_service_schedule(self):

        # check gdl zone is defined
        if self.gdl_zone:
            parts_obj = self.env['parts.label'].sudo()
            sp_obj = self.env['service.package'].sudo()
            spl_obj = self.env['service.package.line'].sudo()
            service_obj = self.env['service.schedule'].sudo()
            service_line_obj = self.env['service.schedule.line'].sudo()
            service_product_line_obj = self.env['service.schedule.product.line'].sudo()
            main_products_list = list()
            ss_list = list()

            today_date = datetime.datetime.now()
            ss_line_dict = dict()
            for product in self.order_line:

                sp_product = sp_obj.search([('name', '=', product.product_id.id)])

                if sp_product:
                    main_products_list.append({
                        'product_id': product.product_id.id,
                        'name': product.product_id.name,
                        'quantity': product.product_uom_qty
                    })

                # create hash map of service packages
                for sp_prod in sp_product.package_line:

                    """
                    if sp_prod.serial in ss_line_dict:
                        ss_line_dict[sp_prod.serial].append(sp_prod.product_label.id)
                    else:
                        ss_line_dict[sp_prod.serial] = list()
                        ss_line_dict[sp_prod.serial].append(sp_prod.product_label.id)
                    """
                    if sp_prod.serial in ss_line_dict:
                        # ss_line_dict[sp_prod.serial].append(sp_prod.id)

                        if sp_prod.product_label.id in ss_line_dict[sp_prod.serial]:

                            prev_qty = ss_line_dict[sp_prod.serial][sp_prod.product_label.id]
                            ss_line_dict[sp_prod.serial][sp_prod.product_label.id] = prev_qty + product.product_uom_qty
                        else:
                            ss_line_dict[sp_prod.serial][sp_prod.product_label.id] = product.product_uom_qty

                    else:
                        # ss_line_dict[sp_prod.serial] = list()
                        # ss_line_dict[sp_prod.serial].append(sp_prod.id)

                        ss_line_dict[sp_prod.serial] = dict()
                        if sp_prod.product_label.id in ss_line_dict[sp_prod.serial]:
                            prev_qty = ss_line_dict[sp_prod.serial][sp_prod.product_label.id]
                            ss_line_dict[sp_prod.serial][sp_prod.product_label.id] = prev_qty + product.product_uom_qty
                        else:
                            ss_line_dict[sp_prod.serial] = {
                                sp_prod.product_label.id: product.product_uom_qty
                            }

            # create service schedules
            for ss in ss_line_dict:

                schedule_vals = {
                    'customer': self.partner_id.id,
                    'order_no': self.id,
                    'service_date': today_date.strftime('%Y-%m-%d'),
                    'state': 'pending',
                    'gdl_zone': self.gdl_zone.id,
                    'installation_address': self.partner_shipping_id.id,
                    'delivery_address': self.delivery_address,
                    'payment_type': 'free',
                    'service_type': 'scheduled'
                    # 'product': product.product_id.id

                }

                service = service_obj.create(schedule_vals)
                ss_list.append(service.id)

                # create service products
                for mp in main_products_list:
                    sp_line_vals = {
                        'schedule_id': service.id,
                        'product': mp['product_id'],
                        'quantity': mp['quantity'],
                    }

                    service_product_line_obj.create(sp_line_vals)

                # schedule line
                for line_cr in ss_line_dict[ss]:
                    parts = parts_obj.browse([line_cr])

                    sp_line_vals = {
                        'schedule_id': service.id,
                        'name': parts.id,
                        'quantity': ss_line_dict[ss][line_cr]
                    }

                    service_line_obj.create(sp_line_vals)

                """
                # k = ['Installation']
                for line in spl_obj.browse(ss_line_dict[k]):
                    service_line_obj.create({
                        'schedule_id': service.id,
                        # 'product': sp_prod.id,
                        'name': line.product_label.id,
                        'quantity': line.quantity
                    })
                """
                today_date = today_date + datetime.timedelta(days=91)

            sp_created = {
                'service_created': True,
                'warranty_expiry_date': today_date.strftime('%Y-%m-%d'),
                'so_for': 'schedule'
            }

            self.write(sp_created)

            # update warranty expiry date in all services schedules
            services = service_obj.browse(ss_list)
            for service in services:
                service.write({'warranty_expiry_date': today_date.strftime('%Y-%m-%d')})

        else:
            raise exceptions.ValidationError(_('Please Select GDL Zone!!!'))

        return True

    def create_complaint(self):

        context = dict(self.env.context or {})

        service_obj = self.env['service.schedule'].sudo()
        service_product_line_obj = self.env['service.schedule.product.line'].sudo()

        # 'paid' if self.date_order < datetime.datetime.now().date() else 

        schedule_vals = {
            'customer': self.partner_id.id,
            'order_no': self.id,
            'state': 'pending',
            'gdl_zone': self.gdl_zone.id,
            'installation_address': self.partner_shipping_id.id,
            'payment_type': 'free',
            'service_type': 'complain',
            'warranty_expiry_date': self.warranty_expiry_date
        }

        service = service_obj.create(schedule_vals)

        # create service products
        for product in self.order_line:
            sp_line_vals = {
                'schedule_id': service.id,
                'product': product.product_id.id,
                'quantity': product.product_uom_qty
            }

            service_product_line_obj.create(sp_line_vals)

        # return True
        return {
            'name': 'Service Schedule',
            'view_type': 'form',
            'view_mode': 'form',
            'view_id': self.env.ref('service_ogroni_gdl.view_service_schedule_form').id,
            'res_model': 'service.schedule',
            'context': context,
            'type': 'ir.actions.act_window',
            'res_id': service.id,
            'target': 'new',
        }

    def print_pdf_report(self):
        sql = """select * from service_schedule where id = %s"""
        self._cr.execute(sql, [self.reference_ss.id])
        ss_data = self.env.cr.dictfetchall()

        order_line_list = []
        for data in self.order_line:
            if len(data.tax_id) < 1:
                tax_value = 0
            else:
                tax_amount = 0
                for taxrow in data.tax_id:
                    tax_amount += taxrow.amount

                calculate_tax_sum = data.price_subtotal * tax_amount
                calculate_tax_total = calculate_tax_sum / 100
                tax_value = calculate_tax_total

            vals = {
                'description': data.name,
                'unit_price': data.price_unit,
                'quantity': data.product_uom_qty,
                'tax': tax_value,
                'total_price': data.price_total
            }
            order_line_list.append(vals)

        ss_line_list = []
        for data in self.reference_ss.ss_products:
            vals = {
                'product': data.product.name,
                'quantity': data.quantity
            }
            ss_line_list.append(vals)
        amount_in_word = num2words(self.amount_total)

        total = self.amount_total
        untaxed = self.amount_untaxed
        zeros = '.2f'
        amount_total = f"{total:,{zeros}}"
        amount_untaxed = f"{untaxed:,{zeros}}"
        data = {
            'model': "sale.order",
            'form': self.read()[0],
            'csr': order_line_list,
            'ss_data': ss_data[0],
            'ss_list': ss_line_list,
            'cus_name': self.partner_id.name,
            'street': self.partner_id.street,
            'street2': self.partner_id.street2,
            'partner_code': self.partner_id.partner_code,
            'city': self.partner_id.city,
            'cus_zip': self.partner_id.zip,
            'mobile': self.partner_id.mobile,
            'email': self.partner_id.email,
            'partner_shipping_name': self.partner_shipping_id.name,
            'partner_shipping_street': self.partner_shipping_id.street,
            'partner_shipping_id_street2': self.partner_shipping_id.street2,
            'partner_shipping_id_city': self.partner_shipping_id.city,
            'partner_shipping_id_zip': self.partner_shipping_id.zip,
            'partner_shipping_id_mobile': self.partner_shipping_id.mobile,
            'partner_shipping_id_email': self.partner_shipping_id.email,
            'order_id_name': self.name,
            'payment_type': self.payment_method,
            'service_type': self.so_for,
            'technician_name': self.technician_name.name,
            'date_order': self.date_order,
            'origin': self.origin,
            'partner_Code': self.partner_id.ref,
            'reference': self.reference,
            'reference_ss': self.reference_ss.name,
            'amount_untaxed': amount_untaxed,
            'amount_tax': format(self.amount_tax, ".2f"),
            'tax': self.amount_tax,
            'amount_total': amount_total,
            'comment': self.note,
            'amount_in_word': amount_in_word.capitalize(),
            'user_name': self.create_uid.name,
            'sl_no': len(order_line_list),
            'delivery_address': self.delivery_address,
            'secondary_mobile_no': self.partner_secondary_mobile
        }

        return self.env.ref('service_ogroni_gdl.ss_pdf_report').with_context(
            landscape=False).report_action(self, data=data)


class InstallationAddress(models.Model):
    _name = "installation.address"
    _description = "Installation Address"

    address_change_reason = fields.Text(string='Address Change Reason')
    state = fields.Selection([
        ('pending', 'Pending'),
        ('done', 'Done'),
        ('changed', 'Changed'),
        ('cancel', 'Cancelled'),
    ], string='Status', copy=False, index=True, tracking=3, default='pending')


class ServiceSchedule(models.Model):
    _name = "service.schedule"
    _description = "Service Schedule"
    _order = 'service_date desc'

    name = fields.Char(string='Service Number')
    customer = fields.Many2one('res.partner', string='Customer', help='Select to view customer details')
    installation_address = fields.Many2one('res.partner', string='Installation Address')
    delivery_address = fields.Text(string='Delivery Address', size=100)
    warranty_expiry_date = fields.Date(string='Warranty Expiry Date')
    customer_type = fields.Selection(selection=[
        ('retail', 'Retail Customer'),
        ('distributor', 'Distributor/Reseller'),
        ('corporate', 'Corporate Customer'),
        ('vendor', 'Vendor/Supplier'),
    ], string='Type', store=True, index=True)
    order_no = fields.Many2one('sale.order', string='Ref. Sales Order', ondelete='set null')
    service_date = fields.Date(string='Service Date')
    early_service_reason = fields.Char(string='Early Service Reason')
    early_service_from = fields.Many2one('service.schedule', string='Early Service From', help='Early Service From')
    reschedule_from = fields.Many2one('service.schedule', string='Reschedule From', help="Reschedule From")
    reschedule_date = fields.Date(string='Early Service Date')
    incomplete_reason = fields.Selection([
        ('technician_not_available', 'Technician Not Available'),
        ('customer_is_not_available', 'Customer Not Available'),
        ('phone_unreachable', 'Phone Unreachable'),
        ('electricity_failure', 'Electricity Failure'),
        ('water_supply_problem', 'Water Supply Problem'),
        ('proper_parts_missing', 'Proper Parts Missing'),
        ('technician_is_not_available', 'Technician is Not Available'),
    ], string='Incomplete Reason', copy=False, index=True, help="Incomplete Reason")
    preferred_schedule = fields.Datetime(string='Preferred Schedule', help='Preferred Schedule Date and Time')
    customer_remark = fields.Text(string='Complain Details', help="Write the problems in details")
    service_detail = fields.Text(string='Service Dept. Remarks', help="Service Dept. Remarks")
    product = fields.Many2one('product.product', string='Product', help="Main Product")
    ss_products = fields.One2many('service.schedule.product.line', 'schedule_id',
                                  string='Schedule Schedule Product Line', copy=True, auto_join=True)
    schedule_line = fields.One2many('service.schedule.line', 'schedule_id', string='Schedule Lines', copy=True,
                                    auto_join=True)
    technician_name = fields.Many2one('hr.employee', string='Technician Name', readonly=False)
    co_technician = fields.Char(string='Co-Technician')
    gdl_zone = fields.Many2one('gdl.zone', string='GDL Zone')
    
    product_problem1 = fields.Boolean(string='Motor Malfunction', default=False)
    product_problem2 = fields.Boolean(string='Machine Makes Noise', default=False)
    product_problem3 = fields.Boolean(string='PP Got Dark/Black', default=False)
    product_problem4 = fields.Boolean(string='Water Clogged', default=False)
    product_problem5 = fields.Boolean(string='Water Leak', default=False)
    product_problem6 = fields.Boolean(string='Tasteless Water', default=False)
    product_problem7 = fields.Boolean(string='Dirty Water', default=False)
    product_problem8 = fields.Boolean(string='Low Water Pressure', default=False)
    product_problem9 = fields.Boolean(string='Bad Smelling Water', default=False)
    product_problem10 = fields.Boolean(string='Filter Needs to be Change', default=False)
    product_problem11 = fields.Boolean(string='Circuit Problem', default=False)
    product_problem12 = fields.Boolean(string='Low Tank Pressure', default=False)
    product_problem13 = fields.Boolean(string='Excess Wastage Water', default=False)
    product_problem14 = fields.Boolean(string='Address Changing', default=False)
    product_problem15 = fields.Boolean(string='Motor leakage', default=False)
    product_problem16 = fields.Boolean(string='Hot water problem', default=False)
    product_problem17 = fields.Boolean(string='Cold water problem', default=False)
    product_problem18 = fields.Boolean(string='Wastage off', default=False)
    product_problem19 = fields.Boolean(string='Low tank pressure', default=False)
    product_problem20 = fields.Boolean(string='UV problem', default=False)
    product_problem21 = fields.Boolean(string='Machine light off', default=False)
    product_problem22 = fields.Boolean(string='Re-Installation', default=False)
    product_problem23 = fields.Boolean(string='Installation', default=False)
    product_problem24 = fields.Boolean(string='Extra pipe', default=False)
    complain_image1 = fields.Image(required=False, string='Complain Image1')
    complain_image2 = fields.Image(required=False, string='Complain Image2')
    complain_image3 = fields.Image(required=False, string='Complain Image3')
    send_to_customer = fields.Boolean(string='SMS Sent to Customer', default=False)
    independent_order_sc = fields.Many2one('sale.order', string='Independent Schedule or Complain Order',
                                           ondelete='set null')
    confirm_date = fields.Datetime(string='Confirm Time')
    done_date = fields.Datetime(string='Done Time')
    
    start_dtime = fields.Datetime(string='Start Time')
    end_dtime = fields.Datetime(string='End Time')
    
    complain_ref = fields.Many2one('service.schedule', string='Complain Ref', ondelete='set null')
    payment_type = fields.Selection([
        ('free', 'Free'),
        ('paid', 'Paid'),
    ], string='Service Mode', index=True, default='')
    service_type = fields.Selection([
        ('scheduled', 'Schedule'),
        ('rescheduled', 'Rescheduled'),
        ('complain', 'Complain'),
    ], string='Service Type', copy=False, index=True, default='complain')
    complain_from = fields.Selection([
        ('erp', 'ERP'),
        ('app', 'App'),
    ], string='Complain Source', copy=False, index=True, default='erp')
    state = fields.Selection([
        ('requested', 'Requested'),
        ('pending', 'Pending'),
        ('confirm', 'Confirm'),
        ('rescheduled', 'Rescheduled'),
        ('incomplete', 'Incomplete'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ], string='Status', copy=False, index=True, default='pending')


    def mark_as_complete(self):

        self.write({
            'done_date': datetime.datetime.now(),
            'state': 'done'
        })

        return True

    def reset_technician(self):

        # complain
        if self.independent_order_sc:
            if self.independent_order_sc.state == 'draft':
                # technician update
                self.independent_order_sc.write({
                    'technician_name': self.technician_name.id
                })
            else:
                raise exceptions.ValidationError(
                    _('Technician can not be changed. Service Order is not in Draft state!!!'))
        else:
            so_obj = self.env['sale.order'].sudo()
            so = so_obj.search([('reference_ss', '=', self.id)])

            if so.state == 'draft':
                so.write({
                    'technician_name': self.technician_name.id
                })
            else:
                raise exceptions.ValidationError(
                    _('Technician can not be changed. Service Order is not in Draft state!!!'))

        return True

    def write(self, vals):

        if self.state == 'confirm' and len(vals) == 1 and 'technician_name' in vals:
            if self.independent_order_sc:
                if self.independent_order_sc.state == 'draft':
                    # technician update
                    res = super(ServiceSchedule, self).write(vals)
                    return res
                else:
                    raise exceptions.ValidationError(
                        _('Technician can not be changed. Service Order is not in Draft state!!!'))
            else:
                so_obj = self.env['sale.order'].sudo()
                so = so_obj.search([('reference_ss', '=', self.id)])

                if so.state == 'draft':
                    res = super(ServiceSchedule, self).write(vals)
                    return res
                else:
                    raise exceptions.ValidationError(
                        _('Technician can not be changed. Service Order is not in Draft state!!!'))
        else:
            return super(ServiceSchedule, self).write(vals)

    @api.onchange('customer')
    def onchange_customer(self):
        # super(SaleOrder, self).onchange_partner_id()
        self.installation_address = self.customer.id

    @api.depends('gdl_zone')
    def _zone_technician(self):
        # , compute='_zone_technician', readonly=False
        hr_obj = self.env['hr.employee'].sudo()
        result = []
        for line in self.gdl_zone.technician_line:
            technician = hr_obj.search([('id', '=', line.hr_employee.id)])
            result.append(technician)

        self.technician_name = result

        return self.technician_name

    @api.model
    def create(self, vals):
        # generate service schedule number
        service_schedule = super(ServiceSchedule, self).create(vals)
        service_schedule["name"] = "SS0" + str(service_schedule.id)
        return service_schedule

    def send_to_tech_notification(self):
        return True

    def send_to_customer_notification(self):
        self.write({'send_to_customer': True})
        service_date = self.service_date.strftime("%d-%b-%Y") if self.service_date else None
        msg_text = "Service request has been received successfully. \nService Schedule no.: {0}. \nService Date: {1}, \nSincerely, \nService Team, Green Dot Ltd.".format(
            self.name, service_date)
        sms_obj = self.env['sms.api'].sudo()
        sms_obj.custom_send_sms_api(self.customer.mobile, msg_text)
        return True

    def service_schedule_confirm(self):
        # ------------ create Sales Order
        if self.customer and self.installation_address and self.gdl_zone:
            if self.service_date:
                if self.technician_name:                    
                    so_obj = self.env['sale.order'].sudo()
                    so_line_obj = self.env['sale.order.line'].sudo()
                    
                    main_product = self.ss_products
                    """
                    for ss_p in self.ss_products:
                        if not ss_p.product:
                            main_product = False
                    """
                    if main_product:
                        parts_set = self.schedule_line

                        """
                        for line in self.schedule_line:
                            if not line.name:
                                product_set = False
                        """
                        if parts_set:
                            order = self.order_no
                            so_vals = {
                                'partner_id': self.order_no.partner_id.id if order else self.customer.id,
                                'partner_invoice_id': self.order_no.partner_invoice_id.id if order else self.installation_address.id,
                                'partner_shipping_id': self.order_no.partner_shipping_id.id if order else self.installation_address.id,
                                'date_order': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                                'pricelist_id': self.order_no.pricelist_id.id if order else self.customer.property_product_pricelist.id,
                                'service_created': True,
                                'warranty_expiry_date': self.order_no.warranty_expiry_date if order else False,
                                'so_for': 'service_order',
                                'delivery_address': self.delivery_address,
                                'gdl_zone': self.gdl_zone.id,
                                'payment_type': self.payment_type,
                                'state': 'draft',
                                'reference_ss': self.id,
                                'reference_so': self.order_no.id if order else False,
                                'technician_name': self.technician_name.id
                            }
                            if self.payment_type == 'paid':
                                so_vals['eligible_for_free_service'] = False
                                
                            so = so_obj.create(so_vals)
                            
                            # search sample service product
                            # product_obj = self.env['product.product'].sudo()
                            # dummy_product = product_obj.search([('name', '=', 'Select Parts')], limit=1)
                            
                            for line in self.schedule_line:
                                # if line.product:
                                if line.name.product_id:
                                    product_id = line.name.product_id.id
                                    name = line.name.product_id.name
                                    product_uom = line.name.product_id.uom_id.id
                                    price_unit = line.name.product_id.list_price
                                else:
                                    raise ValidationError(_('Service product need to assign to the parts settings: %s') % line.name.display_name)
                                    
                                so_line_vals = {
                                    'order_id': so.id,
                                    'parts_label': line.name.id,
                                    # 'product_id': line.product.id,
                                    'product_id': product_id,
                                    # 'name': line.product.product_tmpl_id.name,
                                    'name': name,
                                    'product_uom_qty': line.quantity,
                                    'qty_delivered': 1,
                                    # 'product_uom': line.product.product_tmpl_id.uom_id.id,
                                    'product_uom': product_uom,
                                    # 'price_unit': line.product.product_tmpl_id.list_price
                                    'price_unit': price_unit,
                                    'so_for': 'service_order'
                                }
                                so_line_obj.create(so_line_vals)

                            ss_vals = {
                                'state': 'confirm',
                                'confirm_date': datetime.datetime.now()
                            }
                            
                            if not order:
                                ss_vals['independent_order_sc'] = so.id
                            self.write(ss_vals)

                            # main product line confirm
                            for ss_p in self.ss_products:
                                ss_p.write({'state': 'confirm'})

                            # schedule line confirm
                            for line in self.schedule_line:
                                line.write({'state': 'confirm'})

                        else:
                            raise exceptions.ValidationError(_('Parts are not set!!!'))

                    else:
                        raise exceptions.ValidationError(_('Main Products are not set!!!'))

                else:
                    raise exceptions.ValidationError(_('Please Select Technician, before confirm!!!'))

            else:
                raise exceptions.ValidationError(_('Please Provide Service Date, before confirm!!!'))

        else:
            raise exceptions.ValidationError(
                _('Must need Customer and Installation Address and GDL Zone before confirm!!!'))

        # create 4 paid schedules
        # ref_so = ''
        # independent_order_sc = None
        # order_no = None
        #
        # # customer has pending schedule
        # if self.order_no:
        #     ref_so = self.search([('order_no', '=', self.order_no.id), ('state', '=', 'pending')])
        # elif self.independent_order_sc and self.complain_ref:
        #     ref_so = self.search(['&', ('complain_ref', '=', self.complain_ref.id), ('state', '=', 'pending')])
        # # ref_so = self.search(['&', ('customer', '=', self.customer.id), ('state', '=', 'pending')])
        #
        # if not ref_so:
        #     # today_date = today_date + datetime.timedelta(days=91)
        #     service_date = self.service_date
        #     for i in range(4):
        #         new_service_date = service_date + datetime.timedelta(days=91)
        #         ss_vals = {
        #             'customer': self.customer.id,
        #             'installation_address': self.installation_address.id,
        #             'order_no': self.order_no.id if self.order_no else None,
        #             # 'complain_ref': self.complain_ref.id if self.complain_ref else None,
        #             'complain_from': self.complain_from,
        #             'warranty_expiry_date': self.warranty_expiry_date,
        #             'payment_type': 'paid',
        #             'service_date': new_service_date,
        #             'service_type': self.service_type,
        #             'gdl_zone': self.gdl_zone.id if self.gdl_zone else None
        #         }
        #         ss = self.create(ss_vals)
        #
        #         if self.service_type == 'complain':
        #             ss.write({
        #                 'complain_ref': self.id
        #             })
        #
        #         service_date = new_service_date
        #
        #         # main product
        #         ss_products_obj = self.env['service.schedule.product.line'].sudo()
        #         for ss_p in self.ss_products:
        #             ss_p_vals = {
        #                 'schedule_id': ss.id,
        #                 'product': ss_p.product.id,
        #                 'quantity': ss_p.quantity,
        #                 'state': 'pending'
        #             }
        #             ss_products_obj.create(ss_p_vals)

                # Schedule Lines (not used)
                # """
                # ss_line_obj = self.env['service.schedule.line'].sudo()
                # for line in self.schedule_line:
                #     ss_l_vals = {
                #         'schedule_id': ss.id,
                #         'name': line.name.id,
                #         'quantity': line.quantity,
                #         'state': 'pending'
                #     }
                #     ss_line_obj.create(ss_l_vals)
                # """

        # update all next main products if changes
        sscheduless = None
        if self.order_no:
            sscheduless = self.search([('order_no', '=', self.order_no.id), ('state', '=', 'pending'),
                                       ('service_date', '>', self.service_date.strftime('%Y-%m-%d'))])
        else:
            sscheduless = self.search(
                [('customer', '=', self.customer.id), ('service_type', '=', 'complain'), ('state', '=', 'pending'),
                 ('service_date', '>', self.service_date.strftime('%Y-%m-%d'))])

        if sscheduless:
            mp_list = []
            for mp in self.ss_products:
                mp_list.append({
                    # 'schedule_id': mp.schedule_id.id,
                    'product': mp.product.id,
                    'quantity': mp.quantity,
                    'state': 'pending'
                })

            for ss in sscheduless:
                # unlink previous products
                ss.ss_products.unlink()
                # add new products
                ssp_line_obj = self.env['service.schedule.product.line'].sudo()
                for mp in mp_list:
                    mp['schedule_id'] = ss.id
                    ssp_line_obj.create(mp)

        return True
    
    def create_new_schedule(self):
        # create 4 paid schedules
        ref_so = ''
        independent_order_sc = None
        order_no = None
        
        # customer has pending schedule
        if self.order_no:
            ref_so = self.search([('order_no', '=', self.order_no.id), ('state', '=', 'pending')])
        elif self.independent_order_sc and self.complain_ref:
            ref_so = self.search(['&', ('complain_ref', '=', self.complain_ref.id), ('state', '=', 'pending')])
        # ref_so = self.search(['&', ('customer', '=', self.customer.id), ('state', '=', 'pending')])
        
        if not ref_so:
            # today_date = today_date + datetime.timedelta(days=91)
            service_date = self.service_date
            for i in range(4):
                new_service_date = service_date + datetime.timedelta(days=91)
                ss_vals = {
                    'customer': self.customer.id,
                    'installation_address': self.installation_address.id,
                    'delivery_address': self.delivery_address,
                    'order_no': self.order_no.id if self.order_no else None,
                    # 'complain_ref': self.complain_ref.id if self.complain_ref else None,
                    'complain_from': self.complain_from,
                    'warranty_expiry_date': self.warranty_expiry_date,
                    'payment_type': 'paid',
                    'service_date': new_service_date,
                    'service_type': self.service_type,
                    'gdl_zone': self.gdl_zone.id if self.gdl_zone else None,
                    'early_service_from': self.early_service_from.id if self.early_service_from else self.id
                }
                ss = self.create(ss_vals)
                
                if self.service_type == 'complain':
                    ss.write({
                        'complain_ref': self.id
                    })

                service_date = new_service_date

                # main product
                ss_products_obj = self.env['service.schedule.product.line'].sudo()
                for ss_p in self.ss_products:
                    ss_p_vals = {
                        'schedule_id': ss.id,
                        'product': ss_p.product.id,
                        'quantity': ss_p.quantity,
                        'state': 'pending'
                    }
                    ss_products_obj.create(ss_p_vals)

                # Schedule Lines
                """
                ss_line_obj = self.env['service.schedule.line'].sudo()
                for line in self.schedule_line:
                    ss_l_vals = {
                        'schedule_id': ss.id,
                        'name': line.name.id,
                        'quantity': line.quantity,
                        'state': 'pending'
                    }
                    ss_line_obj.create(ss_l_vals)
                """

        return True
    
    
    
    def service_schedule_cancel(self):

        ss_vals = {
            'state': 'cancel'
        }

        self.write(ss_vals)

        # main product line confirm
        for ss_p in self.ss_products:
            ss_p.write({'state': 'confirm'})

        # schedule line confirm
        for line in self.schedule_line:
            line.write({'state': 'confirm'})

        return True

    @api.model
    def _send_sms_schedule_data_cron(self, numbers=None):

        try:
            if numbers and type(numbers) == list:

                current_date = datetime.datetime.now().strftime("%Y-%m-%d")
                one_day_ago = datetime.datetime.now() - datetime.timedelta(days=1)
                today_received = self.search_count([('service_date', "=", one_day_ago.strftime("%Y-%m-%d"))])
                completed = self.search_count(
                    [('service_date', "=", one_day_ago.strftime("%Y-%m-%d")), ('state', '=', 'done')])
                # pending_till_today = self.search_count(['&', ('state', "=", 'pending'), ('service_date', "<", current_date)])
                pending_today = self.search_count(
                    [('state', "=", 'pending'), ('service_date', "=", one_day_ago.strftime("%Y-%m-%d"))])

                sms_text = "Service Status of {0}\nTotal Schedule: {1}\nCompleted: {2}\nPending: {3}\nFor details please check your mail.\n\n\n*Please note that as ERP is in development stage till now, the report may include test data.".format(
                    one_day_ago.strftime("%Y-%m-%d"), today_received, completed, pending_today)

                sms_api = self.env['sms.api'].sudo()
                for num in numbers:
                    sms_api.custom_send_sms_api(num, sms_text)
        except:
            pass

        return True

    @api.model
    def _send_pending_service_mail_cron(self, emails=None):

        to_date = datetime.datetime.now().strftime('%Y-%m-%d')
        one_day_ago = datetime.datetime.now() - datetime.timedelta(days=1)

        """
        service_obj = self.env['service.schedule'].sudo()

        # service_schedules = service_obj.search(['&', ('state', "=", 'pending'), ('service_date', "<", to_date)])
        service_schedules = service_obj.search([('state', "=", 'pending'), ('service_date', "=", to_date)])

        service_list = []

        for schedule in service_schedules:
            address = ''
            product_names = ''
            product_problem = ''

            # preparing address
            delivery = schedule.installation_address
            address = delivery.street + ", " if delivery.street else '' + \
                                                                     delivery.street2 + ", " if delivery.street2 else '' + \
                                                                                                                      delivery.zip if delivery.zip else ''

            if address and address.endswith(', '):
                address = address[:-2]

            # preparing product name
            for product in schedule.ss_products:
                product_names += str(product.product.name) + ", " if product.product else ''

            if product_names and product_names.endswith(', '):
                product_names = product_names[:-2]

            if not product_names:
                product_names = ''

            # preparing next_service_date and last_service_date
            next_service_date = ''
            last_service_date = ''
            services = service_obj.search([('order_no', '=', schedule.order_no.id), ('state', '=', 'pending')])
            if services:
                count = 1
                for service in services:

                    if count == 1:
                        next_service_date = service.service_date.strftime('%Y-%m-%d') if service.service_date else None,
                    if count == len(services):
                        last_service_date = service.service_date.strftime('%Y-%m-%d') if service.service_date else None,

                    count += 1

            if next_service_date and type(next_service_date) == tuple:
                next_service_date = next_service_date[0]

            if last_service_date and type(last_service_date) == tuple:
                last_service_date = last_service_date[0]

            # preparing required_parts_name_and_qty
            required_parts_name_and_qty = ''
            for parts in schedule.schedule_line:
                required_parts_name_and_qty += str(parts.name.name) + ": " + str(parts.quantity) + ", "

            if required_parts_name_and_qty.endswith(', '):
                required_parts_name_and_qty = required_parts_name_and_qty[:-2]

            warranty_expiry_date = ''
            if schedule.order_no and schedule.order_no.warranty_expiry_date:
                warranty_expiry_date = schedule.order_no.warranty_expiry_date.strftime('%Y-%m-%d')
            else:
                warranty_expiry_date = None

            vals = {
                'schedule_no': schedule.name,
                'service_date': schedule.service_date,
                'service_create_date': schedule.create_date,
                'next_service_date': next_service_date,
                'technician_name': schedule.technician_name.name if schedule.technician_name.name else None,
                'service_zone': schedule.gdl_zone.name if schedule.gdl_zone else None,
                'product_name': product_names,
                'required_parts_name_and_qty': required_parts_name_and_qty if required_parts_name_and_qty else None,
                'last_service_date': last_service_date,
                'sold_date': schedule.order_no.date_order.strftime('%Y-%m-%d') if schedule.order_no else None,
                'warranty_exp': warranty_expiry_date,
                'customer_name': schedule.customer.name if schedule.customer.name else None,
                'customer_mobile': schedule.customer.mobile,
                'address': address,
                'alternative_contact': schedule.customer.secondary_mobile,
                'payment_type': str(schedule.payment_type).title(),

            }
            service_list.append(vals)
        """

        service_obj = self.env['service.schedule'].sudo()
        search_domain = [('service_date', "=", one_day_ago.strftime("%Y-%m-%d"))]

        """
        if from_date and to_date:
            service_schedules = service_obj.search(['&', ('service_date', ">=", from_date), ('service_date', "<=", to_date)])
        else:
            service_schedules = service_obj.search([])
        
        if state == 'all':
            service_schedules = service_obj.search(['&', ('service_date', ">=", from_date), ('service_date', "<=", to_date)])
        else:
            service_schedules = service_obj.search(['&', '&', ('service_date', ">=", from_date), ('service_date', "<=", to_date), ('state', '=', state)])
        """

        service_schedules = service_obj.search(search_domain)
        service_list = []

        for schedule in service_schedules:
            address = ''
            product_names = ''
            product_problem = ''

            # preparing address
            delivery = schedule.installation_address
            address = delivery.street + ", " if delivery.street else '' + \
                                                                     delivery.street2 + ", " if delivery.street2 else '' + \
                                                                                                                      delivery.zip if delivery.zip else ''

            if address and address.endswith(', '):
                address = address[:-2]

            # preparing product problem
            product_problem += "Motor Malfunction" + ', ' if schedule.product_problem1 else ''
            product_problem += "Machine Makes Noise" + ', ' if schedule.product_problem2 else ''
            product_problem += "PP Got Dark/Black" + ', ' if schedule.product_problem3 else ''
            product_problem += "Water Clogged" + ', ' if schedule.product_problem4 else ''
            product_problem += "Water Leak" + ', ' if schedule.product_problem5 else ''
            product_problem += "Tasteless Water" + ', ' if schedule.product_problem6 else ''
            product_problem += "Dirty Water" + ', ' if schedule.product_problem7 else ''
            product_problem += "Low Water Pressure" + ', ' if schedule.product_problem8 else ''
            product_problem += "Bad Smelling Water" + ', ' if schedule.product_problem9 else ''
            product_problem += "Filter Needs to be Change" + ', ' if schedule.product_problem10 else ''
            product_problem += "Circuit Problem" + ', ' if schedule.product_problem11 else ''
            product_problem += "Low Tank Pressure" + ', ' if schedule.product_problem12 else ''
            product_problem += "Excess Wastage Water" + ', ' if schedule.product_problem13 else ''
            product_problem += "Address Changing" if schedule.product_problem14 else ''

            if product_problem and product_problem.endswith(', '):
                product_problem = product_problem[:-2]

            # preparing product name
            for product in schedule.ss_products:
                product_names += str(product.product.name) + ", " if product.product else ''

            if product_names and product_names.endswith(', '):
                product_names = product_names[:-2]

            if not product_names:
                product_names = ''

            warranty_expiry_date = ''
            if schedule.order_no and schedule.order_no.warranty_expiry_date:
                warranty_expiry_date = schedule.order_no.warranty_expiry_date.strftime('%Y-%m-%d')
            else:
                warranty_expiry_date = None

            # prepare feedback
            feedback_obj = self.env['customer.feedback'].sudo()
            feedback = feedback_obj.search([('ss_no', '=', schedule.id)])

            vals = {
                'service_create_date': schedule.create_date.strftime('%d-%b-%Y %H:%M:%S'),
                'service_date': schedule.service_date.strftime('%d-%b-%Y') if schedule.service_date else None,
                'service_no': schedule.name,
                'customer_name': schedule.customer.name if schedule.customer.name else None,
                'customer_mobile': schedule.customer.mobile,
                'address': address,
                'product_name': product_names,
                'sold_date': schedule.order_no.date_order.strftime('%d-%b-%Y') if schedule.order_no else None,
                'mobile_customer_type': schedule.customer.mobile_customer_type if schedule.customer.mobile_customer_type else None,
                # 'payment_type': schedule.payment_type if schedule.payment_type else None,
                'service_type': schedule.service_type if schedule.service_type else None,
                'warranty_exp': warranty_expiry_date,
                'payment_type': str(schedule.payment_type).title(),
                'product_problem': product_problem,
                'customer_remark': schedule.customer_remark if schedule.customer_remark else None,
                'technician_name': schedule.technician_name.name if schedule.technician_name.name else None,
                'service_detail': schedule.service_detail if schedule.service_detail else None,
                'service_status': schedule.state,
                'incomplete_reason': " ".join(
                    str(schedule.incomplete_reason).split("_")).title() if schedule.incomplete_reason else None,
                'customer_feedback': feedback.rating if feedback else None,
                'customer_comment': feedback.comment if feedback else None,
                'service_dept_comment': feedback.comment_from_service if feedback else None,
            }
            service_list.append(vals)

        report_sudo = self.env.ref('service_ogroni_gdl.pending_service_schedule_report_pdf_tmpl').sudo()
        pdf = report_sudo.with_context(landscape=True).render_qweb_pdf(service_list,
                                                                       data={'report_type': 'pdf', 'ss': service_list,
                                                                             'state': 'all'})[0]

        # pdf = self.env.ref('service_ogroni_gdl.pending_service_schedule_report_pdf_tmpl').with_context(landscape=True).report_action(self, data=data)

        attachment = self.env['ir.attachment'].create({
            'name': 'Service Schedule Report of ' + one_day_ago.strftime('%d-%b-%Y'),
            'type': 'binary',
            'datas': base64.encodestring(pdf),
            'res_model': 'service.schedule',
            'res_id': self.id,
            'mimetype': 'application/x-pdf'
        })

        mail_template_obj = self.env['mail.template'].sudo()
        mail_tmpl = mail_template_obj.search([('name', '=', 'Service Schedule Mail with Attachment')])

        mail_tmpl.attachment_ids = [(4, attachment.id)]

        mail_tmpl.send_mail(mail_tmpl.write_uid.id, force_send=True)
        # [(3, data_id.id)] to unlink the attachment: optional
        mail_tmpl.attachment_ids = [(3, attachment.id)]

        return True


class ServiceScheduleLine(models.Model):
    _name = "service.schedule.line"
    _description = "Service Schedule"

    schedule_id = fields.Many2one('service.schedule', string='Service Reference', ondelete='cascade', index=True,
                                  copy=False)
    product = fields.Many2one('product.product', string='Parts Name')
    name = fields.Many2one('parts.label', string='Parts Label', help='Such as, PP')
    quantity = fields.Integer(string='Quantity')
    state = fields.Selection([
        ('requested', 'Requested'),
        ('pending', 'Pending'),
        ('confirm', 'Confirm'),
        ('rescheduled', 'Rescheduled'),
        ('incomplete', 'Incomplete'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ], string='Status', copy=False, index=True, default='pending')

    @api.onchange('quantity')
    def _onchange_check_quantity(self):
        if self.quantity < 0:
            raise ValidationError(_('Parts quantity must be greater than zero.'))


class ServiceScheduleProductLine(models.Model):
    _name = "service.schedule.product.line"
    _description = "Service Schedule"

    schedule_id = fields.Many2one('service.schedule', string='Service Product Reference', ondelete='cascade',
                                  index=True, copy=False)
    product = fields.Many2one('product.product', string='Product Name')
    quantity = fields.Integer(string='Quantity')
    state = fields.Selection([
        ('requested', 'Requested'),
        ('pending', 'Pending'),
        ('confirm', 'Confirm'),
        ('rescheduled', 'Rescheduled'),
        ('incomplete', 'Incomplete'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ], string='Status', copy=False, index=True, default='pending')

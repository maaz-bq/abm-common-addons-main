from odoo import fields, models, _


class CustomerServiceStatementReport(models.Model):
    _name = "customer.service.statement.report"
    _description = "Customer Service Statement Report"

    customer = fields.Many2one('res.partner', string='Customer',
                               domain="[('type', '=', 'contact'), ('active', '=', True)]")

    def customer_service_statement_report_pdf(self):

        customer = self._context.get('customer', None)

        partner_obj = self.env['res.partner'].sudo()
        if customer:

            search_domain = [('id', "=", customer)]
        else:
            search_domain = [('type', '=', 'contact'), ('active', '=', True)]

        customer_service_list = []
        customer_service_statement = dict()
        total_service_orders = 0

        customers = partner_obj.search(search_domain)

        for customer in customers:

            if customer.sale_order_count > 0:

                sos = customer.sale_order_ids

                sales_data = ''
                for so in sos:

                    if so.reference_ss:
                        so_date = so.create_date.strftime("%d-%b-%Y")
                        sales_data += str(so.name) + ": " + so_date + '\n'

                        main_product = 'Products: '
                        if so.reference_ss:
                            for prd in so.reference_ss.ss_products:
                                main_product += str(prd.product.name) + ', '
                        sales_data += main_product + '\n'

                        warranty_exp_date = so.warranty_expiry_date.strftime(
                            "%d-%b-%Y") if so.warranty_expiry_date else ''
                        sales_data += "WED: " + warranty_exp_date + '\n'

                        service_date = so.reference_ss.service_date.strftime(
                            "%d-%b-%Y") if so.reference_ss.service_date else ''
                        sales_data += service_date + ": "

                        service_status = so.reference_ss.state
                        sales_data += str(service_status).title()
                        # sales_data += "\n------------------\n"
                        sales_data += ";\n"

                address = ''
                address += str(customer.street) + ', ' if customer.street else ''
                address += str(customer.street2) + ', ' if customer.street2 else ''
                address += str(customer.city) + ', ' if customer.city else ''
                address += str(customer.zip) + ', ' if customer.zip else ''

                customer_service_statement[customer.id] = {
                    'customer_name': customer.name if customer.name else None,
                    'address': address,
                    'mobile': str(customer.mobile) if customer.mobile else None,
                    'alternate_no': customer.secondary_mobile if customer.secondary_mobile else None,
                    'date_of_birth': customer.date_of_birth.strftime("%d-%b-%Y") if customer.date_of_birth else None,
                    'customer_type': str(customer.mobile_customer_type).title(),
                    'total_so': str(len(sos)),
                    'sales_data': sales_data
                }

        # prepare customer_service_list
        for css in customer_service_statement:
            total_service_orders += int(customer_service_statement[css]['total_so'])

            vals = {
                'customer_name': customer_service_statement[css]['customer_name'],
                'address': customer_service_statement[css]['address'],
                'mobile': customer_service_statement[css]['mobile'],
                'alternate_no': customer_service_statement[css]['alternate_no'],
                'date_of_birth': customer_service_statement[css]['date_of_birth'],
                'customer_type': customer_service_statement[css]['customer_type'],
                'total_so': customer_service_statement[css]['total_so'],
                'sales_data': customer_service_statement[css]['sales_data']
            }
            customer_service_list.append(vals)

        data = {
            'model': 'service.schedule',
            'form': self.read()[0],
            'ss': customer_service_list,
            'total_service_orders': total_service_orders,
        }

        return self.env.ref('service_ogroni_gdl.customer_service_statement_report_tmpl').with_context(
            landscape=True).report_action(self, data=data)

    def customer_service_statement_report_excel(self):

        customer = self._context.get('customer', None)

        data = {
            'customer': customer,
        }

        return self.env.ref('service_ogroni_gdl.customer_service_statement_xlsx').with_context().report_action(self,
                                                                                                               data=data)


class ServiceProductSalesReportXlsx(models.AbstractModel):
    _name = 'report.service_ogroni_gdl.report_print_css'
    _description = 'Service Product Sales Excel Report CSS'
    _inherit = 'report.report_xlsx.abstract'

    def generate_xlsx_report(self, workbook, data, line):
        format0 = workbook.add_format({'font_size': 18, 'align': 'vcenter', 'bold': True})
        format1 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format2 = workbook.add_format({'font_size': 12, 'align': 'vcenter', })
        sheet = workbook.add_worksheet('Customer Service Statement')

        customer = data.get('customer', None)

        # sheet.right_to_left()

        sheet.set_column(3, 3, 50)
        sheet.set_column(2, 2, 30)
        sheet.write(0, 2, 'Customer Service Statement Report: ', format0)
        sheet.write(2, 2, 'CUSTOMER NAME', format1)
        sheet.write(2, 3, 'ADDRESS', format1)
        sheet.write(2, 4, 'MOBILE NO.', format1)
        sheet.write(2, 5, 'ALTERNATIVE CONTACT NUMBER', format1)
        sheet.write(2, 6, 'DATE OF BIRTH', format1)
        sheet.write(2, 7, 'CUSTOMER TYPE', format1)
        sheet.write(2, 8, 'TOTAL SERVICE ORDER', format1)
        sheet.write(2, 9, 'SERVICE ORDER DATA', format1)

        row = 3
        col = 2

        partner_obj = self.env['res.partner'].sudo()

        if customer:
            search_domain = [('id', "=", customer)]
        else:
            search_domain = [('type', '=', 'contact'), ('active', '=', True)]

        customer_service_list = []
        customer_service_statement = dict()

        customers = partner_obj.search(search_domain)

        for customer in customers:

            if customer.sale_order_count > 0:

                sos = customer.sale_order_ids

                sales_data = ''
                for so in sos:

                    if so.reference_ss:
                        so_date = so.create_date.strftime("%d-%b-%Y")
                        sales_data += str(so.name) + ": " + so_date + " "

                        main_product = 'Products: '
                        """
                        for prd in so.order_line:
                            main_product += prd.product_id.name + ', '
                        sales_data += main_product
                        """
                        if so.reference_ss:
                            for prd in so.reference_ss.ss_products:
                                main_product += str(prd.product.name) + ', '
                        sales_data += main_product

                        warranty_exp_date = so.warranty_expiry_date.strftime(
                            "%d-%b-%Y") if so.warranty_expiry_date else ''
                        sales_data += "WED: " + warranty_exp_date

                        service_date = so.reference_ss.service_date.strftime(
                            "%d-%b-%Y") if so.reference_ss.service_date else ''
                        sales_data += service_date + ": "

                        service_status = so.reference_ss.state
                        sales_data += str(service_status).title()
                        # sales_data += "\n------------------\n"
                        sales_data += "; "

                address = ''
                address += str(customer.street) + ', ' if customer.street else ''
                address += str(customer.street2) + ', ' if customer.street2 else ''
                address += str(customer.city) + ', ' if customer.city else ''
                address += str(customer.zip) + ', ' if customer.zip else ''

                customer_service_statement[customer.id] = {
                    'customer_name': customer.name if customer.name else None,
                    'address': address,
                    'mobile': str(customer.mobile) if customer.mobile else None,
                    'alternate_no': customer.secondary_mobile if customer.secondary_mobile else None,
                    'date_of_birth': customer.date_of_birth.strftime("%d-%b-%Y") if customer.date_of_birth else None,
                    'customer_type': str(customer.mobile_customer_type).title(),
                    'total_so': str(len(sos)),
                    'sales_data': sales_data
                }

        for css in customer_service_statement:
            sheet.write(row, col, customer_service_statement[css]['customer_name'], format2)
            col += 1
            sheet.write(row, col, customer_service_statement[css]['address'], format2)
            col += 1
            sheet.write(row, col, customer_service_statement[css]['mobile'], format2)
            col += 1
            sheet.write(row, col, customer_service_statement[css]['alternate_no'], format2)
            col += 1
            sheet.write(row, col, customer_service_statement[css]['date_of_birth'], format2)
            col += 1
            sheet.write(row, col, customer_service_statement[css]['customer_type'], format2)
            col += 1
            sheet.write(row, col, customer_service_statement[css]['total_so'], format2)
            col += 1
            sheet.write(row, col, customer_service_statement[css]['sales_data'], format2)
            col += 1

            row += 1
            col -= 8

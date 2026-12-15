from odoo import api, models, _, exceptions


class ActualSalesStatementReport(models.AbstractModel):
    _name = 'report.service_ogroni_gdl.actual_sales_statement_report'
    _description = 'Actual Sales Statement Report'

    @api.model
    def _get_report_values(self, docids, data=None):

        order_sql = """
                    SELECT amvl.name AS product_name, 
                    SUM(CASE
                        WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity, 0) ELSE 0
                    END) AS out_qty,
                    SUM(CASE
                        WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity, 0) ELSE 0
                    END) AS ret_qty, amvl.price_unit AS price_unit
                    FROM sale_order AS so
                    JOIN account_move AS amv ON amv.order_id = so.id
                    JOIN account_move_line AS amvl ON amvl.move_id = amv.id
                    WHERE so.id = %s
                    AND amvl.account_internal_type != 'receivable'
                    GROUP BY amvl.name, amvl.quantity, amvl.price_unit
                    """ % docids[0]
        self.env.cr.execute(order_sql)
        order_list = self.env.cr.dictfetchall()

        so_obj = self.env['sale.order'].browse(docids)
        customer_name = so_obj.partner_id.name
        technician_name = so_obj.technician_name.name
        so_name = so_obj.name

        main_prod_list = []
        if so_obj.reference_ss.id:
            main_prod_sql = """
                            SELECT product, quantity
                            FROM service_schedule_product_line
                            WHERE schedule_id = %s
                            """ % so_obj.reference_ss.id
            self.env.cr.execute(main_prod_sql)
            main_prod_data = self.env.cr.dictfetchall()

            for rec in main_prod_data:
                vals = {
                    'product_name': self.env['product.product'].browse(rec['product']).name,
                    'quantity': rec['quantity']
                }
                main_prod_list.append(vals)


        docargs = {
            'doc_ids': docids,
            # 'doc_model': '',
            'docs': order_list,
            'main_products': main_prod_list,
            'customer_name': customer_name,
            'technician_name': technician_name,
            'so_name': so_name,
        }
        return docargs

from odoo import fields, models


class AccParticularReportWizard(models.TransientModel):
    _name = "coa.report.config.wizard"
    _description = "Chart of Accounts Report Config Wizard"

    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    def action_pdf(self):
        # get data from sql
        data = self.data_sql()

        return self.env.ref(
            'custom_financial_reports.coa_report_config_tmpl_pdf').with_context(landscape=False).report_action(self,
                                                                                                                  data=data)

    def action_html(self):
        # get data from sql
        data = self.data_sql()

        return self.env.ref(
            'custom_financial_reports.coa_report_config_tmpl_html').with_context(landscape=False).report_action(self,
                                                                                                                   data=data)

    def data_sql(self):
        data_sql = """
                    SELECT final_tbl.acc_name, final_tbl.acc_code, final_tbl.parent_coa_name, final_tbl.title, COALESCE(sub_tbl.rec_title, '') AS rec_title, final_tbl.title_count, COALESCE(sub_tbl.rec_title_count, 0) AS rec_title_count 
                    FROM(
                        SELECT coa.id AS account_id, coa.name AS acc_name, parent_coa.name AS parent_coa_name, coa.code AS acc_code, coa.parent_id AS parent_id,
                        array_to_string(array_agg(main_tbl.name), chr(10)) AS title, COUNT(main_tbl.name) AS title_count
                        FROM account_account coa
                        JOIN (
                            SELECT acpld.account_id AS account_id, acpl.name AS name
                            FROM acc_particular acp
                            LEFT JOIN acc_particular_line acpl ON acpl.acc_particular_id = acp.id
                            LEFT JOIN acc_particular_line_details acpld ON acpld.acc_particular_line_id = acpl.id
                            WHERE acp.active = 'True'
                            GROUP BY acpl.name, acpld.account_id
                        ) main_tbl ON main_tbl.account_id = coa.id
                        LEFT JOIN account_account parent_coa ON parent_coa.id = coa.parent_id
                        GROUP BY coa.id, coa.parent_id, coa.code, coa.name, parent_coa.name
                        ORDER BY coa.name, coa.code ASC
                    ) final_tbl
                    LEFT JOIN(
                        SELECT coa2.id AS acc_id, array_to_string(array_agg(acpl.name),  chr(10)) AS rec_title, COUNT(acpl.name) AS rec_title_count
                        FROM account_account coa2
                        JOIN account_report_config_line report_line ON coa2.id = report_line.acc_id
                        JOIN acc_particular_line acpl ON acpl.id = report_line.rec_title_id
                        GROUP BY coa2.id
                    ) sub_tbl ON sub_tbl.acc_id = final_tbl.account_id
                    ORDER BY final_tbl.acc_name, final_tbl.acc_code ASC
                    """
        self.env.cr.execute(data_sql)
        data_list = self.env.cr.dictfetchall()

        data = {
            'model': 'coa.report.config.wizard',
            'form': self.read()[0],
            'csr': data_list,
        }

        return data

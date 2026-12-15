from odoo import api, fields, models


class AccountAccount(models.Model):
    _inherit = "account.account"

    code = fields.Char(size=64, required=True)

    chart_of_account_mapping = {
        "11100000": "Receivable",
        "11200000": "Bank and Cash",
        "11300000": "Current Assets",
        "11400000": "Non-current Assets",
        "11500000": "Prepayments",
        "11600000": "Fixed Assets",
        "12100000": "Payable",
        "12200000": "Credit Card",
        "12300000": "Current Liabilities",
        "12400000": "Non-current Liabilities",
        "13100000": "Equity",
        "13200000": "Current Year Earnings",
        "21100000": "Income",
        "21200000": "Other Income",
        "22100000": "Expenses",
        "22200000": "Depreciation",
        "22300000": "Cost of Revenue",
        "31100000": "Off-Balance Sheet",
    }

    def get_key(self, val):
        for key, value in self.chart_of_account_mapping.items():
            if val == value:
                return key
        return None

    @api.onchange('user_type_id')
    def _onchange_user_type_id_custom(self):
        self.reconcile = self.internal_type in ('receivable', 'payable')
        if self.internal_type == 'liquidity':
            self.reconcile = False
        elif self.internal_group == 'off_balance':
            self.reconcile = False
            self.tax_ids = False
        elif self.internal_group == 'income' and not self.tax_ids:
            self.tax_ids = self.company_id.account_sale_tax_id
        elif self.internal_group == 'expense' and not self.tax_ids:
            self.tax_ids = self.company_id.account_purchase_tax_id

        if self.user_type_id:
            account_key = self.get_key(self.user_type_id.name)
            if account_key:
                account_codes = self.search([('user_type_id', '=', self.user_type_id.id)], limit=1, order='code desc').code
                if account_codes:
                    try:
                        self.code = str(int(account_codes) + 1)
                    except:
                        if '-' in account_codes:
                            code = account_codes.split('-')
                            new_code = str(int(code[1]) + 1)
                            self.code = code[0] + '-' + new_code.zfill(len(code[1]))
                        else:
                            self.code = account_codes
                else:
                    self.code = account_key

        # previous code

        # if self.user_type_id:
        #     account_key = self.get_key(self.user_type_id.name)
        #     if account_key:
        #         account_codes = self.search([('code', 'ilike', account_key[:3] + '%')])
        #         if account_codes:
        #             code_list = list()
        #             for account in account_codes:
        #                 if account.code.startswith(account_key[:3]):
        #                     code_list.append(int(account.code))
        #
        #             if code_list:
        #                 code_list.sort()
        #                 self.code = str(code_list[-1] + 1)
        #             else:
        #                 self.code = str(int(account_key) + 1)
        #         else:
        #             self.code = str(int(account_key) + 1)


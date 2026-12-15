from odoo import models


class ReportAgedPartnerBalance(models.AbstractModel):
    _inherit = 'report.base_accounting_kit.report_agedpartnerbalance'

    def _get_partner_move_lines(self, account_type, date_from, target_move, partner_id_list,
                                period_length, account_ids):
        # Call the parent method to get the original result
        res, total, lines = super()._get_partner_move_lines(
            account_type, date_from, target_move, partner_id_list,
            period_length, account_ids
        )
        
        # Modify the results here
        # including Not Due(direction) column in the calculation
        bucket_keys = ['0', '1', '2', '3', '4', 'direction']
        for dic in res:

            # --------------------- Step 1: get sum_neg ---------------------
            sum_neg = 0
            for key in bucket_keys:  # keys '0' to '4' and 'direction'
                val = dic[key]
                if val < 0:
                    sum_neg += val
                    dic[key] = 0  # Step 2: set negative bucket to 0

            sum_neg = abs(sum_neg)  # convert to positive shortage amount

            # --------------------- Step 3: distribute shortage ---------------------
            for key in bucket_keys:
                if sum_neg == 0:
                    break

                
                val = dic[key]

                if val > 0:
                    if val >= sum_neg:
                        dic[key] = val - sum_neg
                        sum_neg = 0
                    else:
                        sum_neg -= val
                        dic[key] = 0
        

        return res, total, lines
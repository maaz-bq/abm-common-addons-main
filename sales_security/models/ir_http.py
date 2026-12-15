from odoo import models
from odoo.http import request


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    def session_info(self):
        res = super(IrHttp, self).session_info()
        if request.session.uid:
            res['user_has_sale_order_accounting_clearance'] = request.env.user.has_group(
                'sales_security.group_sale_order_accounting_clearance'
            )
        else:
            res['user_has_sale_order_accounting_clearance'] = False
        return res

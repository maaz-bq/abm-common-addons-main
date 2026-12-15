import json

from odoo import http
from odoo.http import request


class WebCompanyLogoController(http.Controller):

    @http.route(['/check_company_name'], type='http',
                auth="public", methods=['GET'],
                website=True, sitemap=False)
    def check_company_name(self, company_id=0):
        has_name = bool(request.env['res.company'].browse(int(company_id)).name)

        return json.dumps({
            'has_name': has_name,
        }, ensure_ascii=False)

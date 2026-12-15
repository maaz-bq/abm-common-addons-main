from odoo import models, fields, api, _
from datetime import datetime
from odoo.addons.helper import validator


class MonthWiseProfitLossDashboard(models.Model):
    _name = "month.wise.profit.loss.dashboard"
    _description = "Month wise Profit & Loss Dashboard"
    _order = "year desc, month desc"

    def _get_year(self):
        """ Get company start year and display_year from res_company """
        year_list = []
        company = self.env.company
        if company.start_date:
            # start_year = int(str(company.start_date).split("-")[0])
            start_year = company.start_date.year
            if company.display_year:
                display_years = company.display_year
                for i in range(start_year, start_year + display_years, 1):
                    list_format = '%s' % i, i
                    year_list.append(list_format)
        else:
            if company.display_year:
                start_year = datetime.today().year
                display_years = company.display_year
                for i in range(start_year, start_year + display_years, 1):
                    list_format = '%s' % i, i
                    year_list.append(list_format)
            else:
                list_format = '%s' % datetime.today().year, datetime.today().year
                year_list.append(list_format)
        return year_list

    year = fields.Selection(_get_year, string="Year", default=str(datetime.today().year), required=True)
    month = fields.Selection([
        ('01', 'January'),
        ('02', 'February'),
        ('03', 'March'),
        ('04', 'April'),
        ('05', 'May'),
        ('06', 'June'),
        ('07', 'July'),
        ('08', 'August'),
        ('09', 'September'),
        ('10', 'October'),
        ('11', 'November'),
        ('12', 'December'),
    ], string='Month', required=True)
    amount = fields.Float(string='Amount')

    def name_get(self):
        res = []
        for field in self:
            res.append((field.id, 'Year-%s, Month-%s' % (field.year, dict(self._fields['month'].selection).get(field.month))))
        return res

    @api.constrains('year', 'month')
    def _check_unique_constraint_year_month(self):
        if self.year and self.month:
            msg = 'Year "%s", Month "%s" data' % (self.year, dict(self._fields['month'].selection).get(self.month))
            envobj = self.env['month.wise.profit.loss.dashboard']
            conditionlist = [('year', '=', self.year), ('month', '=', self.month)]
            validator.check_duplicate_value(self, envobj, conditionlist, msg)

    def js_python_method(self, model_name, active_id):
        pass
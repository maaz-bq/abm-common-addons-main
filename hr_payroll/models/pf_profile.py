# -*- coding: utf-8 -*-

from odoo import models, fields, api, tools, _
#from bs_lib.service import app_constant, common
import logging
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class PfProfile(models.Model):
    _name = 'pf.profile'
    _rec_name = 'employee_id'
    _description = 'PF Membership profile'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    ## SELECTION DATA ##
    SALARY_SELECTION = [('basic', 'Basic'), ('gross', 'Gross')]
    ## ENDS HERE ##

    employee_id = fields.Many2one('hr.employee', string="Employee ID", required=True, domain=[('is_pf_user', '=', False)])
    image = fields.Binary(related="employee_id.image_1920")
    employee_name = fields.Char(related="employee_id.name", string="Employee Name", readonly=True)
    is_pf_user = fields.Boolean(related="employee_id.is_pf_user", readonly=True)
    job_id = fields.Many2one(related="employee_id.job_id", string="Designation", readonly=True)
    tax_identification = fields.Char(string="TAX Identification", readonly=True) #related="employee_id.tax_identification",
    pf_board_id = fields.Many2one(comodel_name="pf.provident.board", string="Board", index=True, required=True)
    pf_percentage = fields.Float('PF Percentage %', related="pf_board_id.pf_percentage", required=True)
    percentage_based_on = fields.Selection(selection=SALARY_SELECTION, default='basic', related="pf_board_id.percentage_based_on",
                                           string='Percentage Based On', required=True)
    join_date = fields.Date(related="employee_id.initial_employment_date", string="Joining Date")
    left_date = fields.Date(string="Left Date")
    membership_date = fields.Date(string="Membership Date")
    membership_approve_date = fields.Date(string="Membership Approve Date")
    service_period = fields.Char(string="Service Period", compute="_compute_period")
    membership_period = fields.Char(string="Membership Period", compute="_compute_period")
    employee_current_balance = fields.Float(string='Employee Balance')
    company_current_balance = fields.Float(string='Company Balance')
    balance_current = fields.Float(string='Current Balance')
    is_active = fields.Boolean(string='Active')
    is_interest_free = fields.Boolean(string='Is Profit Free', default=False)

    # pf_profile_line = fields.One2many(comodel_name='pf.contribution', inverse_name='pf_profile_id', string='PF Line', copy=False, ondelete='restrict', readonly=True)
    # installment_lines = fields.One2many(comodel_name='pf.loan.installment.line', inverse_name='pf_profile_id', string='PF Line', copy=True,
    #                                     auto_join=True, readonly=True)

    _sql_constraints = [('unique_employee_id', 'UNIQUE(employee_id)', 'This employee already has a PF Profile.')]

    @staticmethod
    def get_service_length(doj):
        service_length = 0
        if doj:
            pass
            #service_length = common.get_date_difference(doj, fields.Date.today())
            #service_length = (service_length.years * 12) + service_length.months
        return str(service_length)

    def _compute_period(self):
        for record in self:
            record.service_period = record.get_service_length(record.join_date)
            record.membership_period = record.get_service_length(record.membership_date)

    def update_balance(self):
        for record in self:
            emp_total = 0
            cmp_total = 0
            for line in record.pf_profile_line:
                emp_total += line.contribution_employee
                cmp_total += line.contribution_company

            record.employee_current_balance = emp_total
            record.company_current_balance = cmp_total
            record.balance_current = emp_total + cmp_total

    def toggle_active_archive(self):
        """ Inverse the value of the field ``active`` on the records in ``self``. """
        for record in self:
            record.is_active = not record.is_active

    def settlement_status(self):
        self.ensure_one()
        return {
            'name': 'Current Settlement Status',
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'pf.settlement.status.wizard',
            'target': 'new',
            'type': 'ir.actions.act_window',
            'context': {'profile_id': self.id, 'employee_id': self.employee_id.id},
            'view_id': self.env.ref('hr_payroll.view_pf_settlement_status_form').sudo().id,
        }

    def name_get(self):
        result = []
        for record in self:
            result.append((record.id, "PF of %s" % record.employee_id.name))
        return result

    def create(self, vals):
        res = super(PfProfile, self).create(vals)
        if res and res.employee_id:
            res.employee_id.is_pf_user = True
        return res

    def unlink(self):
        for record in self:
            if record.is_active:
                raise UserError(message="You can not delete any already submitted data.", title="Permission Error")
            record.employee_id.is_pf_user = False
            super(PfProfile, record).unlink()

    def update_balance_cron(self):
        profiles = self.search([('is_active', '=', True)])
        profiles.update_balance()
        _logger.info("PF Profile Updated On: %s", fields.Datetime.now())

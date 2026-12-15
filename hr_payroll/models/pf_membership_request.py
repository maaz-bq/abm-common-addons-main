# -*- coding: utf-8 -*-

from odoo import models, fields, api, _, SUPERUSER_ID
#from bs_lib.service.common import ThrowException
#from bs_lib.application.constant.BSHR import emp_type_list
from odoo.exceptions import UserError, ValidationError

class PfPFMembershipRequest(models.Model):
    _name = "pf.membership.request"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Employee Can request for PF Membership"

    # SELECTION LIST
    state_selection = [
        ('draft', 'Draft'),
        ('apply', 'Apply'),
        ('approved', 'Approved'),
        ('cancel', 'Rejected')
    ]
    emp_type_list = [('management', 'Management'), ('worker', 'Worker'), ('staff', 'Staff')]
    # END HERE

    state = fields.Selection(selection=state_selection, string="Status", default="draft", readonly=True, track_visibility='onchange')
    name = fields.Char('Name', required=True, default=_('New'), readonly=True, copy=False, track_visibility='onchange')
    employee_id = fields.Many2one(comodel_name='hr.employee', string="Employee", required=True, track_visibility='onchange', copy=False)
    employee_uid = fields.Char(related='employee_id.id_card_no', readonly=True)
    #image = fields.Binary(string="Image", compute='_compute_image')
    employee_name = fields.Char(related="employee_id.name", string="Employee Name", readonly=True)
    job_id = fields.Many2one(comodel_name='hr.job', related="employee_id.job_id", string="Designation", readonly=True)
    emp_type = fields.Selection(selection=emp_type_list, string='Employee Type', readonly=True) #related="employee_id.emp_type",
    tax_identification = fields.Char(string="TAX Identification",  readonly=True) #related="employee_id.tax_identification",
    join_date = fields.Date(related="employee_id.initial_employment_date", string="Joining Date", readonly=True)
    date_apply = fields.Date(string="Apply Date", readonly=True, track_visibility='onchange')
    date_start = fields.Date(string="Start Date", required=True, track_visibility='onchange')
    pf_board_id = fields.Many2one(comodel_name='pf.provident.board', string="PF Board", required=True)
    is_interest_free = fields.Boolean(string='Is Profit Free', default=False)
    is_manager = fields.Boolean(string='Is Manager', compute='_compute_is_manager', store=False)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.user.company_id)

    @api.onchange('company_id', 'emp_type')
    def onchange_emp_type(self):
        if self.company_id and self.emp_type:
            return {'domain': {'pf_board_id': [('company_id', '=', self.company_id.id), ('emp_type', '=', self.emp_type)]}}

    # @api.onchange('employee_id')
    # def _compute_image(self):
    #     for record in self:
    #         employee_data = self.env['hr.employee'].sudo().browse(int(record.employee_id.id))
    #         if employee_data:
    #             record.image = employee_data.image_1920

    @api.depends('company_id')
    def _compute_is_manager(self):
        for rec in self:
            current_user = self.env.user
            rec.is_manager = (current_user.has_group('hr_payroll.group_provident_fund_manager') or current_user.id == SUPERUSER_ID)

    @api.model
    def default_get(self, fields_list):
        res = super(PfPFMembershipRequest, self).default_get(fields_list)
        current_user = self.env.user
        # if current_user:
        #     Employee_Repo = self.env['pf.employee.repository'].sudo()
        #     employee = Employee_Repo.get_employee(current_user)
        #     res['employee_id'] = employee.id
        return res


    def action_apply(self):
        self.ensure_one()
        return self.write({'state': 'apply', 'date_apply': fields.Date.today()})


    def action_approve(self):
        self.ensure_one()
        if not (self.env.user.has_group('hr_payroll.group_provident_fund_manager') or self.env.user.id != SUPERUSER_ID):
            raise UserError(msg=_("Only a Provident Fund Manager can approve/reject Allocation Request."), title=_("Permission Error"))
        else:
            self.env['pf.provident.board.line'].create({
                'employee_id': self.employee_id.id,
                'company_id': self.company_id.id,
                'pf_board_id': self.pf_board_id.id,
                'start_date': self.date_start,
                'is_interest_free': self.is_interest_free
            })
            self.env['pf.profile'].create({
                'employee_id': self.employee_id.id,
                'membership_date': self.date_start,
                'membership_approve_date': fields.Date.today(),
                'pf_percentage': self.pf_board_id.pf_percentage,
                'percentage_based_on': self.pf_board_id.percentage_based_on,
                'pf_board_id': self.pf_board_id.id,
                'is_active': True,
                'is_interest_free': self.is_interest_free
            })
            return self.write({'state': 'approved'})


    def action_cancel(self):
        self.ensure_one()
        return self.write({'state': 'cancel'})

    @api.model
    def create(self, vals):
        if 'name' not in vals or vals['name'] == _('New'):
            sequence = self.env['ir.sequence'].next_by_code('pf.membership.request.code') or _('New')
            company_code = self.env.user.company_id.company_code.upper().strip()
            sequence = sequence.replace('{company_code}', company_code)
            vals['name'] = sequence
        res = super(PfPFMembershipRequest, self).create(vals)
        return res


    def unlink(self):
        for record in self:
            if record.state == "approved":
                raise UserError(message="You can not delete any approved request.", title="Permission Error")
            super(PfPFMembershipRequest, record).unlink()

from __future__ import division
from datetime import datetime
from calendar import monthrange
from odoo import models, fields, api, _
from odoo.addons.helper import validator
from odoo.exceptions import UserError


class SalespersonTarget(models.Model):
    _name = "salesperson.target"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Salesperson Target"

    name = fields.Char(string='Target Reference', required=True, copy=False, readonly=True, index=True,
                       default=lambda self: _('New'))
    crm_team_id = fields.Many2one('crm.team', string='Sales Team', default=lambda self: self.env['crm.team'].search([], limit=1))
    year = fields.Selection(
        [(str(yearno), str(yearno)) for yearno in range(2021, ((datetime.now().year) + 5))],
        default=str(datetime.now().year), string='Year')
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
    ], string='Month', default=datetime.now().strftime('%m'))
    num_days = fields.Integer(string='No. of Days', compute='_compute_num_days', store=True, readonly=True)
    per_day_target_amt = fields.Float(string="Per Day Target Amount", compute="_per_day_target", store=True, readonly=True)
    team_target_amt = fields.Float(string="Team Target Amount")
    difference_amt = fields.Float(string="Team Difference", compute="_get_difference", store=True, readonly=True)
    team_achieve_amt = fields.Float(string="Team Achieve Amount", compute="_compute_sales_target", store=True, readonly=True)
    team_achieve_percent = fields.Float(string="Team Achieve Percent", compute="_get_achieve_percentage", readonly=True)
    target_line_ids = fields.One2many('salesperson.target.line', 'salesman_target_parent_id', copy=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('open', 'Open'),
        ('closed', 'Closed'),
        ('cancelled', 'Cancelled'),
    ], string='Status', readonly=True, default='draft')

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('salesperson.target') or _('New')
        result = super(SalespersonTarget, self).create(vals)
        return result

    def unlink(self):
        if self.state != 'draft':
            raise UserError(_('You can only delete an sales target in draft state.'))
        return super(SalespersonTarget, self).unlink()

    def confirm(self):
        count = 0
        for i in self:
            if i.team_target_amt <= 0:
                raise UserError("Target amount must be greater than 0.")
        for j in self.target_line_ids:
            count += j.target_amt
            if count > i.team_target_amt:
                raise UserError("Target amount must be same or less than the team target amount.")
        msg = 'Salesperson Target of "%s"' % self.crm_team_id.name
        envobj = self.env['salesperson.target']
        conditionlist = [('year', '=', self.year), ('month', '=', self.month), ('crm_team_id', '=', self.crm_team_id.id)]
        validator.check_duplicate_value(self, envobj, conditionlist, msg)
        return self.write({'state': 'open'})

    def close(self):
        return self.write({'state': 'closed'})

    def cancel(self):
        return self.write({'state': 'cancelled'})

    @api.depends('target_line_ids', 'target_line_ids.achieve_amt')
    def _compute_sales_target(self):
        for record in self:
            record.team_achieve_amt = sum([line.achieve_amt for line in record.target_line_ids])

    @api.depends('team_achieve_amt', 'team_target_amt')
    def _get_achieve_percentage(self):
        for record in self:
            try:
                record.team_achieve_percent = record.team_achieve_amt * 100 / record.team_target_amt
            except ZeroDivisionError:
                return record.team_achieve_percent

    @api.depends('team_achieve_amt', 'team_target_amt')
    def _get_difference(self):
        self.difference_amt = self.team_target_amt - self.team_achieve_amt

    @api.depends('year', 'month')
    def _compute_num_days(self):
        for rec in self:
            rec.num_days = monthrange(int(rec.year), int(rec.month))[1]

    @api.depends('team_target_amt', 'num_days')
    def _per_day_target(self):
        for rec in self:
            try:
                rec.per_day_target_amt = rec.team_target_amt/rec.num_days
            except ZeroDivisionError:
                return rec.per_day_target_amt


class SalespersonTargetLine(models.Model):
    _name = "salesperson.target.line"
    _description = "Salesperson Target Line"

    salesman_target_parent_id = fields.Many2one('salesperson.target')
    crm_team_id = fields.Many2one(related="salesman_target_parent_id.crm_team_id")
    # salesperson_id = fields.Many2one('res.users', string="Salesperson", domain="[('sale_team_id','=', crm_team_id)]")

    # @api.model
    # def _get_crm_members(self):
    #     crm_team = self.salesman_target_parent_id.crm_team_id
    #     if crm_team:
    #         return [('sale_team_id', '=', crm_team.id)]
    #
    salesperson_id = fields.Many2one('res.users', string="Salesperson")
    target_amt = fields.Float(string="Target Amount", required=True)
    achieve_amt = fields.Float(string="Achieve Amount", readonly=True)
    achieve_percent = fields.Float(string="Achieve Percent", compute="_get_percentage", store=True)

    @api.depends('target_amt', 'achieve_amt')
    def _get_percentage(self):
        for temp in self:
            try:
                temp.achieve_percent = temp.achieve_amt * 100 / temp.target_amt
            except ZeroDivisionError:
                return temp.achieve_percent

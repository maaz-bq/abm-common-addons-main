from odoo import models, fields, _, api
from odoo.exceptions import except_orm, UserError

class punishments(models.Model):
    _name = "hr.punishments"
    _description = "Employee Punishments"
    _rec_name = 'employee_id'
    _order = 'seq_name desc'

    seq_name = fields.Char(string='Ref', copy=False, default=lambda self: _('New'))

    type_id = fields.Many2one('hr.employee.disciplinary.type', string='Disciplinary Type')
    allow_date_range = fields.Boolean(related='type_id.allow_date_range')
    allow_payslip = fields.Boolean(related='type_id.allow_payslip')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('approve', 'Approved'),
        ('cancel', 'Cancelled'),
    ], string="State", default='draft', track_visibility='onchange', copy=False)
    employee_id = fields.Many2one('hr.employee', store=True)
    company_id = fields.Many2one('res.company', 'Company', store="True")
    department_id = fields.Many2one('hr.department', 'Department', related='employee_id.department_id', store="True")
    pDate = fields.Datetime(string='Date Requested', default=fields.Datetime.now, readonly=True)
    amount = fields.Float(string='Amount')
    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date')
    note = fields.Text(string='Note')
    old_empid = fields.Char(string="Employee ID", related='employee_id.id_card_no')
    work_location_id = fields.Many2one('stock.location', string='Work/Job Location', domain=[('is_work_loc', '=', True), ('state', '=', 'done')])
    payslip_date = fields.Date(string='Payslip Date')
    
    
    def unlink(self):
        for record in self:
            if record.state !='draft':
                raise UserError(_('Only Draft record can be deleted!.'))
    
    type_of = fields.Selection([
        ('financial', 'Financial'),
        ('suspend', 'Suspend'),
        ('showcase', 'Pending'),
        ('Show_Cause', 'Show Cause'),
        ('warning', 'Warning'),
    ], string='Type', invisible=1)
    
    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        for record in self:
            if record.employee_id:
                record.company_id = record.employee_id.company_id
                record.work_location_id = record.employee_id.work_location_id
    
    @api.onchange('amount')
    def _onchange_amount(self):
        for record in self:
            if record.amount < 0:
                record.amount = 0
                
    @api.depends('employee_id')
    def name_get(self):
        result = []
        for record in self:
            result.append((record.id, record.employee_id.name))
        return result
    
    @api.constrains('from_date', 'to_date')
    def _check_validity_check_in_check_out(self):
        for records in self:
            if records.from_date and records.to_date:
                if records.to_date < records.from_date:
                    raise exceptions.ValidationError(_('"To" time cannot be earlier than "From" time.'))
                
    def action_cancel(self):
        self.state = 'cancel'
    
    def action_confirm(self):
        for rec in self:
            if rec.allow_payslip and rec.amount <= 0 :
                raise except_orm('Warning', 'You must Enter the Action amount')
            
            rec.seq_name = self.env['ir.sequence'].get('hr_punish_code')
            rec.state='confirm'
            
    def action_approve(self):        
        self.state = 'approve'

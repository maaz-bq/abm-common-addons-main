from odoo import fields, models, api


class dev_loan_document(models.Model):
    _name = 'dev.loan.document'
    _description = 'dev.loan.document'

    sequ_name = fields.Char(string ='Sequence',readonly=True,copy= False)
    name = fields.Char(string = 'Name',required=True)
    employee_id = fields.Many2one('hr.employee',string = 'Employee',required=True)
    loan_id = fields.Many2one('employee.loan',string = 'Loan')
    document = fields.Binary(string ='Document',required=True,copy= False)
    date = fields.Date(string = 'Date',default=fields.Date.today())
    note = fields.Text(string ='Note')
    
    
    @api.model
    def create(self, vals):
        vals['sequ_name'] = self.env['ir.sequence'].next_by_code(
            'dev.loan.document') or 'LOAN/DOC/'
        result = super(dev_loan_document, self).create(vals)
        return result

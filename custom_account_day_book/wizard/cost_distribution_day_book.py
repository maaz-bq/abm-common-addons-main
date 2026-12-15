from odoo import models, fields, _, api
from odoo.exceptions import UserError
from odoo.addons.helper import validator


class CostDistributionDayBookWizard(models.TransientModel):
    _name = 'po.cost.distribution.day.book.wizard'
    _description = 'Purchase Order Cost Distribution'

    partner_id = fields.Many2one('res.partner', required=True, string='PO Partner')  # day book selected partner
    po_lc_id = fields.Many2one('purchase.order.lc', string='PO LC')  # day book selected partner
    cost_partner_id = fields.Many2one('res.partner', string='Cost Vendor', domain="[('supplier_rank', '>', '0')]")  # global partner for particular line
    credit_partner_id = fields.Many2one('res.partner', string='Credit Vendor', required=True, domain="[('supplier_rank', '>', '0')]")  # credit account partner for balance adjustment
    name = fields.Char(string='Name', readonly=True)
    warning_msg = fields.Char(string='Warning', readonly=True)
    po_cost_ref_ids = fields.One2many('po.cost.distribution.day.book.line.wizard', 'head_id',
                                      string='Other COST Line')
    credit_amount = fields.Float(string='Amount', default=0)
    is_editable = fields.Boolean(string="Is Editable?", default=False)
    account_id = fields.Many2one('account.account', string='Credit Account', required=True, ondelete='cascade')
    po_id = fields.Many2one('purchase.order', string='PO Ref.',required=True)
    purchase_type = fields.Selection(related='po_id.po_type')
    credit_narration = fields.Char(string="Credit Narration",required=True)

    @api.model
    def default_get(self, fields):
        res = super(CostDistributionDayBookWizard, self).default_get(fields)
        move_id = self.env.context.get('active_id')
        move_obj = self.env['account.move'].browse(move_id)
        partner_id = move_obj.partner_id
        po_lc_id = move_obj.po_lc_id.id
        res.update({'partner_id': partner_id.id, 'po_lc_id': po_lc_id})
        return res

    @api.onchange('po_id')
    def _onchange_shop_po_id(self):
        move_id = self.env.context.get('active_id')
        move_obj = self.env['account.move'].browse(move_id)
        domain = ([('state', 'not in', ['cancel'])])
        if move_obj.po_lc_id:
            domain.append(('po_lc_id', '=', move_obj.po_lc_id.id))
        return {'domain': {'po_id': domain}}

    @api.onchange('cost_partner_id')
    def onchange_cost_partner_id(self):
        for rec in self.po_cost_ref_ids:
            rec.vendor_id = self.cost_partner_id.id
            
    @api.onchange('po_id')
    def onchange_po_id(self):
        if self.po_id:
            move_id = self.env.context.get('active_id')
            move_obj = self.env['account.move'].browse(move_id)
            po_lc_id = move_obj.po_lc_id.id
            lc_no = move_obj.po_lc_id.lc_no
            if self.po_id.po_lc_id:
                self.po_lc_id = self.po_id.po_lc_id.id
                if self.po_id.po_lc_id.id != po_lc_id:
                    self.warning_msg = 'Warning! PO LC NUmber and Your provided LC Number is not same.'
                else:
                    self.warning_msg = ''
            else:
                self.po_lc_id = None
                if move_obj.po_lc_id:
                    if move_obj.po_lc_id.po_id:
                        self.warning_msg = 'Warning! This LC ('+lc_no+') Already used for another PO ('+move_obj.po_lc_id.po_id.name+'), Please Change The LC.'
                    else:
                        purchase_order_lc = self.env['purchase.order.lc'].search([('vendor_id', '=', self.partner_id.id),('lc_no', '=', move_obj.po_lc_id.lc_no)], limit=1)
                        if purchase_order_lc:
                            self.warning_msg = 'Warning! This PO Dont have a LC Number,' + lc_no + ' will update in PO.'
                        else:
                            self.warning_msg = 'Warning! This PO Vendor ('+self.partner_id.name+') and Chosen LC vendor ('+move_obj.po_lc_id.vendor_id.name+') is not same!'

            if self.po_id.po_lc_id and not po_lc_id:
                self.warning_msg = ''

    def action_day_book_line_creation(self):
        if len(self.po_cost_ref_ids) < 1:
            raise UserError(_("Warning! No PO Cost line!."))

        move_id = self.env.context.get('active_id')
        move_obj = self.env['account.move'].browse(move_id)
        partner_id = move_obj.partner_id

        cost_ref_ids = []
        for rec in self.po_cost_ref_ids:
            cost_ref_ids.append(rec.debit_acc_id.id)
            if rec.total_amount < 1:
                raise UserError(_("Warning! Amount Can't be Zero!."))
        if self.account_id.id in cost_ref_ids:
            raise UserError(_("Warning! Debit and Credit Account Can't be Same!."))

        # PO LC Update
        move_id = self.env.context.get('active_id')
        move_obj = self.env['account.move'].browse(move_id)
        if self.po_id.po_lc_id:
            move_obj.po_lc_id = self.po_id.po_lc_id.id
        else:
            # if this lc already has a po
            if not move_obj.po_lc_id.po_id:
                purchase_order_lc = self.env['purchase.order.lc'].search([('vendor_id', '=', self.partner_id.id), ('lc_no', '=', move_obj.po_lc_id.lc_no)], limit=1)
                # if this lc vendor and given po vendor matched
                if purchase_order_lc:
                    self.po_id.po_lc_id = move_obj.po_lc_id.id

        if self.po_id:
            # creating day book line
            invoice_line = []
            amount = 0
            for rec in self.po_cost_ref_ids:
                moveLineData = {
                    'move_id': move_id,
                    'account_id': rec.debit_acc_id.id,
                    'debit': rec.total_amount,
                    'partner_id': rec.vendor_id.id,
                    'credit': 0,
                    'name': rec.narration,
                }
                invoice_line.append((0, 0, moveLineData))
                amount += rec.total_amount
            moveLineData1 = {
                'move_id': move_id,
                'account_id': self.account_id.id,
                'partner_id': self.credit_partner_id.id,
                'debit': 0,
                'credit': amount,
                'name': self.credit_narration,
            }
            invoice_line.append((0, 0, moveLineData1))
            move_obj.update({
                'line_ids': invoice_line,
                'po_id':self.po_id.id
            })
            move_obj.post()

            # updating particular info
            particular_row = self.env['purchase.order.cost.line'].search([('po_id', '=', self.po_id.id),('is_other_cost_apply', '=', False)])
            if len(particular_row) < 1:
                for rec in self.po_cost_ref_ids:
                    self.create_particulars(rec,move_obj)
            else:
                cost_ids = []
                for rec in particular_row:
                    cost_ids.append(rec.po_cost_particular_id.id)
                for rec in particular_row:
                    for data in self.po_cost_ref_ids:
                        if rec.po_cost_particular_id.id == data.po_cost_particular_id.id:
                            total_amount = rec.total_amount + data.total_amount
                            if rec.reference != False:
                                reference = rec.reference +", "+ move_obj.name
                            else:
                                reference = move_obj.name
                            rec.total_amount = total_amount
                            rec.reference = reference
                        else:
                            if data.po_cost_particular_id.id not in cost_ids:
                                self.create_particulars(data,move_obj)
                                cost_ids.append(data.po_cost_particular_id.id)

        else:
            raise UserError(_("Warning! No PO Selected!."))

    def create_particulars(self,rec,move_obj):
        self.env['purchase.order.cost.line'].create({
            'po_id': self.po_id.id,
            'po_cost_particular_id': rec.po_cost_particular_id.id,
            'vendor_id': rec.vendor_id.id,
            'debit_acc_id': rec.debit_acc_id.id,
            'total_amount': rec.total_amount,
            'reference': move_obj.name
        })


class CostDistributionDayBookWizardLine(models.TransientModel):
    _name = 'po.cost.distribution.day.book.line.wizard'
    _description = 'Purchase Order Other Cost Distribution'

    head_id = fields.Many2one('po.cost.distribution.day.book.wizard', required=True, ondelete='cascade')
    purchase_type = fields.Selection('purchase.order', related='head_id.purchase_type')
    po_cost_particular_id = fields.Many2one('purchase.order.cost.particulars', required=True)
    vendor_id = fields.Many2one('res.partner', string="Vendor", domain="[('supplier_rank', '>', '0')]")
    is_calculate = fields.Boolean(default=True, related="po_cost_particular_id.is_calculate", string="Is Calculate?",
                                  readonly=True)
    name = fields.Char(related="po_cost_particular_id.name", string="Name", readonly=True)
    product_id = fields.Many2one('product.product', related="po_cost_particular_id.product_id")
    debit_acc_id = fields.Many2one('account.account', related="po_cost_particular_id.daybook_acc_id",
                                   string="Day Book Account", readonly=False)
    apply_cost_acc_id = fields.Many2one('account.account', related="po_cost_particular_id.apply_cost_acc_id",
                                   string="Apply Cost Account")
    total_amount = fields.Float(string='Total Amount', required=True, default=0)
    note = fields.Char(string="Note")

    narration = fields.Char(string="Narration",required=True)

    @api.constrains('head_id', 'po_cost_particular_id')
    def _check_unique_constraint_name(self):
        for rec in self:
            msg = 'PO Cost Particular  "%s"' % rec.po_cost_particular_id.name
            envobj = self.env['po.cost.distribution.day.book.line.wizard']
            conditionlist = [('head_id', '=', rec.head_id.id), ('po_cost_particular_id', '=', rec.po_cost_particular_id.id)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)

    @api.onchange('po_cost_particular_id')
    def onchange_po_cost_particular_id(self):
        for rec in self:
            rec.vendor_id = self.head_id.cost_partner_id.id


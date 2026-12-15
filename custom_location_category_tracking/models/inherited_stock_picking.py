# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from ast import literal_eval
from odoo import models, exceptions, fields, _
from odoo.exceptions import UserError

class InheritedStockPicking(models.Model):
    _inherit = 'stock.picking'

    def action_done(self):
        res = super(InheritedStockPicking, self).action_done()
        picking_type = self.picking_type_id.code
        
        if res and picking_type == 'internal':
            is_transfer_journal_loc = self.location_id.is_transfer_journal if self.location_id else True
            is_transfer_journal_dest_loc = self.location_dest_id.is_transfer_journal if self.location_dest_id else True

            #-------- chk internal transfer journal allow or not
            if is_transfer_journal_loc and is_transfer_journal_dest_loc:
                origin = self.origin or self.name
                #partner_id=self.group_id.partner_id.id
                date = self.date_done
                company_id = self.company_id.id

                AccountJournal = self.env['account.journal'].sudo()
                journal_id = AccountJournal.search([('code', '=', _('STJ')), ('company_id', '=', company_id), ('type', '=', 'general')], limit=1).id
                if not journal_id:
                  journal_id = AccountJournal.create({
                    'name': _('Inventory Valuation'),
                    'type': 'general',
                    'code': 'STJ',
                    'company_id': company_id,
                    'show_on_dashboard': False
                  }).id

                #create account move
                move = self._create_account_move(date, origin, int(journal_id), company_id)
                #jobaer changes == putting picking id in journal
                move.picking_id = self.id
                # ----------
                # create account move lines
                self._create_account_move_line(move)

            #---------- Inter company Move Journal
            from_loc_company = self.location_id.inter_company_id or None
            to_loc_company = self.location_dest_id.inter_company_id or None
            if from_loc_company and to_loc_company and from_loc_company != to_loc_company:
                from_company_acc = self.location_id.inter_comp_tr_acc_id or None
                to_company_acc = self.location_dest_id.inter_comp_tr_acc_id or None
                if from_company_acc and to_company_acc and from_company_acc != to_company_acc:
                    AccountJournal2 = self.env['account.journal'].sudo()
                    journal_id2 = AccountJournal2.search([('code', '=', _('MISC')), ('company_id', '=', company_id), ('type', '=', 'general')], limit=1).id
                    if not journal_id2:
                        journal_id2 = AccountJournal2.create({
                            'name': _('Miscellaneous Operations'),
                            'type': 'general',
                            'code': 'MISC',
                            'company_id': company_id,
                            'show_on_dashboard': False
                        }).id
                    # create account move2
                    move2 = self._create_account_move(date, origin, int(journal_id2), company_id)
                    move2.picking_id = self.id

                    #----------
                    #create account move2 line
                    self._create_account_move_line2(move2)

        return res
    
    def _create_account_move(self, dt, ref, journal_id, company_id):
        date_tz_user = fields.Datetime.context_timestamp(self, fields.Datetime.from_string(dt))
        date_tz_user = fields.Date.to_string(date_tz_user)        
        #---------- 
        account_journal_obj = self.env['account.journal'].sudo().search([('id', '=', journal_id)], limit=1)
        if not account_journal_obj:
            raise exceptions.UserError("Account Journal not found!")
        else:
            pass
        #----------
        return self.env['account.move'].sudo().create({
            'ref': ref,
            'journal_id': journal_id,
            'date': self.date_done
            })

    def _create_account_move_line(self, move=None):
        """Create a account move line of receive products or not."""
        if move==None:
            raise UserError(_('Account Move not created!'))
        
        all_lines = []
        
        from_acc_list = []
        from_acc_value_list = []
        
        to_acc_list = []
        to_acc_value_list = []
        
        partner_id=self.group_id.partner_id.id
        receive_name=self.name
        
        #---------------------Product amount-----------------------------
        cat_loc_acc_obj = self.env['cat.loc.acc.settings'].sudo()
        for line in self.move_lines.filtered(lambda a: a.state == 'done'):
            #from_account=line.product_id.categ_id.property_stock_account_input_categ_id
            #to_account=line.product_id.categ_id.property_stock_valuation_account_id
            prod_categ_id = line.product_id.categ_id.id
            from_account = ''
            to_account = ''
            from_account_obj = cat_loc_acc_obj.search([('cat_id', '=', prod_categ_id), ('location_id', '=', line.location_id.id)], limit=1)
            if from_account_obj:
                from_account = from_account_obj[0].account_id
            to_account_obj = cat_loc_acc_obj.search([('cat_id', '=', prod_categ_id), ('location_id', '=', line.location_dest_id.id)], limit=1)
            if to_account_obj:
                to_account = to_account_obj[0].account_id
            
            if from_account and to_account:
                from_account_id = from_account.id
                to_account_id = to_account.id
            else:
                raise UserError(_('Please define Location wise accounts for this product: "%s". Category: "%s"')% (line.product_id.name,line.product_id.categ_id.name))
            
            price_unit = line.price_unit or line.product_id.standard_price
            
            product_amt=round(price_unit*line.product_qty,2)
            
            #-------------------- From Location Acc-----
            if from_account_id not in from_acc_list:
                res_from = {
                    'name': receive_name,
                    'account_id': from_account_id,
                    'debit': ((product_amt < 0) and -product_amt) or 0.0,
                    'credit': ((product_amt > 0) and product_amt) or 0.0,
                    'partner_id': partner_id,                    
                    }
                from_acc_list.append(from_account_id)
                from_acc_value_list.append(res_from)
            else:
                from_res = list(filter(lambda d: d['account_id'] == from_account_id, from_acc_value_list))
                for res_from_line in from_res:
                    res_from_line['debit'] = res_from_line['debit'] + ((product_amt < 0) and -product_amt) or 0.0
                    res_from_line['credit'] = res_from_line['credit'] + ((product_amt > 0) and product_amt) or 0.0                    
            #-------------------- To Location Acc------
            if to_account_id not in to_acc_list:
                res_to = {
                    'name': receive_name,
                    'account_id': to_account_id,
                    'debit': ((product_amt > 0) and product_amt) or 0.0,
                    'credit': ((product_amt < 0) and -product_amt) or 0.0,
                    'partner_id': partner_id,
                    }
                to_acc_list.append(to_account_id)
                to_acc_value_list.append(res_to)
            else:
                to_res = list(filter(lambda d: d['account_id'] == to_account_id, to_acc_value_list))
                for res_to_line in to_res:
                    res_to_line['debit'] = res_to_line['debit'] + ((product_amt > 0) and product_amt) or 0.0
                    res_to_line['credit'] = res_to_line['credit'] + ((product_amt < 0) and -product_amt) or 0.0
        
        #-------------------To Acc list---------
        for to_acc_line in to_acc_value_list:    
            res_to_acc = {
                        'name': _(to_acc_line['name']),
                        'account_id': to_acc_line['account_id'],
                        'credit': to_acc_line['credit'],
                        'debit':  to_acc_line['debit'],
                        'partner_id': partner_id,
                        'move_id':move.id,
                        }
            all_lines.append((0, 0, res_to_acc),)        
        #-------------------From Acc list-----------
        for from_line in from_acc_value_list:    
            res_from_acc = {
                        'name': _(from_line['name']),
                        'account_id': from_line['account_id'],
                        'credit': from_line['credit'],
                        'debit':  from_line['debit'],
                        'partner_id': partner_id,
                        'move_id':move.id,
                        }
            all_lines.append((0, 0, res_from_acc),)
            
        #-----------------------------------
        if move:  # check if exist move
            move.sudo().write({'line_ids': all_lines})
            #-------- Journal Post
            move.sudo().post()
        
        return True

    def _create_account_move_line2(self, move=None):
        """Create a account move line of receive products or not."""
        if move == None:
            raise UserError(_('Account Move not created!'))

        from_account = self.location_id.inter_comp_tr_acc_id.id
        to_account = self.location_dest_id.inter_comp_tr_acc_id.id

        from_partner_id = self.location_id.inter_company_id.partner_id.id if self.location_id.inter_company_id.partner_id else None
        to_partner_id = self.location_dest_id.inter_company_id.partner_id.id if self.location_dest_id.inter_company_id.partner_id else None

        all_lines = []
        receive_name = self.name

        total_product_amt = 0
        # ---------------------Product amount-----------------------------
        for line in self.move_lines.filtered(lambda a: a.state == 'done'):
            price_unit = line.price_unit or line.product_id.standard_price
            product_amt = round(price_unit * line.product_qty, 2)
            total_product_amt += product_amt

        # -------------------To Acc list---------
        res_to_acc = {
            'name': receive_name,
            'account_id': to_account,
            'credit': 0,
            'debit': total_product_amt,
            'partner_id': from_partner_id,
            'move_id': move.id,
        }
        all_lines.append((0, 0, res_to_acc), )
        # -------------------From Acc list-----------
        res_from_acc = {
            'name': receive_name,
            'account_id': from_account,
            'credit': total_product_amt,
            'debit': 0,
            'partner_id': to_partner_id,
            'move_id': move.id,
        }
        all_lines.append((0, 0, res_from_acc), )

        # -----------------------------------
        if move:  # check if exist move
            move.sudo().write({'line_ids': all_lines})
            # -------- Journal Post
            move.sudo().post()

        return True

#     @api.multi
#     def do_transfer(self):
#         res= super(InheritedStockPickingAccPurchaseInt, self).do_transfer()
#
#         if (self.is_stock_receive and self.is_qc_fail == False and self.state == 'done'):
#
#             origin=self.origin
#             #partner_id=self.group_id.partner_id.id
#             #date
#             date=self.date_done
#             #move_lines
#             #picking_type_code
#             company_id=self.company_id.id
#
#             AccountJournal = self.env['account.journal']
#             journal_id = AccountJournal.search([('name', '=', _('Stock Journal')), ('company_id', '=', company_id), ('type', '=', 'general')], limit=1).id
#             if not journal_id:
#               journal_id = AccountJournal.create({
#                 'name': _('Stock Journal'),
#                 'type': 'general',
#                 'code': 'STJ',
#                 'company_id': company_id,
#                 'show_on_dashboard': False
#               }).id
#
#             #create account move
#             move = self._create_account_move(date, origin, int(journal_id), company_id)
#
#             #create account move line
#             self._create_account_move_line(move)
#
#             #------------------ Bill Create
#             bill_journal_id = AccountJournal.search([('name', '=', _('Vendor Bills')), ('company_id', '=', company_id), ('type', '=', 'purchase')], limit=1).id
#             if not bill_journal_id:
#               bill_journal_id = AccountJournal.create({
#                 'name': _('Vendor Bills'),
#                 'type': 'purchase',
#                 'code': 'BILL',
#                 'company_id': company_id,
#                 'show_on_dashboard': False
#               }).id
#
#             self.create_account_invoice_from_st_reveive(int(bill_journal_id),company_id)
#
#             #-------------
#         return  res
#
#     def _create_account_move(self, dt, ref, journal_id, company_id):
#         date_tz_user = fields.Datetime.context_timestamp(self, fields.Datetime.from_string(dt))
#         date_tz_user = fields.Date.to_string(date_tz_user)
#         challan_no = self.chalan_no
#         challan_date = self.date_done
#         voucher_date=datetime.datetime.now().date() #self.date_done
#
#         #---------- for voucher type and HO reference
#         voucher_id=''
#         operating_unit_id=''
#         account_journal_obj = self.env['account.journal'].search([('id', '=', journal_id)], limit=1)
#         if not account_journal_obj:
#             raise exceptions.UserError("Account Journal not found!")
#         else:
#             voucher_id=account_journal_obj.pos_voucher_type_id.id
#             operating_unit_id=account_journal_obj.ho_reference_id.id
#
#         if voucher_id=='':
#             raise exceptions.UserError("Required voucher type in Journal!")
#         elif operating_unit_id=='':
#             raise exceptions.UserError("Required HO reference in Journal!")
#         #----------
#
#         return self.env['account.move'].sudo().create({'ref': ref, 'journal_id': journal_id,'voucher_id':voucher_id,'operating_unit_id':operating_unit_id, 'date': voucher_date, 'challan_no': self.chalan_no,'challan_date': self.date_done})
#
#     def _create_account_move_line(self, move=None):
#         """Create a account move line of receive products or not."""
#         if move==None:
#             raise UserError(_('Account Move not created!'))
#
#         all_lines = []
#
#         cat_stock_input_acc_list = []
#         cat_stock_input_acc_value_list = []
#
#         cat_stock_value_acc_list = []
#         cat_stock_value_acc_value_list = []
#
#         partner_id=self.group_id.partner_id.id
#         receive_name=self.name
#
#         #---------------------Product amount-----------------------------
#         for line in self.move_lines.filtered(lambda a: a.state == 'done'):
#             stock_input_account=line.product_id.res_partner_id.property_stock_account_input_account_id or line.product_id.categ_id.property_stock_account_input_categ_id
#             stock_valuation_account=line.product_id.res_partner_id.property_stock_valuation_account_id or line.product_id.categ_id.property_stock_valuation_account_id
#7 
#             if stock_input_account and stock_valuation_account:
#                 stock_input_account_id = stock_input_account.id
#                 stock_valuation_account_id = stock_valuation_account.id
#             else:
#                 raise UserError(_('Please define accounts for this product: "%s-%s".')
#                                 % (line.product_id.name, line.product_id.article_code))
#             #total_product_qty =  total_product_qty + line.qty
#
#             product_amt=round(line.price_unit*line.product_qty,2)
#
#             #-------------------- stock Input Acc------------------
#             if stock_input_account_id not in cat_stock_input_acc_list:
#                 res_cat_stock_input = {
#                     'name': receive_name,
#                     'account_id': stock_input_account_id,
#                     'debit': ((product_amt < 0) and -product_amt) or 0.0,
#                     'credit': ((product_amt > 0) and product_amt) or 0.0,
#                     'partner_id': partner_id,                    
#                     }
#                 cat_stock_input_acc_list.append(stock_input_account_id)
#                 cat_stock_input_acc_value_list.append(res_cat_stock_input)
#             else:
#                 stock_input_res = list(filter(lambda d: d['account_id'] == stock_input_account_id, cat_stock_input_acc_value_list))
#                 for s_inp_line in stock_input_res:
#                     s_inp_line['debit'] = s_inp_line['debit'] + ((product_amt < 0) and -product_amt) or 0.0
#                     s_inp_line['credit'] = s_inp_line['credit'] + ((product_amt > 0) and product_amt) or 0.0
#
#
#             #-------------------- stock valuation Acc------------------
#             if stock_valuation_account_id not in cat_stock_value_acc_list:
#                 res_cat_stock_value = {
#                     'name': receive_name,
#                     'account_id': stock_valuation_account_id,
#                     'debit': ((product_amt > 0) and product_amt) or 0.0,
#                     'credit': ((product_amt < 0) and -product_amt) or 0.0,
#                     'partner_id': partner_id,
#                     }
#                 cat_stock_value_acc_list.append(stock_valuation_account_id)
#                 cat_stock_value_acc_value_list.append(res_cat_stock_value)
#             else:
#                 stock_val_res = list(filter(lambda d: d['account_id'] == stock_valuation_account_id, cat_stock_value_acc_value_list))
#                 for s_v_line in stock_val_res:
#                     s_v_line['debit'] = s_v_line['debit'] + ((product_amt > 0) and product_amt) or 0.0
#                     s_v_line['credit'] = s_v_line['credit'] + ((product_amt < 0) and -product_amt) or 0.0
#
#         #-------------------Stock Valuation Acc list------------------
#         for stock_val_line in cat_stock_value_acc_value_list:    
#             res_cat_stock_val_acc = {
#                         'name': _(stock_val_line['name']),
#                         'account_id': stock_val_line['account_id'],
#                         'credit': stock_val_line['credit'],
#                         'debit':  stock_val_line['debit'],
#                         'partner_id': partner_id,
#                         'move_id':move.id,
#                         }
#             all_lines.append((0, 0, res_cat_stock_val_acc),)
#
#         #-------------------Stock Input Acc list------------------
#         for stock_input_line in cat_stock_input_acc_value_list:    
#             res_cat_stock_inp_acc = {
#                         'name': _(stock_input_line['name']),
#                         'account_id': stock_input_line['account_id'],
#                         'credit': stock_input_line['credit'],
#                         'debit':  stock_input_line['debit'],
#                         'partner_id': partner_id,
#                         'move_id':move.id,
#                         }
#             all_lines.append((0, 0, res_cat_stock_inp_acc),)
#
#         #-----------------------------------
#         if move:  # check if exist move
#             move.sudo().write({'line_ids': all_lines})
#             #-------- Journal Post
#             move.sudo().post()
#
#         return True
#
#     #create bill when stock receive
#     def create_account_invoice_from_st_reveive(self,bill_journal_id,company_id):        
#         partner_id=''
#         po_name=''   
#         purchase_obj = self.env['purchase.order'].search([('name', '=', str(self.origin)), ('company_id', '=', company_id)], limit=1)
#         if purchase_obj:            
#             partner_id=purchase_obj.partner_id
#             po_name=purchase_obj.name
#         if self.partner_id:
#             partner_id = self.partner_id
#
#
#         inv_head = self.env['account.invoice']
#         inv_lines = self.env['account.invoice.line']
#
#         #========================
#         invoice_vals = {
#                 'name': po_name+': '+self.name,
#                 'type': 'in_invoice',
#                 'origin': purchase_obj.name,
#                 'journal_id': bill_journal_id,
#                 'account_id': purchase_obj.partner_id.property_account_payable_id.id,
#                 'date': self.date_done,
#                 'date_invoice': self.date_done,
#                 #'invoice_line_ids': invoice_line_ids,
#                 'partner_id': partner_id.id,
#                 'challan_no': self.chalan_no,
#                 'bill_no': self.bill_no,                
#                 'challan_date': self.date_done,
#             }
#
#         inv_obj=inv_head.create(invoice_vals)
#
#         #for line in purchase_obj.order_line:
#         receive_moves=self.move_lines        
#         for mv in receive_moves:
#             product_id=mv.product_id.id
#             rec_qty=mv.product_uom_qty
#
#             for line in purchase_obj.order_line.filtered(lambda ord_ln: ord_ln.product_id.id == product_id):
#                 data = self._prepare_invoice_line_from_po_line_st_receive(inv_obj,bill_journal_id,line,rec_qty)
#
#                 inv_lines.create(data)
#                 break
#
#         #---------- set tax_line_ids
#         if any(line.invoice_line_tax_ids for line in inv_obj.invoice_line_ids) and not inv_obj.tax_line_ids:
#             inv_obj.compute_taxes()
#
#         #--------------- fillup compute field value
#         self._compute_amount_acc_inv(inv_obj)
#         #-----------
#         return {}
#
#     def _prepare_invoice_line_from_po_line_st_receive(self,inv_obj,bill_journal_id,line,rec_qty):        
# #         if line.product_id.purchase_method == 'purchase':
# #             qty = line.product_qty - line.qty_invoiced
# #         else:
# #             qty = line.qty_received - line.qty_invoiced
#
#         qty = rec_qty
#
#         if float_compare(qty, 0.0, precision_rounding=line.product_uom.rounding) <= 0:
#             qty = 0.0
#         taxes = line.taxes_id
#         invoice_line_tax_ids = line.order_id.fiscal_position_id.map_tax(taxes)
#         invoice_line = self.env['account.invoice.line']
#         data = {
#             'invoice_id':inv_obj.id,
#             'purchase_line_id': line.id,
#             'name': line.order_id.name+': '+line.name,
#             'origin': line.order_id.origin,
#             'uom_id': line.product_uom.id,
#             'product_id': line.product_id.id,
#             'account_id': invoice_line.with_context({'journal_id': bill_journal_id, 'type': 'in_invoice'})._default_account(),
#             'price_unit': line.order_id.currency_id.with_context(date=self.date_done).compute(line.price_unit, line.currency_id, round=False),
#             'quantity': qty,
#             'discount': 0.0,
#             'account_analytic_id': line.account_analytic_id.id,
#             'analytic_tag_ids': line.analytic_tag_ids.ids,
#             'invoice_line_tax_ids': [(6,0,invoice_line_tax_ids.ids)]
#         }
#         #input account get from supplier or product category
#         stock_input_account=line.product_id.res_partner_id.property_stock_account_input_account_id
#
#         account = stock_input_account or invoice_line.get_invoice_line_account('in_invoice', line.product_id, line.order_id.fiscal_position_id, self.env.user.company_id)
#         if account:
#             data['account_id'] = account.id
#         return data
#
#     def _compute_amount_acc_inv(self,inv_obj):
#         round_curr = inv_obj.currency_id.round
#         amount_untaxed = sum(line.price_subtotal for line in inv_obj.invoice_line_ids)
#         amount_tax = sum(round_curr(line.amount) for line in inv_obj.tax_line_ids)
#         amount_total = amount_untaxed + amount_tax
#         amount_total_company_signed = amount_total
#         amount_untaxed_signed = amount_untaxed
#         if inv_obj.currency_id and inv_obj.company_id and inv_obj.currency_id != inv_obj.company_id.currency_id:
#             currency_id = inv_obj.currency_id.with_context(date=inv_obj.date_invoice)
#             amount_total_company_signed = currency_id.compute(amount_total, inv_obj.company_id.currency_id)
#             amount_untaxed_signed = currency_id.compute(amount_untaxed, inv_obj.company_id.currency_id)
#         sign = inv_obj.type in ['in_refund', 'out_refund'] and -1 or 1
#         amount_total_company_signed = amount_total_company_signed * sign
#         amount_total_signed = amount_total * sign
#         amount_untaxed_signed = amount_untaxed_signed * sign
#
#         vals={
#             'amount_untaxed':amount_untaxed,
#             'amount_tax':amount_tax,
#             'amount_total':amount_total,
#             'amount_total_company_signed':amount_total_company_signed,
#             'amount_total_signed':amount_total_signed,
#             'amount_untaxed_signed':amount_untaxed_signed
#             }
#         inv_obj.write(vals)
#
#         return True
#
# class AccountInvoiceIntegrationCDC(models.Model):
#     _inherit = "account.invoice"
#
#     def _prepare_tax_line_vals(self, line, tax):
#         """ Prepare values to create an account.invoice.tax line
#
#         The line parameter is an account.invoice.line, and the
#         tax parameter is the output of account.tax.compute_all().
#         """
#         property_account_vat_id=''
#         #supplier Tax/Vat account
#         if self.type=='in_invoice':
#             property_account_vat_id=line.product_id.res_partner_id.property_account_vat_id.id
#
#
#         vals = {
#             'invoice_id': self.id,
#             'name': tax['name'],
#             'tax_id': tax['id'],
#             'amount': tax['amount'],
#             'base': tax['base'],
#             'manual': False,
#             'sequence': tax['sequence'],
#             'account_analytic_id': tax['analytic'] and line.account_analytic_id.id or False,
#             'account_id': self.type in ('out_invoice', 'in_invoice') and (property_account_vat_id or tax['account_id'] or line.account_id.id) or (tax['refund_account_id'] or line.account_id.id),
#         }
#
#         # If the taxes generate moves on the same financial account as the invoice line,
#         # propagate the analytic account from the invoice line to the tax line.
#         # This is necessary in situations were (part of) the taxes cannot be reclaimed,
#         # to ensure the tax move is allocated to the proper analytic account.
#         if not vals.get('account_analytic_id') and line.account_analytic_id and vals['account_id'] == line.account_id.id:
#             vals['account_analytic_id'] = line.account_analytic_id.id
#
#         return vals
        


#------------------------ Journal Entry
# ac_move_line_list = []
# acc_move_obj = self.env['account.move']
# voucher_id = st.journal_id.pos_voucher_type_id.id
# res_acc_move = {
#     #                     'name': st.journal_id.name
#     'name': '/',
#     'voucher_id':voucher_id,
#     'journal_id': st.journal_id.id,
#     'date': voucher_date, #st.pos_session_id.start_at, #time.strftime("%Y-%m-%d"),
#     'ref': st.display_name, #+ ' - ' + st.display_name,
#     'location_id':session.config_id.stock_location_idline.product_id.res_partner_id.property_stock_valuation_account_id or .id,
# }
# acc_move_id = acc_move_obj.create(res_acc_move)
# #print 'res_acc_move----1a----',res_acc_move
# if acc_move_id:
#     debit_amount = st.total_entry_encoding
#     if commission_account_id and commission_parcent>0:
#         commission_amount = round((st.total_entry_encoding * commission_parcent)/100,2)
#         debit_amount = st.total_entry_encoding - commission_amount
#         ac_journal_comm_dr = {
#             'name': _(st.journal_id.name) + " "+' Commission', # order.name,
#             'account_id': commission_account_id,
#             'credit': 0.0,
#             'debit': commission_amount,
#             'statement_id': st.id,
#             'move_id': acc_move_id.id,
#             'ref': st.display_name,# + ' - ' + st.display_name,
#             'operating_unit_id':shop_operating_unit_id,
#         }
#         ac_move_line_list.append((0, 0, ac_journal_comm_dr), )
#         #print 'ac_journal_comm_dr---DR-----',ac_journal_comm_dr
#     ac_journal_acc_dr = {
#         'name': _(st.pos_session_id.config_id.name),  # order.name,
#         'account_id': debit_account_id,
#         'credit': 0.0,
#         'debit': debit_amount,
#         'statement_id': st.id,
#         'move_id': acc_move_id.id,
#         'ref': st.display_name,# + ' - ' + st.display_name,
#         'operating_unit_id':ho_ref_id,
#     }
#     ac_move_line_list.append((0, 0, ac_journal_acc_dr), )
#     #print 'ac_journal_acc_dr---DR-----',ac_journal_acc_dr
#     pos_receivable_acc_cr = {
#         'name': _(st.pos_session_id.config_id.name),  # order.name,
#         'account_id': credit_account_id,
#         'credit': st.total_entry_encoding,
#         'debit': 0.0,
#         'statement_id': st.id,
#         'move_id': acc_move_id.id,
#         'ref': st.display_name,# + ' - ' + st.display_name,
#         'operating_unit_id':shop_operating_unit_id,
#     }
#     ac_move_line_list.append((0, 0, pos_receivable_acc_cr), )
#     #print 'pos_receivable_acc_cr---CR-----',pos_receivable_acc_cr
# if acc_move_id:  # In case no order was changed
#     #print 'ac_move_line_list---before-----',ac_move_line_list
#     acc_move_id.sudo().write({'line_ids': ac_move_line_list})
#     #print 'ac_move_line_list---after-----'
#     #only cash payment posted
#     if st.journal_type == 'cash':
#         acc_move_id.sudo().post()
#
# st.message_post(body=_('Statement %s confirmed, journal items were created.') % (st.name,))
# #------- end auto journal entry

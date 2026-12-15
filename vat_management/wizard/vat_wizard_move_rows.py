# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import _, models
from odoo.exceptions import UserError

from .vat_data_send_wizard import VAT_STTS_FLAG


class VatDataSendWizard(models.TransientModel):
    _inherit = 'vat.data.send.wizard'

    def _vat_customer_code(self, partner):
        partner = partner.commercial_partner_id if partner else partner
        if not partner:
            return ''
        return self._vat_text(partner.partner_code)

    def _vat_supplier_code(self, partner):
        partner = partner.commercial_partner_id if partner else partner
        if not partner:
            return ''
        return self._vat_text(partner.partner_code or partner.vendor_code)

    def _vat_partner_street_concat(self, partner):
        """Same as zi_team_bridge v4 customer ``address``: street + street2."""
        partner = partner.commercial_partner_id if partner else partner
        if not partner:
            return ''
        return '%s%s' % (partner.street or '', partner.street2 or '')

    def _vat_branch_location_for_picking(self, picking):
        """``stock.location`` marked VAT Sale Branch with ``store_no`` (SO shop, then source)."""
        if not picking:
            return self.env['stock.location']
        order = picking.sale_id
        shop = getattr(order, 'shop_id', False) if order else False
        if shop and shop.vat_sale_branch and (shop.store_no or '').strip():
            return shop
        location = picking.location_id
        if location and location.vat_sale_branch and (location.store_no or '').strip():
            return location
        return self.env['stock.location']

    def _vat_branch_info_id_from_store_no(self, store_no):
        """``SALESINFO`` / ``PURCHASEINFO`` ``BRANCHINFOID`` — full ``stock.location.store_no``."""
        text = self._vat_text(store_no)
        if not text:
            raise UserError(_(
                'VAT BRANCHINFOID requires Location No (store_no) on the shop location.'
            ))
        return text

    def _vat_branch_info_id(self, company=None, location=None, picking=None):
        del company
        if picking and not location:
            location = self._vat_branch_location_for_picking(picking)
        if not location or not location.store_no:
            label = picking.name if picking else (location.display_name if location else '')
            raise UserError(_(
                'VAT BRANCHINFOID requires a VAT Sale Branch location with Location No '
                '(store_no). Mark the branch on the location form, then retry. %s'
            ) % label)
        return self._vat_branch_info_id_from_store_no(location.store_no)

    def _vat_sales_type_id(self, order):
        if not order:
            return 4
        value = getattr(order, 'vat_sales_type_id', False)
        if value:
            return int(value)
        return 4

    def _vat_vehicle_details(self, order):
        if not order:
            return ''
        parts = []
        for attr in ('vehicle_no', 'vehicle_details'):
            text = getattr(order, attr, False)
            if text:
                parts.append(str(text).strip())
        return self._vat_text(' / '.join(parts))

    def _vat_product_vat_rate(self, product):
        if not product:
            return None
        tax = product.taxes_id[:1]
        if not tax:
            return None
        return tax.amount

    def _vat_sale_unit_price(self, product):
        """``SALESINFO.UNIT_PRICE`` — VAT-inclusive unit price from product master."""
        if not product:
            return self._vat_num(0)
        return self._vat_num(product.list_price)

    def _vat_assert_delivery_product_codes(self, move_lines):
        """Fail the whole delivery when any qty line lacks a usable PRODUCT_CODE."""
        move_lines = move_lines.filtered(lambda line: line.qty_done > 0 and line.product_id)
        by_picking = {}
        for line in move_lines:
            by_picking.setdefault(line.picking_id, line.env['stock.move.line'])
            by_picking[line.picking_id] |= line
        for picking, lines in by_picking.items():
            # Validate against all done qty lines on the picking, not only the subset.
            pool = picking.move_line_ids.filtered(
                lambda line: line.qty_done > 0 and line.product_id
            )
            bad = pool.filtered(lambda line: not self._product_vat_code(line.product_id))
            if bad:
                names = ', '.join(sorted({
                    line.product_id.display_name for line in bad
                }))
                raise UserError(_(
                    'Delivery %s cannot be sent to VAT: PRODUCT_CODE is missing '
                    'or invalid on product(s): %s. Fix the product code, then retry. '
                    'See VAT drain Failure CSV for ops tracking.'
                ) % (picking.name or picking.id, names))

    def _vat_sale_product_code_key(self, move_line):
        return self._product_vat_code(move_line.product_id)

    def _vat_sale_move_lines_same_row(self, move_lines, product=None):
        """Delivery move lines merged into one SALESINFO row (same picking + product)."""
        move_lines = move_lines.filtered(lambda line: line.qty_done > 0 and line.product_id)
        if not move_lines:
            return move_lines
        picking = move_lines[0].picking_id
        product = product or move_lines[0].product_id
        code = self._product_vat_code(product)
        return picking.move_line_ids.filtered(
            lambda line: (
                line.qty_done > 0
                and line.product_id
                and self._product_vat_code(line.product_id) == code
            )
        )

    def _vat_product_is_finished_goods(self, product):
        if not product:
            return False
        return any(product.product_tmpl_id.product_tags_ids.mapped('vat_finished_goods'))

    def _vat_invoice_line_map_for_sale_move_lines(self, move_lines):
        """Map done delivery move lines to posted customer invoice lines."""
        move_lines = move_lines.filtered(
            lambda line: line.move_id.sale_line_id and line.product_id,
        )
        invoice_map = {}
        for line in move_lines:
            sale_line = line.move_id.sale_line_id
            candidates = sale_line.invoice_lines.filtered(
                lambda aml: (
                    aml.move_id.state == 'posted'
                    and aml.move_id.type in ('out_invoice', 'out_refund')
                    and aml.product_id == line.product_id
                    and not aml.exclude_from_invoice_tab
                )
            )
            if not candidates:
                continue
            invoices = candidates.filtered(
                lambda aml: aml.move_id.type == 'out_invoice',
            )
            chosen = (invoices or candidates).sorted(key=lambda aml: aml.id)[-1]
            invoice_map[line.id] = chosen
        return invoice_map

    def _prepare_sale_row(self, move_line, product_qty=None):
        """SALESINFO row for a delivery move line.

        API upsert key is ``(ORDERNO, PRODUCT_CODE)``. ``SALESINFOID`` is always ``0``.
        Multiple serial move lines for the same product on one delivery share one
        row; use :meth:`_prepare_sale_rows_from_move_lines` or pass summed
        ``product_qty``.
        """
        picking = move_line.picking_id
        order = picking.sale_id
        partner = picking.partner_id
        product = move_line.product_id
        if not self._vat_product_is_finished_goods(product):
            raise UserError(_(
                'Delivery %s cannot be sent to VAT: product %s is not tagged '
                'VAT finished goods.'
            ) % (picking.name or picking.id, product.display_name))
        product_code = self._product_vat_code(product)
        if not product_code:
            raise UserError(_(
                'Delivery %s cannot be sent to VAT: PRODUCT_CODE is missing '
                'or invalid on product %s. Fix the product code, then retry.'
            ) % (picking.name or picking.id, product.display_name))
        values = {
            'SALESINFOID': 0,
            'SALES_TYPEID': self._vat_sales_type_id(order),
            'BRANCHINFOID': self._vat_branch_info_id(picking=picking),
            'CUSTOMER_CODE': self._vat_customer_code(partner),
            'ORDERNO': self._vat_text(picking.name),
            'DELIVERY_PLACE': self._vat_text(self._vat_partner_street_concat(partner)),
            'DELIVERYDATE': self._vat_date(picking.date_done),
            # Same as DELIVERYDATE for local delivery-based sales (consultant).
            'INVOICE_DATE': self._vat_date(picking.date_done),
            'VEHICLE_DETAILS': self._vat_vehicle_details(order),
            'CONTACTNO': self._vat_text(getattr(order, 'vehicle_contact_no', '') if order else ''),
            'PRODUCT_CODE': product_code,
            'PRODUCT_QTY': self._vat_num(
                move_line.qty_done if product_qty is None else product_qty,
            ),
            'UNIT_PRICE': self._vat_sale_unit_price(product),
            'STTS_FLAG': VAT_STTS_FLAG,
        }
        sd_price = getattr(product, 'sd_price', None)
        if sd_price:
            values['SDAPRV_PRICE'] = self._vat_num(sd_price)
        sd_percent = getattr(product, 'sd_percent', None)
        if sd_percent:
            values['SD_PRICE'] = self._vat_num(sd_percent)
        vat_rate = self._vat_product_vat_rate(product)
        if vat_rate is not None:
            values['VAT_RATE'] = self._vat_num(vat_rate)
        if order:
            values['SALE_CURRENCY'] = self._vat_text(order.currency_id.name)
            rate = getattr(order, 'currency_rate', False)
            if rate and order.currency_id != order.company_id.currency_id:
                values['CURR_RATE'] = self._vat_num(rate)
        if move_line.lot_id:
            values['BATCHNO'] = self._vat_text(move_line.lot_id.name)
        return self._compact_row(
            values, ('SALESINFOID', 'ORDERNO', 'PRODUCT_CODE', 'CUSTOMER_CODE'),
        )

    def _prepare_sale_row_for_move_line_group(self, move_lines):
        """One SALESINFO payload row for move lines sharing picking + PRODUCT_CODE."""
        move_lines = move_lines.filtered(lambda line: line.qty_done > 0 and line.product_id)
        if not move_lines:
            raise UserError(_('No quantity on delivery move lines for SALESINFO.'))
        self._vat_assert_delivery_product_codes(move_lines)
        rep = move_lines.sorted(key=lambda line: line.id)[0]
        product_qty = sum(move_lines.mapped('qty_done'))
        row = self._prepare_sale_row(rep, product_qty=product_qty)
        lots = move_lines.mapped('lot_id').exists()
        if len(lots) == 1:
            row['BATCHNO'] = self._vat_text(lots.name)
        elif len(lots) > 1:
            row.pop('BATCHNO', None)
        return row

    def _prepare_sale_rows_from_move_lines(self, move_lines):
        """Build SALESINFO rows; aggregate qty per delivery + PRODUCT_CODE."""
        move_lines = move_lines.filtered(
            lambda line: (
                line.qty_done > 0
                and line.product_id
                and self._vat_product_is_finished_goods(line.product_id)
            )
        )
        if not move_lines:
            return []
        self._vat_assert_delivery_product_codes(move_lines)
        groups = {}
        for line in move_lines.sorted(key=lambda record: record.id):
            code = self._vat_sale_product_code_key(line)
            key = (line.picking_id.id, code)
            groups.setdefault(key, line.env['stock.move.line'])
            groups[key] |= line
        rows = []
        for key in sorted(groups.keys(), key=lambda item: (item[0], item[1])):
            rows.append(self._prepare_sale_row_for_move_line_group(groups[key]))
        return rows

    def _prepare_credit_note_row(self, line):
        if not self._vat_product_is_finished_goods(line.product_id):
            raise UserError(_(
                'Credit note %s cannot be sent to VAT: product %s is not tagged '
                'VAT finished goods.'
            ) % (line.move_id.name or line.move_id.id, line.product_id.display_name))
        move = line.move_id
        origin = move.reversed_entry_id
        values = {
            'COMPANYINFOID': self._vat_company_info_id(move.company_id),
            'NOTE_TYPE': 1,
            'NOTE_NO': self._vat_text(move.name),
            'NOTE_DATE': self._vat_date(move.invoice_date),
            'ITEM_CODE': self._product_vat_code(line.product_id),
            'QUANTITY': self._vat_num(line.quantity),
            'UNITPRICE': self._vat_num(line.price_unit),
            'VAT_AMOUNT': self._vat_num((line.price_total or 0.0) - (line.price_subtotal or 0.0)),
            'TOTAL_VALUE': self._vat_num(line.price_total),
            'STTS_FLAG': VAT_STTS_FLAG,
        }
        if origin:
            values['INVOICE_NO'] = self._vat_text(origin.name)
            values['INVOICE_DATE'] = self._vat_date(origin.invoice_date)
        return self._compact_row(values, ('NOTE_NO', 'ITEM_CODE'))

    def _vat_supplier_vat_rate(self, product):
        if not product:
            return None
        tax = product.supplier_taxes_id[:1]
        if not tax:
            return None
        return tax.amount

    def _vat_purchase_challan_beno(self, picking):
        if not picking:
            return ''
        return self._vat_text(picking.name)

    def _vat_purchase_challan_bedate(self, picking):
        if not picking:
            return ''
        return self._vat_date(picking.date_done)

    def _vat_purchase_type(self, order):
        po_type = getattr(order, 'po_type', False)
        if po_type == 'foreign':
            return 1
        return 2

    def _vat_purchase_lc_no(self, order):
        po_lc = getattr(order, 'po_lc_id', False)
        if po_lc:
            return self._vat_text(po_lc.lc_no or po_lc.display_name)
        return self._vat_text(getattr(order, 'lc_no', False))

    def _vat_purchase_lc_date(self, order):
        lc_date = getattr(order, 'lc_opening_date', False)
        return self._vat_date(lc_date)

    def _vat_branch_info_id_for_receipt(self, picking):
        if not picking:
            raise UserError(_('VAT purchase send requires a stock picking.'))
        location = picking.location_dest_id
        store_no = (location.store_no or '').strip() if location else ''
        if not store_no:
            raise UserError(_(
                'Receipt %s cannot be sent to VAT: Location No (store_no) is missing '
                'on the destination location.'
            ) % (picking.name or picking.id))
        return self._vat_branch_info_id_from_store_no(store_no)

    def _vat_purchase_product_code_key(self, move_line):
        return self._product_vat_code(move_line.product_id)

    def _vat_purchase_move_lines_same_row(self, move_lines, product=None):
        move_lines = move_lines.filtered(lambda line: line.qty_done > 0 and line.product_id)
        if not move_lines:
            return move_lines
        picking = move_lines[0].picking_id
        product = product or move_lines[0].product_id
        code = self._product_vat_code(product)
        return picking.move_line_ids.filtered(
            lambda line: (
                line.qty_done > 0
                and line.product_id
                and self._product_vat_code(line.product_id) == code
            )
        )

    def _vat_assert_receipt_product_codes(self, move_lines):
        move_lines = move_lines.filtered(lambda line: line.qty_done > 0 and line.product_id)
        by_picking = {}
        for line in move_lines:
            by_picking.setdefault(line.picking_id, line.env['stock.move.line'])
            by_picking[line.picking_id] |= line
        for picking, lines in by_picking.items():
            pool = picking.move_line_ids.filtered(
                lambda line: (
                    line.qty_done > 0
                    and line.product_id
                    and self._vat_product_is_finished_goods(line.product_id)
                )
            )
            bad = pool.filtered(lambda line: not self._product_vat_code(line.product_id))
            if bad:
                names = ', '.join(sorted({line.product_id.display_name for line in bad}))
                raise UserError(_(
                    'Receipt %s cannot be sent to VAT: ITEM_CODE is missing '
                    'or invalid on product(s): %s.'
                ) % (picking.name or picking.id, names))

    def _vat_assert_receipt_prep(self, move_lines):
        """Block rules B1–B6 for receipts touched by these move lines."""
        move_lines = move_lines.filtered(
            lambda line: (
                line.qty_done > 0
                and line.product_id
                and self._vat_product_is_finished_goods(line.product_id)
            )
        )
        if not move_lines:
            return
        self._vat_assert_receipt_product_codes(move_lines)
        by_picking = {}
        for line in move_lines:
            by_picking.setdefault(line.picking_id, line.env['stock.move.line'])
            by_picking[line.picking_id] |= line
        for picking, fg_lines in by_picking.items():
            po = picking.purchase_id
            if not po:
                raise UserError(_(
                    'Receipt %s cannot be sent to VAT: no linked purchase order.'
                ) % (picking.name or picking.id))
            self._vat_branch_info_id_for_receipt(picking)
            partner = po.partner_id.commercial_partner_id
            if not partner.supplier_sync_ok:
                raise UserError(_(
                    'Receipt %s cannot be sent to VAT: supplier %s is not yet '
                    'sent to the VAT API.'
                ) % (picking.name or picking.id, partner.display_name))
            missing_po_line = fg_lines.filtered(lambda line: not line.move_id.purchase_line_id)
            if missing_po_line:
                raise UserError(_(
                    'Receipt %s cannot be sent to VAT: FG line(s) lack a purchase order line.'
                ) % (picking.name or picking.id))
            unsent_product = fg_lines.filtered(
                lambda line: not line.product_id.product_sync_ok,
            )
            if unsent_product:
                names = ', '.join(sorted({line.product_id.display_name for line in unsent_product}))
                raise UserError(_(
                    'Receipt %s cannot be sent to VAT: product(s) not yet sent: %s.'
                ) % (picking.name or picking.id, names))
            price_by_code = {}
            for line in fg_lines:
                code = self._vat_purchase_product_code_key(line)
                price = line.move_id.purchase_line_id.price_unit
                prev = price_by_code.get(code)
                if prev is not None and abs(prev - price) > 1e-9:
                    raise UserError(_(
                        'Receipt %s cannot be sent to VAT: ITEM_CODE %s has '
                        'more than one UNIT_PRICE on this receipt.'
                    ) % (picking.name or picking.id, code))
                price_by_code[code] = price

    def _prepare_purchase_row(self, move_line, product_qty=None):
        picking = move_line.picking_id
        po = picking.purchase_id
        if not po:
            raise UserError(_(
                'Receipt %s cannot be sent to VAT: no linked purchase order.'
            ) % (picking.name or picking.id))
        product = move_line.product_id
        if not self._vat_product_is_finished_goods(product):
            raise UserError(_(
                'Receipt %s cannot be sent to VAT: product %s is not tagged '
                'VAT finished goods.'
            ) % (picking.name or picking.id, product.display_name))
        po_line = move_line.move_id.purchase_line_id
        if not po_line:
            raise UserError(_(
                'Receipt %s cannot be sent to VAT: move line has no purchase order line.'
            ) % (picking.name or picking.id))
        is_rebatable = po.is_rebatable if 'is_rebatable' in po._fields else '0'
        try:
            rebatable_flag = int(is_rebatable or 0)
        except (TypeError, ValueError):
            rebatable_flag = 0
        values = {
            'BRANCHINFOID': self._vat_branch_info_id_for_receipt(picking),
            'PURCHASE_TYPE': self._vat_purchase_type(po),
            'SUPPLIER_CODE': self._vat_supplier_code(po.partner_id),
            'CHALLAN_BENO': self._vat_purchase_challan_beno(picking),
            'CHALLAN_BEDATE': self._vat_purchase_challan_bedate(picking),
            'RECEIVE_DATE': self._vat_date(picking.date_done),
            'PONO': self._vat_text(po.name),
            'PODATE': self._vat_date(po.date_order),
            'PAYMENT_TYPE': 2,
            'ITEM_TYPE': 1,
            'ITEM_CODE': self._product_vat_code(product),
            'RECEIVE_QTY': self._vat_num(
                move_line.qty_done if product_qty is None else product_qty,
            ),
            'UNIT_PRICE': self._vat_num(po_line.price_unit),
            # Amounts are PO-level (Vat Details); same values on every ITEM_CODE row.
            'AMTEXAMVAT': self._vat_num(po.sudo().amtexamvat),
            'ATV_VALUE': self._vat_num(po.sudo().atv_value),
            'VAT_AMT': self._vat_num(po.sudo().vat_amt),
            'SD_VALUE': self._vat_num(po.sudo().sd_value),
            'AIT_VALUE': self._vat_num(po.sudo().ait_value),
            'CD_VALUE': self._vat_num(po.sudo().cd_value),
            'RD_VALUE': self._vat_num(po.sudo().rd_value),
            'CFDUTIES': self._vat_num(po.sudo().cfduties),
            'ISREBATABLE': rebatable_flag,
            'STTS_FLAG': VAT_STTS_FLAG,
        }
        lc_no = self._vat_purchase_lc_no(po)
        if lc_no:
            values['LCNO'] = lc_no
        lc_date = self._vat_purchase_lc_date(po)
        if lc_date:
            values['LCDATE'] = lc_date
        remarks = getattr(po, 'ref_no', False) if po else False
        if remarks:
            values['PURCHASE_REMARKS'] = self._vat_text(remarks)
        vat_rate = self._vat_supplier_vat_rate(product)
        if vat_rate is not None:
            values['VAT_RATE'] = self._vat_num(vat_rate)
        return self._compact_row(values, ('CHALLAN_BENO', 'ITEM_CODE'))

    def _prepare_purchase_row_for_move_line_group(self, move_lines):
        move_lines = move_lines.filtered(lambda line: line.qty_done > 0 and line.product_id)
        if not move_lines:
            raise UserError(_('No quantity on receipt move lines for PURCHASEINFO.'))
        self._vat_assert_receipt_prep(move_lines)
        rep = move_lines.sorted(key=lambda line: line.id)[0]
        product_qty = sum(move_lines.mapped('qty_done'))
        return self._prepare_purchase_row(rep, product_qty=product_qty)

    def _prepare_purchase_rows_from_move_lines(self, move_lines):
        move_lines = move_lines.filtered(
            lambda line: (
                line.qty_done > 0
                and line.product_id
                and self._vat_product_is_finished_goods(line.product_id)
            )
        )
        if not move_lines:
            return []
        self._vat_assert_receipt_prep(move_lines)
        groups = {}
        for line in move_lines.sorted(key=lambda record: record.id):
            code = self._vat_purchase_product_code_key(line)
            key = (line.picking_id.id, code)
            groups.setdefault(key, line.env['stock.move.line'])
            groups[key] |= line
        rows = []
        for key in sorted(groups.keys(), key=lambda item: (item[0], item[1])):
            rows.append(self._prepare_purchase_row_for_move_line_group(groups[key]))
        return rows

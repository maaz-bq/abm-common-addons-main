import logging
from datetime import datetime

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class ProductDeliveryReceive(models.Model):
    _name = "product.cost.history"
    _description = "Cost Price History"
    _order = "id desc"

    product_id = fields.Many2one('product.product', 'Product')
    categ_id = fields.Many2one('product.category', 'Product Category')
    old_standard_price = fields.Float('Old Cost')
    new_standard_price = fields.Float('New Cost')
    date_ext = fields.Datetime("Modified Date", readonly=True)
    purchase_ref = fields.Char(string='Reference')
    origin_ref = fields.Char(string='Origin Reference')
    old_other_cost = fields.Float('Old Other Cost')
    new_other_cost = fields.Float('New Other Cost')
    old_quantity = fields.Float('Old Quantity')
    new_quantity = fields.Float('New Quantity')
    operation_type = fields.Selection([
        ('incoming', 'Stock In'),
        ('other_cost_apply', 'Other Cost Apply'),
        ('outgoing', 'Stock Out'),
        ('mrp_operation', 'Manufacture'),
        ('internal', 'Internal Transfer'),
        ('manual_cost', 'Manual Cost Price Update'),
        ('manual_other', 'Manual Other Cost Update'),
    ], string='Operation Type')
    source_create_date = fields.Datetime("Source Create Date", readonly=True)
    total_old_cost = fields.Float(
        string='Total Old Cost',
        compute='_compute_cost_change_metrics',
        store=True,
    )
    total_new_cost = fields.Float(
        string='Total New Cost',
        compute='_compute_cost_change_metrics',
        store=True,
    )
    cost_change_prcnt = fields.Float(
        string='Cost Change %',
        compute='_compute_cost_change_metrics',
        store=True,
        digits=(16, 4),
    )
    threshold_exceeded = fields.Boolean(
        string='Above Threshold',
        compute='_compute_threshold_exceeded',
        store=True,
        help='Cost change percentage exceeds the configured threshold.',
    )

    @api.depends(
        'old_standard_price', 'new_standard_price',
        'old_other_cost', 'new_other_cost',
    )
    def _compute_cost_change_metrics(self):
        for rec in self:
            rec.total_old_cost = rec.old_standard_price + rec.old_other_cost
            rec.total_new_cost = rec.new_standard_price + rec.new_other_cost
            if rec.total_old_cost:
                rec.cost_change_prcnt = (
                    (rec.total_new_cost - rec.total_old_cost) * 100.0
                    / rec.total_old_cost
                )
            elif rec.total_new_cost:
                rec.cost_change_prcnt = 100.0
            else:
                rec.cost_change_prcnt = 0.0

    @api.depends('cost_change_prcnt', 'product_id')
    def _compute_threshold_exceeded(self):
        Settings = self.env['product.cost.history.alert.settings']
        for rec in self:
            company = rec.product_id.company_id or self.env.company
            settings = Settings.search(
                [('company_id', '=', company.id)], limit=1,
            )
            threshold = (
                settings.threshold_percent if settings else 40.0
            )
            rec.threshold_exceeded = abs(rec.cost_change_prcnt) > threshold

    def _format_datetime(self, value):
        if not value:
            return ''
        return fields.Datetime.to_string(value)

    def _send_cost_change_alert_email(self, force=False):
        Settings = self.env['product.cost.history.alert.settings']
        sent_count = 0
        for rec in self:
            if not force and not rec.threshold_exceeded:
                continue
            company = rec.product_id.company_id or rec.env.company
            settings = Settings.get_for_company(company)
            recipients = settings._email_list()
            if not recipients:
                if force:
                    raise UserError(_(
                        'No stakeholder emails configured. Add recipients under '
                        'Inventory → Configuration → Cost Change Alert Settings.'
                    ))
                continue
            operation_label = dict(
                rec._fields['operation_type'].selection
            ).get(rec.operation_type, rec.operation_type or '')
            body = _(
                '<p>A product cost change exceeded the alert threshold '
                '(%(threshold).2f%%).</p>'
                '<table border="1" cellpadding="4" cellspacing="0">'
                '<tr><td><strong>Product</strong></td>'
                '<td>%(product)s</td></tr>'
                '<tr><td><strong>Category</strong></td>'
                '<td>%(category)s</td></tr>'
                '<tr><td><strong>Operation Type</strong></td>'
                '<td>%(operation)s</td></tr>'
                '<tr><td><strong>Reference</strong></td>'
                '<td>%(purchase_ref)s</td></tr>'
                '<tr><td><strong>Origin Reference</strong></td>'
                '<td>%(origin_ref)s</td></tr>'
                '<tr><td><strong>Source Create Date</strong></td>'
                '<td>%(source_create_date)s</td></tr>'
                '<tr><td><strong>Modified Date</strong></td>'
                '<td>%(date_ext)s</td></tr>'
                '<tr><td><strong>Total Old Cost</strong></td>'
                '<td>%(total_old).2f</td></tr>'
                '<tr><td><strong>Total New Cost</strong></td>'
                '<td>%(total_new).2f</td></tr>'
                '<tr><td><strong>Cost Change %%</strong></td>'
                '<td>%(change_prcnt).4f</td></tr>'
                '</table>'
            ) % {
                'threshold': settings.threshold_percent,
                'product': rec.product_id.display_name,
                'category': rec.categ_id.display_name or '',
                'operation': operation_label,
                'purchase_ref': rec.purchase_ref or '',
                'origin_ref': rec.origin_ref or '',
                'source_create_date': rec._format_datetime(rec.source_create_date),
                'date_ext': rec._format_datetime(rec.date_ext),
                'total_old': rec.total_old_cost,
                'total_new': rec.total_new_cost,
                'change_prcnt': rec.cost_change_prcnt,
            }
            if force:
                subject = _('[TEST] Cost change alert: %s (%.2f%%)') % (
                    rec.product_id.display_name,
                    rec.cost_change_prcnt,
                )
                body = _(
                    '<p><strong>Test email</strong> — content from cost history '
                    'record #%(record_id)s (not a new cost event).</p>'
                ) % {'record_id': rec.id} + body
            else:
                subject = _('Cost change alert: %s (%.2f%%)') % (
                    rec.product_id.display_name,
                    rec.cost_change_prcnt,
                )
            Mail = self.env['mail.mail'].sudo()
            for email_to in recipients:
                mail = Mail.create({
                    'subject': subject,
                    'body_html': body,
                    'email_to': email_to,
                    'auto_delete': True,
                })
                mail.send()
                sent_count += 1
        return sent_count

    @api.model
    def action_send_test_alert_from_latest(self):
        """Send alert email using the newest line on the Cost Change Alerts list."""
        company_id = self.env.context.get('test_alert_company_id') or self.env.company.id
        latest = self.search(
            [
                ('threshold_exceeded', '=', True),
                '|',
                ('product_id.company_id', '=', False),
                ('product_id.company_id', '=', company_id),
            ],
            order='date_ext desc, id desc',
            limit=1,
        )
        if not latest:
            raise UserError(_(
                'No lines on Cost Change Alerts. The dashboard only shows '
                'cost history rows above the configured threshold.'
            ))
        sent = latest._send_cost_change_alert_email(force=True)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Test email sent'),
                'message': _(
                    'Used alert line #%(id)s (%(product)s). '
                    '%(count)s message(s) queued.'
                ) % {
                    'id': latest.id,
                    'product': latest.product_id.display_name,
                    'count': sent,
                },
                'type': 'success',
                'sticky': False,
            },
        }

    @api.model
    def create(self, vals):
        records = super(ProductDeliveryReceive, self).create(vals)
        records._send_cost_change_alert_email()
        return records


class ProductProduct(models.Model):
    _inherit = 'product.product'

    delivery_rcv_id = fields.One2many('product.cost.history', 'product_id', 'Price', readonly=True)

    def sync_product_body_other_cost_with_quant(self):
        for product_id in self.env.context.get("active_ids"):
            stock_rows = self.env['stock.quant'].search([
                ('product_id', '=', product_id),
                ('quantity', '>', 0),
                ('location_id.usage', '=', 'internal'),
            ])
            product = self.env['product.product'].browse(product_id)
            for row in stock_rows:
                row._set_other_cost_on_stock_quant(product.other_cost)

    def sync_product_body_other_cost_with_current_stock_history(self, start_date, end_date):
        for product_id in self.env.context.get("active_ids"):
            stock_history_rows = self.env['current.stock.history'].search([
                ('product_id', '=', product_id),
                ('date', '>=', start_date),
                ('date', '=', end_date),
            ])
            for row in stock_history_rows:
                row.unit_other_cost = row.product_id.other_cost
                row.unit_other_cost_quant = row.quantity * row.product_id.other_cost

    def _all_internal_qty(self, product_id):
        stock_rows = self.env['stock.quant'].search([
            ('product_id', '=', product_id),
            ('quantity', '>', 0),
            ('location_id.usage', '=', 'internal'),
        ])
        return sum(stock_rows.mapped('quantity'))

    def _cost_history_vals(self, product, operation_type, **extra):
        return {
            'old_standard_price': extra['old_standard_price'],
            'new_standard_price': extra.get('new_standard_price', product.standard_price),
            'old_other_cost': extra['old_other_cost'],
            'new_other_cost': extra.get('new_other_cost', product.other_cost),
            'old_quantity': extra['old_quantity'],
            'new_quantity': extra.get('new_quantity', self._all_internal_qty(product.id)),
            'date_ext': datetime.now(),
            'operation_type': operation_type,
            'categ_id': product.categ_id.id,
            **{k: v for k, v in extra.items() if k in (
                'purchase_ref', 'origin_ref', 'source_create_date',
            )},
        }

    def _write_cost_history(self, product, vals):
        product.delivery_rcv_id = [(0, 0, vals)]

    def _change_standard_price(self, new_price, counterpart_account_id=False):
        snapshots = {}
        for product in self:
            snapshots[product.id] = {
                'old_standard_price': product.standard_price,
                'old_other_cost': product.other_cost,
                'old_quantity': self._all_internal_qty(product.id),
            }
        res = super(ProductProduct, self)._change_standard_price(
            new_price, counterpart_account_id,
        )
        for product in self:
            snap = snapshots[product.id]
            try:
                self._write_cost_history(product, self._cost_history_vals(
                    product, 'manual_cost',
                    old_standard_price=snap['old_standard_price'],
                    new_standard_price=new_price,
                    old_other_cost=snap['old_other_cost'],
                    new_other_cost=product.other_cost,
                    old_quantity=snap['old_quantity'],
                ))
            except Exception:
                _logger.exception(
                    'Could not write product cost history after manual cost '
                    'update on product %s',
                    product.id,
                )
        return res

    def _change_other_cost(self, new_price, counterpart_account_id=False):
        snapshots = {}
        for product in self:
            snapshots[product.id] = {
                'old_standard_price': product.standard_price,
                'old_other_cost': product.other_cost,
                'old_quantity': self._all_internal_qty(product.id),
            }
        res = super(ProductProduct, self)._change_other_cost(
            new_price, counterpart_account_id,
        )
        for product in self:
            snap = snapshots[product.id]
            try:
                self._write_cost_history(product, self._cost_history_vals(
                    product, 'manual_other',
                    old_standard_price=snap['old_standard_price'],
                    old_other_cost=snap['old_other_cost'],
                    new_other_cost=product.other_cost,
                    old_quantity=snap['old_quantity'],
                ))
            except Exception:
                _logger.exception(
                    'Could not write product cost history after other cost '
                    'update on product %s',
                    product.id,
                )
        return res


class InheritedPurchaseOrderCustomPOLc(models.Model):
    _inherit = 'purchase.order'

    def _all_internal_qty(self, product_id):
        stock_rows = self.env['stock.quant'].search([
            ('product_id', '=', product_id),
            ('quantity', '>', 0),
            ('location_id.usage', '=', 'internal'),
        ])
        return sum(stock_rows.mapped('quantity'))

    def action_cost_apply(self):
        # COST_GAP_INSTRUMENT begin
        for line in self.order_line:
            product = line.product_id
            if not product or product.type == 'service':
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={product_id=%s} | out={std=%s, other=%s}',
                'before', 'cost_history_apply_cost', self.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                product.id, product.standard_price, product.other_cost,
                )
        # COST_GAP_INSTRUMENT end
        snapshots = {}
        for line in self.order_line:
            snapshots[line.product_id.id] = {
                'old_standard_price': line.product_id.standard_price,
                'old_other_cost': line.product_id.other_cost,
                'old_quantity': self._all_internal_qty(line.product_id.id),
            }
        res = super(InheritedPurchaseOrderCustomPOLc, self).action_cost_apply()
        if res is None:
            for line in self.order_line:
                product = line.product_id
                snap = snapshots[product.id]
                try:
                    product._write_cost_history(product, product._cost_history_vals(
                        product, 'other_cost_apply',
                        old_standard_price=snap['old_standard_price'],
                        old_other_cost=snap['old_other_cost'],
                        old_quantity=snap['old_quantity'],
                        purchase_ref=self.name,
                        source_create_date=self.create_date,
                    ))
                except Exception:
                    _logger.exception(
                        'Could not write product cost history after Apply Cost '
                        'on PO %s product %s',
                        self.name, product.id,
                    )
        # COST_GAP_INSTRUMENT begin
        for line in self.order_line:
            product = line.product_id
            if not product or product.type == 'service':
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={product_id=%s} | out={std=%s, other=%s}',
                'after', 'cost_history_apply_cost', self.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                product.id, product.standard_price, product.other_cost,
                )
        # COST_GAP_INSTRUMENT end
        return res


class StockMoveInherit(models.Model):
    _inherit = "stock.move"

    def _all_internal_qty(self, product_id):
        stock_rows = self.env['stock.quant'].search([
            ('product_id', '=', product_id),
            ('quantity', '>', 0),
            ('location_id.usage', '=', 'internal'),
        ])
        return sum(stock_rows.mapped('quantity'))

    def _record_delivery_cost_history(self, snapshots):
        for move in self:
            product = move.product_id
            snap = snapshots[move.id]
            try:
                product._write_cost_history(product, product._cost_history_vals(
                    product, move.picking_type_id.code,
                    old_standard_price=snap['old_standard_price'],
                    old_other_cost=snap['old_other_cost'],
                    old_quantity=snap['old_quantity'],
                    purchase_ref=(
                        move.picking_id.name
                        if move.picking_id and move.picking_id.name
                        else move.name
                    ),
                    origin_ref=move.picking_id.origin if move.picking_id else False,
                    source_create_date=(
                        move.picking_id.create_date if move.picking_id else False
                    ),
                ))
            except Exception:
                _logger.exception(
                    'Could not write product cost history after stock move '
                    '%s (picking %s, product %s)',
                    move.id,
                    move.picking_id.name if move.picking_id else '',
                    product.id,
                )

    def _action_done(self, cancel_backorder=False):
        # COST_GAP_INSTRUMENT begin
        for move in self:
            product = move.product_id
            if not product:
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={cancel_backorder=%s, move_id=%s, qty_done=%s, price_unit=%s} | out={}',
                'before', 'cost_history_stock_move_done',
                move.picking_id.name if move.picking_id else move.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                cancel_backorder, move.id, move.quantity_done, move.price_unit,
            )
        # COST_GAP_INSTRUMENT end
        snapshots = {}
        for move in self:
            snapshots[move.id] = {
                'old_standard_price': move.product_id.standard_price,
                'old_other_cost': move.product_id.other_cost,
                'old_quantity': self._all_internal_qty(move.product_id.id),
            }
        res = super(StockMoveInherit, self)._action_done(cancel_backorder=cancel_backorder)
        self._record_delivery_cost_history(snapshots)
        # COST_GAP_INSTRUMENT begin
        for move in self:
            product = move.product_id
            if not product:
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={cancel_backorder=%s, move_id=%s} | out={state=%s, res_ids=%s}',
                'after', 'cost_history_stock_move_done',
                move.picking_id.name if move.picking_id else move.name,
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                cancel_backorder, move.id, move.state,
                res.ids if res is not None else None,
            )
        # COST_GAP_INSTRUMENT end
        return res

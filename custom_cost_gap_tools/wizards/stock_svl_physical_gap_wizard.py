# -*- coding: utf-8 -*-
from datetime import datetime, time

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class StockSvlPhysicalGapSnapshotLine(models.TransientModel):
    _name = 'stock.svl.physical.gap.snapshot.line'
    _description = 'SVL vs physical snapshot line'
    _order = 'abs_qty_gap desc, product_id'

    wizard_id = fields.Many2one(
        'stock.svl.physical.gap.wizard', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', readonly=True)
    default_code = fields.Char(related='product_id.default_code', readonly=True)
    categ_id = fields.Many2one('product.category', readonly=True)
    physical_qty = fields.Float(digits='Product Unit of Measure', readonly=True)
    quantity_svl = fields.Float(digits='Product Unit of Measure', readonly=True)
    qty_gap = fields.Float(
        string='Qty Gap (Phys − SVL)',
        digits='Product Unit of Measure', readonly=True)
    abs_qty_gap = fields.Float(readonly=True)
    value_svl = fields.Monetary(readonly=True, currency_field='currency_id')
    implied_svl_unit_cost = fields.Float(
        string='Implied SVL Unit Cost',
        digits='Product Price', readonly=True)
    master_standard_price = fields.Float(
        string='Master Std Price (now)',
        digits='Product Price', readonly=True)
    negative_svl = fields.Boolean(readonly=True)
    critical_flag = fields.Boolean(
        string='Critical',
        readonly=True,
        help='SVL quantity ≤ 0 while physical quantity > 0.')
    currency_id = fields.Many2one(
        related='wizard_id.company_id.currency_id', readonly=True)


class StockSvlPhysicalGapHistoryLine(models.TransientModel):
    _name = 'stock.svl.physical.gap.history.line'
    _description = 'SVL vs physical daily history'
    _order = 'day'

    wizard_id = fields.Many2one(
        'stock.svl.physical.gap.wizard', required=True, ondelete='cascade')
    day = fields.Date(readonly=True)
    physical_qty = fields.Float(string='Cum. Physical', readonly=True)
    quantity_svl = fields.Float(string='Cum. SVL', readonly=True)
    qty_gap = fields.Float(string='Gap', readonly=True)
    net_physical = fields.Float(string='Net Physical (day)', readonly=True)
    net_svl = fields.Float(string='Net SVL (day)', readonly=True)
    net_gap_delta = fields.Float(
        string='Gap Δ (day)',
        readonly=True,
        help='Change in gap vs previous day (net physical − net SVL).')


class StockSvlPhysicalGapDailyFlowLine(models.TransientModel):
    _name = 'stock.svl.physical.gap.daily.flow.line'
    _description = 'Portfolio daily SVL vs physical flow'
    _order = 'day'

    wizard_id = fields.Many2one(
        'stock.svl.physical.gap.wizard', required=True, ondelete='cascade')
    day = fields.Date(readonly=True)
    net_physical = fields.Float(readonly=True)
    net_svl = fields.Float(readonly=True)
    flow_mismatch = fields.Float(
        string='Mismatch (Phys − SVL)',
        readonly=True,
        help='Daily net internal movement minus daily SVL quantity.')
    cum_gap_end = fields.Float(
        string='End-of-day gap (product)',
        readonly=True,
        help='Filled when a product is selected on the wizard.')


class StockSvlPhysicalGapCategoryLine(models.TransientModel):
    _name = 'stock.svl.physical.gap.category.line'
    _description = 'SVL vs physical by category'
    _order = 'abs_total_gap desc'

    wizard_id = fields.Many2one(
        'stock.svl.physical.gap.wizard', required=True, ondelete='cascade')
    categ_id = fields.Many2one('product.category', readonly=True)
    product_count = fields.Integer(readonly=True)
    physical_qty = fields.Float(readonly=True)
    quantity_svl = fields.Float(readonly=True)
    qty_gap = fields.Float(readonly=True)
    abs_total_gap = fields.Float(readonly=True)
    critical_count = fields.Integer(readonly=True)
    currency_id = fields.Many2one(
        related='wizard_id.company_id.currency_id', readonly=True)
    value_svl = fields.Monetary(readonly=True, currency_field='currency_id')


class StockSvlPhysicalGapSvlEventLine(models.TransientModel):
    _name = 'stock.svl.physical.gap.svl.event.line'
    _description = 'SVL layer events in period'
    _order = 'create_date desc, id desc'

    wizard_id = fields.Many2one(
        'stock.svl.physical.gap.wizard', required=True, ondelete='cascade')
    create_date = fields.Datetime(readonly=True)
    product_id = fields.Many2one('product.product', readonly=True)
    default_code = fields.Char(related='product_id.default_code', readonly=True)
    quantity = fields.Float(readonly=True)
    unit_cost = fields.Float(readonly=True)
    value = fields.Monetary(readonly=True, currency_field='currency_id')
    description = fields.Char(readonly=True)
    stock_move_id = fields.Many2one('stock.move', readonly=True)
    is_revaluation = fields.Boolean(readonly=True)
    currency_id = fields.Many2one(
        related='wizard_id.company_id.currency_id', readonly=True)


class StockSvlPhysicalGapWizard(models.TransientModel):
    _name = 'stock.svl.physical.gap.wizard'
    _description = 'SVL vs Physical Gap Analysis'

    company_id = fields.Many2one(
        'res.company', required=True,
        default=lambda self: self.env.company)
    date_from = fields.Date(
        string='History from',
        required=True,
        default=lambda self: fields.Date.context_today(self))
    date_to = fields.Date(
        string='History to / As-of date',
        required=True,
        default=lambda self: fields.Date.context_today(self))
    as_of_datetime = fields.Datetime(
        string='As-of moment',
        required=True,
        default=fields.Datetime.now,
        help='Snapshot quantities use stock moves and SVL layers on or before '
             'this moment.')
    product_id = fields.Many2one(
        'product.product',
        string='Product (history)',
        domain="[('type', '=', 'product')]",
        help='Required for the daily gap history tab. Leave empty for '
             'portfolio-only views.')
    categ_ids = fields.Many2many(
        'product.category',
        string='Categories',
        help='Leave empty for all storable products.')
    min_gap_qty = fields.Float(
        string='Min |gap| filter',
        default=0.0,
        help='Snapshot tab: hide products with smaller absolute gap '
             '(0 = show all).')
    only_average_cost = fields.Boolean(
        string='Average cost only',
        default=True)
    only_critical = fields.Boolean(
        string='Only critical (SVL ≤ 0, phys > 0)',
        default=False)
    include_zero_physical = fields.Boolean(
        string='Include zero physical',
        default=False)
    state = fields.Selection(
        [('draft', 'Draft'), ('done', 'Analyzed')],
        default='draft', readonly=True)
    result_note = fields.Html(readonly=True)

    snapshot_line_ids = fields.One2many(
        'stock.svl.physical.gap.snapshot.line', 'wizard_id',
        string='Product snapshot')
    history_line_ids = fields.One2many(
        'stock.svl.physical.gap.history.line', 'wizard_id',
        string='Product daily history')
    daily_flow_line_ids = fields.One2many(
        'stock.svl.physical.gap.daily.flow.line', 'wizard_id',
        string='Daily flow')
    category_line_ids = fields.One2many(
        'stock.svl.physical.gap.category.line', 'wizard_id',
        string='By category')
    svl_event_line_ids = fields.One2many(
        'stock.svl.physical.gap.svl.event.line', 'wizard_id',
        string='SVL events')

    @api.onchange('date_to')
    def _onchange_date_to(self):
        if self.date_to:
            day_end = datetime.combine(self.date_to, time(23, 59, 59))
            self.as_of_datetime = fields.Datetime.to_string(day_end)

    def _as_of_dt(self):
        self.ensure_one()
        if self.as_of_datetime:
            return fields.Datetime.to_datetime(self.as_of_datetime)
        if self.date_to:
            return datetime.combine(self.date_to, time(23, 59, 59))
        return fields.Datetime.to_datetime(fields.Datetime.now())

    def _product_domain_ids(self):
        self.ensure_one()
        domain = [
            ('type', '=', 'product'),
            ('active', '=', True),
        ]
        if self.categ_ids:
            domain.append(('categ_id', 'child_of', self.categ_ids.ids))
        products = self.env['product.product'].search(domain)
        if self.only_average_cost:
            products = products.filtered(
                lambda p: p.product_tmpl_id.cost_method == 'average')
        return products.ids

    def _clear_lines(self):
        self.snapshot_line_ids.unlink()
        self.history_line_ids.unlink()
        self.daily_flow_line_ids.unlink()
        self.category_line_ids.unlink()
        self.svl_event_line_ids.unlink()

    def _fetch_snapshot_rows(self, product_ids, as_of):
        if not product_ids:
            return []
        cr = self.env.cr
        company_id = self.company_id.id
        cr.execute("""
            WITH filtered_products AS (
                SELECT unnest(%(pids)s::int[]) AS product_id
            ),
            phys AS (
                SELECT sm.product_id,
                       COALESCE(SUM(
                           CASE
                               WHEN sl_src.usage = 'internal'
                                    AND sl_dst.usage <> 'internal'
                                   THEN -sml.qty_done
                               WHEN sl_dst.usage = 'internal'
                                    AND sl_src.usage <> 'internal'
                                   THEN sml.qty_done
                               ELSE 0
                           END
                       ), 0) AS physical_qty
                FROM stock_move_line sml
                JOIN stock_move sm ON sm.id = sml.move_id
                JOIN stock_location sl_src ON sl_src.id = sml.location_id
                JOIN stock_location sl_dst ON sl_dst.id = sml.location_dest_id
                JOIN filtered_products fp ON fp.product_id = sm.product_id
                WHERE sm.state = 'done'
                  AND sm.company_id = %(company_id)s
                  AND sm.date <= %(as_of)s
                GROUP BY sm.product_id
            ),
            svl AS (
                SELECT svl.product_id,
                       COALESCE(SUM(svl.quantity), 0) AS quantity_svl,
                       COALESCE(SUM(svl.value), 0) AS value_svl
                FROM stock_valuation_layer svl
                JOIN filtered_products fp ON fp.product_id = svl.product_id
                WHERE svl.company_id = %(company_id)s
                  AND svl.create_date <= %(as_of)s
                GROUP BY svl.product_id
            )
            SELECT fp.product_id,
                   pt.categ_id,
                   COALESCE(phys.physical_qty, 0) AS physical_qty,
                   COALESCE(svl.quantity_svl, 0) AS quantity_svl,
                   COALESCE(svl.value_svl, 0) AS value_svl
            FROM filtered_products fp
            JOIN product_product pp ON pp.id = fp.product_id
            JOIN product_template pt ON pt.id = pp.product_tmpl_id
            LEFT JOIN phys ON phys.product_id = fp.product_id
            LEFT JOIN svl ON svl.product_id = fp.product_id
            ORDER BY fp.product_id
        """, {
            'pids': product_ids,
            'company_id': company_id,
            'as_of': as_of,
        })
        return cr.dictfetchall()

    def _load_snapshot_lines(self, product_ids, as_of):
        Snapshot = self.env['stock.svl.physical.gap.snapshot.line']
        rows = self._fetch_snapshot_rows(product_ids, as_of)
        Product = self.env['product.product'].with_context(force_company=self.company_id.id)
        std_map = {
            p.id: p.standard_price
            for p in Product.browse([r['product_id'] for r in rows])
        }
        lines = []
        for row in rows:
            phys = row['physical_qty'] or 0.0
            svl_q = row['quantity_svl'] or 0.0
            gap = phys - svl_q
            abs_gap = abs(gap)
            if abs_gap < self.min_gap_qty:
                continue
            if not self.include_zero_physical and phys <= 0 and svl_q == 0:
                continue
            critical = svl_q <= 0 and phys > 0
            if self.only_critical and not critical:
                continue
            val = row['value_svl'] or 0.0
            implied = val / svl_q if svl_q else 0.0
            lines.append({
                'wizard_id': self.id,
                'product_id': row['product_id'],
                'categ_id': row['categ_id'],
                'physical_qty': phys,
                'quantity_svl': svl_q,
                'qty_gap': gap,
                'abs_qty_gap': abs_gap,
                'value_svl': val,
                'implied_svl_unit_cost': implied,
                'master_standard_price': std_map.get(row['product_id'], 0.0),
                'negative_svl': svl_q < 0,
                'critical_flag': critical,
            })
        lines.sort(key=lambda x: (-x['abs_qty_gap'], x['product_id']))
        Snapshot.create(lines)

    def _load_category_lines(self):
        Category = self.env['stock.svl.physical.gap.category.line']
        buckets = {}
        for line in self.snapshot_line_ids:
            cid = line.categ_id.id or 0
            if cid not in buckets:
                buckets[cid] = {
                    'categ_id': line.categ_id.id or False,
                    'product_count': 0,
                    'physical_qty': 0.0,
                    'quantity_svl': 0.0,
                    'value_svl': 0.0,
                    'critical_count': 0,
                }
            b = buckets[cid]
            b['product_count'] += 1
            b['physical_qty'] += line.physical_qty
            b['quantity_svl'] += line.quantity_svl
            b['value_svl'] += line.value_svl
            if line.critical_flag:
                b['critical_count'] += 1
        create_vals = []
        for b in buckets.values():
            gap = b['physical_qty'] - b['quantity_svl']
            create_vals.append({
                'wizard_id': self.id,
                'categ_id': b['categ_id'],
                'product_count': b['product_count'],
                'physical_qty': b['physical_qty'],
                'quantity_svl': b['quantity_svl'],
                'qty_gap': gap,
                'abs_total_gap': abs(gap),
                'critical_count': b['critical_count'],
                'value_svl': b['value_svl'],
            })
        create_vals.sort(key=lambda x: -x['abs_total_gap'])
        Category.create(create_vals)

    def _load_product_history(self, product_id):
        History = self.env['stock.svl.physical.gap.history.line']
        if not product_id or not self.date_from or not self.date_to:
            return
        if self.date_from > self.date_to:
            raise UserError(_('History from date must be on or before history to date.'))
        cr = self.env.cr
        company_id = self.company_id.id
        cr.execute("""
            WITH days AS (
                SELECT d::date AS day
                FROM generate_series(
                    %(date_from)s::timestamp,
                    %(date_to)s::timestamp,
                    '1 day'::interval
                ) d
            ),
            svl_daily AS (
                SELECT create_date::date AS day, SUM(quantity) AS net
                FROM stock_valuation_layer
                WHERE product_id = %(pid)s
                  AND company_id = %(company_id)s
                  AND create_date::date BETWEEN %(date_from)s AND %(date_to)s
                GROUP BY 1
            ),
            phys_daily AS (
                SELECT sm.date::date AS day,
                       SUM(
                           CASE
                               WHEN sl_src.usage = 'internal'
                                    AND sl_dst.usage <> 'internal'
                                   THEN -sml.qty_done
                               WHEN sl_dst.usage = 'internal'
                                    AND sl_src.usage <> 'internal'
                                   THEN sml.qty_done
                               ELSE 0
                           END
                       ) AS net
                FROM stock_move_line sml
                JOIN stock_move sm ON sm.id = sml.move_id
                JOIN stock_location sl_src ON sl_src.id = sml.location_id
                JOIN stock_location sl_dst ON sl_dst.id = sml.location_dest_id
                WHERE sm.product_id = %(pid)s
                  AND sm.state = 'done'
                  AND sm.company_id = %(company_id)s
                  AND sm.date::date BETWEEN %(date_from)s AND %(date_to)s
                GROUP BY 1
            ),
            svl_cum AS (
                SELECT dy.day,
                       (SELECT COALESCE(SUM(sd.quantity), 0)
                        FROM stock_valuation_layer sd
                        WHERE sd.product_id = %(pid)s
                          AND sd.company_id = %(company_id)s
                          AND sd.create_date::date <= dy.day) AS cum_svl
                FROM days dy
            ),
            phys_cum AS (
                SELECT dy.day,
                       (SELECT COALESCE(SUM(
                           CASE
                               WHEN sl_src.usage = 'internal'
                                    AND sl_dst.usage <> 'internal'
                                   THEN -sml.qty_done
                               WHEN sl_dst.usage = 'internal'
                                    AND sl_src.usage <> 'internal'
                                   THEN sml.qty_done
                               ELSE 0
                           END
                       ), 0)
                        FROM stock_move_line sml
                        JOIN stock_move sm ON sm.id = sml.move_id
                        JOIN stock_location sl_src ON sl_src.id = sml.location_id
                        JOIN stock_location sl_dst ON sl_dst.id = sml.location_dest_id
                        WHERE sm.product_id = %(pid)s
                          AND sm.state = 'done'
                          AND sm.company_id = %(company_id)s
                          AND sm.date::date <= dy.day) AS cum_phys
                FROM days dy
            )
            SELECT pc.day,
                   COALESCE(pc.cum_phys, 0) AS physical_qty,
                   COALESCE(sc.cum_svl, 0) AS quantity_svl,
                   COALESCE(pd.net, 0) AS net_physical,
                   COALESCE(svd.net, 0) AS net_svl
            FROM days dy
            JOIN phys_cum pc ON pc.day = dy.day
            JOIN svl_cum sc ON sc.day = dy.day
            LEFT JOIN phys_daily pd ON pd.day = dy.day
            LEFT JOIN svl_daily svd ON svd.day = dy.day
            ORDER BY dy.day
        """, {
            'pid': product_id,
            'company_id': company_id,
            'date_from': self.date_from,
            'date_to': self.date_to,
        })
        rows = cr.dictfetchall()
        prev_gap = None
        line_vals = []
        for row in rows:
            gap = row['physical_qty'] - row['quantity_svl']
            net_p = row['net_physical'] or 0.0
            net_s = row['net_svl'] or 0.0
            if prev_gap is None:
                delta = net_p - net_s
            else:
                delta = gap - prev_gap
            prev_gap = gap
            line_vals.append({
                'wizard_id': self.id,
                'day': row['day'],
                'physical_qty': row['physical_qty'],
                'quantity_svl': row['quantity_svl'],
                'qty_gap': gap,
                'net_physical': net_p,
                'net_svl': net_s,
                'net_gap_delta': delta,
            })
        History.create(line_vals)

    def _load_daily_flow(self, product_ids):
        Flow = self.env['stock.svl.physical.gap.daily.flow.line']
        if not self.date_from or not self.date_to:
            return
        cr = self.env.cr
        company_id = self.company_id.id
        phys_pid_filter = ''
        svl_pid_filter = ''
        params = {
            'company_id': company_id,
            'date_from': self.date_from,
            'date_to': self.date_to,
        }
        if self.product_id:
            phys_pid_filter = ' AND sm.product_id = %(pid)s'
            svl_pid_filter = ' AND svl.product_id = %(pid)s'
            params['pid'] = self.product_id.id
        elif product_ids:
            phys_pid_filter = ' AND sm.product_id = ANY(%(pids)s)'
            svl_pid_filter = ' AND svl.product_id = ANY(%(pids)s)'
            params['pids'] = product_ids
        cr.execute("""
            WITH days AS (
                SELECT d::date AS day
                FROM generate_series(
                    %(date_from)s::timestamp,
                    %(date_to)s::timestamp,
                    '1 day'::interval
                ) d
            ),
            phys_daily AS (
                SELECT sm.date::date AS day,
                       SUM(
                           CASE
                               WHEN sl_src.usage = 'internal'
                                    AND sl_dst.usage <> 'internal'
                                   THEN -sml.qty_done
                               WHEN sl_dst.usage = 'internal'
                                    AND sl_src.usage <> 'internal'
                                   THEN sml.qty_done
                               ELSE 0
                           END
                       ) AS net
                FROM stock_move_line sml
                JOIN stock_move sm ON sm.id = sml.move_id
                JOIN stock_location sl_src ON sl_src.id = sml.location_id
                JOIN stock_location sl_dst ON sl_dst.id = sml.location_dest_id
                WHERE sm.state = 'done'
                  AND sm.company_id = %(company_id)s
                  AND sm.date::date BETWEEN %(date_from)s AND %(date_to)s
                  {phys_pid_filter}
                GROUP BY 1
            ),
            svl_daily AS (
                SELECT create_date::date AS day, SUM(quantity) AS net
                FROM stock_valuation_layer svl
                WHERE svl.company_id = %(company_id)s
                  AND svl.create_date::date BETWEEN %(date_from)s AND %(date_to)s
                  {svl_pid_filter}
                GROUP BY 1
            )
            SELECT dy.day,
                   COALESCE(pd.net, 0) AS net_physical,
                   COALESCE(sd.net, 0) AS net_svl
            FROM days dy
            LEFT JOIN phys_daily pd ON pd.day = dy.day
            LEFT JOIN svl_daily sd ON sd.day = dy.day
            WHERE COALESCE(pd.net, 0) <> 0 OR COALESCE(sd.net, 0) <> 0
            ORDER BY dy.day
        """.format(
            phys_pid_filter=phys_pid_filter,
            svl_pid_filter=svl_pid_filter,
        ), params)
        rows = cr.dictfetchall()
        hist_by_day = {
            h.day: h.qty_gap for h in self.history_line_ids} if self.product_id else {}

        create_vals = []
        for row in rows:
            np = row['net_physical'] or 0.0
            ns = row['net_svl'] or 0.0
            create_vals.append({
                'wizard_id': self.id,
                'day': row['day'],
                'net_physical': np,
                'net_svl': ns,
                'flow_mismatch': np - ns,
                'cum_gap_end': hist_by_day.get(row['day'], 0.0),
            })
        Flow.create(create_vals)

    def _load_svl_events(self, product_ids):
        Event = self.env['stock.svl.physical.gap.svl.event.line']
        domain = [
            ('company_id', '=', self.company_id.id),
            ('create_date', '>=', datetime.combine(self.date_from, time.min)),
            ('create_date', '<=', datetime.combine(self.date_to, time(23, 59, 59))),
        ]
        if self.product_id:
            domain.append(('product_id', '=', self.product_id.id))
        elif product_ids:
            domain.append(('product_id', 'in', product_ids))
        layers = self.env['stock.valuation.layer'].search(
            domain, order='create_date desc, id desc', limit=500)
        Event.create([{
            'wizard_id': self.id,
            'create_date': layer.create_date,
            'product_id': layer.product_id.id,
            'quantity': layer.quantity,
            'unit_cost': layer.unit_cost,
            'value': layer.value,
            'description': (layer.description or '')[:256],
            'stock_move_id': layer.stock_move_id.id,
            'is_revaluation': 'Revaluation' in (layer.description or ''),
        } for layer in layers])

    def _build_result_note(self, product_ids, as_of):
        critical = self.snapshot_line_ids.filtered('critical_flag')
        top = self.snapshot_line_ids[:5]
        parts = [
            '<p><strong>As of:</strong> %s &nbsp;|&nbsp; '
            '<strong>Products in scope:</strong> %s &nbsp;|&nbsp; '
            '<strong>Snapshot lines:</strong> %s &nbsp;|&nbsp; '
            '<strong>Critical:</strong> %s</p>' % (
                fields.Datetime.to_string(as_of),
                len(product_ids),
                len(self.snapshot_line_ids),
                len(critical),
            ),
        ]
        if top:
            parts.append('<p><strong>Largest gaps:</strong></p><ul>')
            for line in top:
                parts.append(
                    '<li>%s — gap %s (phys %s, SVL %s)</li>' % (
                        line.product_id.display_name,
                        round(line.qty_gap, 2),
                        round(line.physical_qty, 2),
                        round(line.quantity_svl, 2),
                    ))
            parts.append('</ul>')
        if self.product_id and not self.history_line_ids:
            parts.append(
                '<p class="text-warning">No history lines — check date range.</p>')
        elif not self.product_id:
            parts.append(
                '<p><em>Select a product and re-run to fill the '
                '<strong>Product daily history</strong> tab.</em></p>')
        self.result_note = ''.join(parts)

    def action_analyze(self):
        self.ensure_one()
        if self.date_from > self.date_to:
            raise UserError(_('History from must be on or before history to.'))
        product_ids = self._product_domain_ids()
        if not product_ids:
            raise UserError(_('No storable products match the filters.'))
        as_of = self._as_of_dt()
        self._clear_lines()
        self._load_snapshot_lines(product_ids, as_of)
        if not self.snapshot_line_ids and self.only_critical:
            raise UserError(_('No critical products found for the current filters.'))
        self._load_category_lines()
        if self.product_id:
            self._load_product_history(self.product_id.id)
        self._load_daily_flow(product_ids)
        self._load_svl_events(product_ids)
        self._build_result_note(product_ids, as_of)
        self.state = 'done'
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.model
    def action_open_analysis(self):
        wizard = self.create({})
        return {
            'type': 'ir.actions.act_window',
            'name': _('SVL vs Physical Gap Analysis'),
            'res_model': self._name,
            'res_id': wizard.id,
            'view_mode': 'form',
            'target': 'current',
        }
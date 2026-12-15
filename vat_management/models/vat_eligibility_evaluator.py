# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""Automated VAT eligibility for done outgoing FG deliveries.

Cap formula on ``stock.picking.date_done`` day/month buckets:
  amount(P) = sum(list_price × qty_done) on FG move lines that have sale_line_id
  daily/monthly %% = (eligible_cap_money + candidate_cap_money) / all_fg_cap_money × 100
  (eligible includes ``vat_api_sent`` deliveries; candidate is the delivery being checked;
  all_fg_cap_money is every FG candidate picking in the bucket).
"""

import bisect
from collections import defaultdict
from datetime import datetime, timedelta

from odoo import api, fields, models
from odoo.tools.float_utils import float_compare, float_is_zero, float_round

ICP_AUTO_ELIGIBILITY = 'vat_management.auto_eligibility_enabled'


class VatEligibilityEvaluator(models.AbstractModel):
    _name = 'vat.eligibility.evaluator'
    _description = 'VAT delivery eligibility evaluator'

    @api.model
    def auto_eligibility_enabled(self):
        """System parameter ``vat_management.auto_eligibility_enabled`` (default off)."""
        raw = self.env['ir.config_parameter'].sudo().get_param(
            ICP_AUTO_ELIGIBILITY, 'False',
        )
        return str(raw).strip().lower() in ('1', 'true', 'yes')

    @api.model
    def set_auto_eligibility_enabled(self, enabled):
        self.env['ir.config_parameter'].sudo().set_param(
            ICP_AUTO_ELIGIBILITY,
            'True' if enabled else 'False',
        )

    @api.model
    def _should_run_auto_eligibility(self):
        """Automated cap/sequence jobs; manual cap wizard uses ``vat_eligibility_force_eval``."""
        if self.env.context.get('vat_eligibility_force_eval'):
            return True
        return self.auto_eligibility_enabled()

    @api.model
    def _fg_move_line_domain(self):
        return [
            ('qty_done', '>', 0),
            ('product_id', '!=', False),
            ('product_id.product_tmpl_id.product_tags_ids.vat_finished_goods', '=', True),
        ]

    @api.model
    def _fg_candidate_picking_domain(self, company):
        return [
            ('company_id', '=', company.id),
            ('state', '=', 'done'),
            ('picking_type_id.code', '=', 'outgoing'),
            ('date_done', '!=', False),
            ('move_line_ids.product_id.product_tmpl_id.product_tags_ids.vat_finished_goods', '=', True),
            ('move_line_ids.qty_done', '>', 0),
        ]

    @api.model
    def picking_has_fg(self, picking):
        picking.ensure_one()
        return bool(picking.move_line_ids.filtered(
            lambda line: (
                line.qty_done > 0
                and line.product_id
                and any(line.product_id.product_tmpl_id.product_tags_ids.mapped('vat_finished_goods'))
            )
        ))

    @api.model
    def picking_is_purchase_synced(self, picking):
        picking.ensure_one()
        return bool(picking.move_line_ids.filtered('purchase_sync_ok'))

    @api.model
    def picking_is_sale_synced(self, picking):
        """True when the delivery is fully sent or any qty line is sale_sync_ok."""
        picking.ensure_one()
        if picking.vat_api_sent:
            return True
        return bool(picking.move_line_ids.filtered(
            lambda line: line.qty_done > 0 and line.sale_sync_ok
        ))

    @api.model
    def _cap_line_unit_price(self, move_line):
        """Product ``list_price`` when SO-linked; otherwise None (not auto-eligible)."""
        if not move_line.move_id.sale_line_id:
            return None
        product = move_line.product_id
        return product.list_price if product else 0.0

    @api.model
    def picking_cap_amount(self, picking):
        """Money for caps: FG + sale_line_id only, list_price × qty_done."""
        picking.ensure_one()
        total = 0.0
        for line in picking.move_line_ids:
            if line.qty_done <= 0 or not line.product_id:
                continue
            if not any(line.product_id.product_tmpl_id.product_tags_ids.mapped('vat_finished_goods')):
                continue
            unit_price = self._cap_line_unit_price(line)
            if unit_price is None:
                continue
            total += (unit_price or 0.0) * line.qty_done
        return float_round(total, precision_digits=2)

    @api.model
    def picking_has_so_linked_fg(self, picking):
        """True when at least one FG qty line has sale_line_id (auto-eligibility candidate)."""
        picking.ensure_one()
        for line in picking.move_line_ids:
            if line.qty_done <= 0 or not line.product_id:
                continue
            if not any(line.product_id.product_tmpl_id.product_tags_ids.mapped('vat_finished_goods')):
                continue
            if line.move_id.sale_line_id:
                return True
        return False

    @api.model
    def _date_done_day(self, picking):
        dt = fields.Datetime.to_datetime(picking.date_done)
        return fields.Date.to_date(dt)

    @api.model
    def _month_bounds(self, day):
        start = day.replace(day=1)
        if day.month == 12:
            end = day.replace(year=day.year + 1, month=1, day=1)
        else:
            end = day.replace(month=day.month + 1, day=1)
        return start, end

    @api.model
    def _scope_to_datetimes(self, date_start, date_end):
        """Inclusive calendar dates → inclusive datetime bounds on date_done."""
        start = datetime.combine(date_start, datetime.min.time())
        end = datetime.combine(date_end, datetime.max.time())
        return fields.Datetime.to_string(start), fields.Datetime.to_string(end)

    @api.model
    def _datetime_day_bounds(self, day):
        start = datetime.combine(day, datetime.min.time())
        end = datetime.combine(day, datetime.max.time())
        return fields.Datetime.to_string(start), fields.Datetime.to_string(end)

    @api.model
    def _datetime_month_bounds(self, day):
        start_d, end_d = self._month_bounds(day)
        start = datetime.combine(start_d, datetime.min.time())
        end = datetime.combine(end_d, datetime.min.time())
        return fields.Datetime.to_string(start), fields.Datetime.to_string(end)

    @api.model
    def later_sale_synced_blocks(self, picking, company_pickings=None, synced_datetimes=None):
        """Company-wide: a later date_done FG delivery already sent blocks marking.

        Prefer ``synced_datetimes`` (from ``_company_synced_datetimes``) when checking
        many pickings — one SQL load + bisect instead of one heavy ORM search each.
        """
        picking.ensure_one()
        if not picking.date_done:
            return True
        if company_pickings is not None:
            later = company_pickings.filtered(
                lambda p: (
                    p.id != picking.id
                    and p.date_done
                    and p.date_done > picking.date_done
                    and self.picking_is_sale_synced(p)
                )
            )
            return bool(later)
        if synced_datetimes is None:
            synced_datetimes = self._company_synced_datetimes(picking.company_id)
        return self._blocked_by_later_synced(picking, synced_datetimes)

    @api.model
    def _bucket_cap_parts(self, pickings, candidate, amount_map, eligible_ids):
        """Return (numerator_money, denominator_money) for cap %% in a bucket."""
        denominator = 0.0
        numerator = 0.0
        candidate_amount = amount_map.get(candidate.id, 0.0)
        for picking in pickings:
            amount = amount_map.get(picking.id, 0.0)
            denominator += amount
            if picking.id in eligible_ids and picking.id != candidate.id:
                numerator += amount
        numerator += candidate_amount
        return denominator, numerator

    @api.model
    def passes_caps(self, picking, eligible_ids, day_pickings, month_pickings, cap):
        """Return True if adding picking stays within daily and monthly caps."""
        day_amt = {p.id: self.picking_cap_amount(p) for p in day_pickings}
        month_amt = {p.id: self.picking_cap_amount(p) for p in month_pickings}
        return self.passes_caps_cached(
            picking, eligible_ids, day_pickings, month_pickings, cap, day_amt, month_amt,
        )

    @api.model
    def passes_caps_cached(
        self, picking, eligible_ids, day_pickings, month_pickings, cap, day_amount_map, month_amount_map,
    ):
        day_den, day_num = self._bucket_cap_parts(
            day_pickings, picking, day_amount_map, eligible_ids,
        )
        month_den, month_num = self._bucket_cap_parts(
            month_pickings, picking, month_amount_map, eligible_ids,
        )
        if float_is_zero(day_den, precision_digits=2):
            daily_ok = True
        else:
            daily_ok = float_compare(
                (day_num / day_den) * 100.0, cap.daily_cap_percent, precision_digits=4,
            ) <= 0
        if float_is_zero(month_den, precision_digits=2):
            monthly_ok = True
        else:
            monthly_ok = float_compare(
                (month_num / month_den) * 100.0, cap.monthly_cap_percent, precision_digits=4,
            ) <= 0
        return daily_ok and monthly_ok

    @api.model
    def _load_bucket_pickings(self, company, day, amount_cache, cap):
        """All FG candidates on calendar day / month for cap math."""
        Picking = self.env['stock.picking'].sudo()
        day_start, day_end = self._datetime_day_bounds(day)
        domain_day = self._fg_candidate_picking_domain(company) + [
            ('date_done', '>=', day_start),
            ('date_done', '<=', day_end),
        ]
        day_pickings = Picking.search(domain_day)
        for picking in day_pickings:
            amount_cache.setdefault(picking.id, self.picking_cap_amount(picking))

        month_start, month_end = self._datetime_month_bounds(day)
        domain_month = self._fg_candidate_picking_domain(company) + [
            ('date_done', '>=', month_start),
            ('date_done', '<', month_end),
        ]
        month_pickings = Picking.search(domain_month)
        for picking in month_pickings:
            amount_cache.setdefault(picking.id, self.picking_cap_amount(picking))
        return day_pickings, month_pickings

    @api.model
    def _eligible_id_set(self, pickings):
        return {p.id for p in pickings if p.vat_api_eligible}

    @api.model
    def _engine_write_context(self):
        return {
            'vat_eligibility_engine': True,
            'mail_notrack': True,
            'tracking_disable': True,
        }

    @api.model
    def _cap_amounts_sql(self, picking_ids):
        """Batch cap money for pickings (FG + sale_line_id)."""
        if not picking_ids:
            return {}
        query = """
            SELECT sml.picking_id,
                   ROUND(SUM(pt.list_price * sml.qty_done)::numeric, 2) AS cap_money
            FROM stock_move_line sml
            JOIN stock_move sm ON sm.id = sml.move_id AND sm.sale_line_id IS NOT NULL
            JOIN product_product pp ON pp.id = sml.product_id
            JOIN product_template pt ON pt.id = pp.product_tmpl_id
            JOIN product_tags_product_template_rel rel ON rel.product_tmpl_id = pt.id
            JOIN product_tags tag ON tag.id = rel.tag_id AND tag.vat_finished_goods = true
            WHERE sml.picking_id IN %s AND sml.qty_done > 0
            GROUP BY sml.picking_id
        """
        self.env.cr.execute(query, (tuple(picking_ids),))
        return {row[0]: float(row[1] or 0.0) for row in self.env.cr.fetchall()}

    @api.model
    def _picking_ids_so_fg(self, picking_ids):
        if not picking_ids:
            return set()
        query = """
            SELECT DISTINCT sml.picking_id
            FROM stock_move_line sml
            JOIN stock_move sm ON sm.id = sml.move_id AND sm.sale_line_id IS NOT NULL
            JOIN product_product pp ON pp.id = sml.product_id
            JOIN product_template pt ON pt.id = pp.product_tmpl_id
            JOIN product_tags_product_template_rel rel ON rel.product_tmpl_id = pt.id
            JOIN product_tags tag ON tag.id = rel.tag_id AND tag.vat_finished_goods = true
            WHERE sml.picking_id IN %s AND sml.qty_done > 0
        """
        self.env.cr.execute(query, (tuple(picking_ids),))
        return {row[0] for row in self.env.cr.fetchall()}

    @api.model
    def _picking_ids_sale_synced_sql(self, picking_ids):
        if not picking_ids:
            return set()
        query = """
            SELECT DISTINCT sp.id
            FROM stock_picking sp
            WHERE sp.id IN %s AND (
                sp.vat_api_sent
                OR EXISTS (
                    SELECT 1 FROM stock_move_line sml
                    WHERE sml.picking_id = sp.id
                      AND sml.qty_done > 0
                      AND sml.sale_sync_ok
                )
            )
        """
        self.env.cr.execute(query, (tuple(picking_ids),))
        return {row[0] for row in self.env.cr.fetchall()}

    @api.model
    def _company_synced_datetimes(self, company):
        """Sorted ``date_done`` strings of sale-synced FG deliveries (sequence rule)."""
        # Raw SQL must see pending ORM writes (sale_sync_ok / date_done).
        self.env['stock.picking'].flush([
            'date_done', 'state', 'company_id', 'picking_type_id', 'vat_api_sent',
        ])
        self.env['stock.move.line'].flush([
            'picking_id', 'qty_done', 'sale_sync_ok', 'product_id',
        ])
        query = """
            SELECT DISTINCT sp.date_done
            FROM stock_picking sp
            JOIN stock_picking_type spt ON spt.id = sp.picking_type_id
            WHERE sp.company_id = %s
              AND sp.state = 'done'
              AND spt.code = 'outgoing'
              AND sp.date_done IS NOT NULL
              AND EXISTS (
                  SELECT 1 FROM stock_move_line sml
                  JOIN product_product pp ON pp.id = sml.product_id
                  JOIN product_template pt ON pt.id = pp.product_tmpl_id
                  JOIN product_tags_product_template_rel rel ON rel.product_tmpl_id = pt.id
                  JOIN product_tags tag ON tag.id = rel.tag_id AND tag.vat_finished_goods = true
                  WHERE sml.picking_id = sp.id AND sml.qty_done > 0
              )
              AND (
                  sp.vat_api_sent
                  OR EXISTS (
                      SELECT 1 FROM stock_move_line sml2
                      WHERE sml2.picking_id = sp.id
                        AND sml2.qty_done > 0
                        AND sml2.sale_sync_ok
                  )
              )
            ORDER BY sp.date_done
        """
        self.env.cr.execute(query, (company.id,))
        return [
            fields.Datetime.to_string(row[0])
            for row in self.env.cr.fetchall()
            if row[0]
        ]

    @api.model
    def _blocked_by_later_synced(self, picking, synced_datetimes):
        if not picking.date_done or not synced_datetimes:
            return False
        done = fields.Datetime.to_string(picking.date_done)
        # Accept datetime or string entries from callers / older cache.
        synced = [
            fields.Datetime.to_string(value) if not isinstance(value, str) else value
            for value in synced_datetimes
        ]
        return bisect.bisect_right(synced, done) < len(synced)

    @api.model
    def _bucket_month_datetimes(self, date_start, date_end):
        """Inclusive scope dates → datetime bounds covering full calendar months touched."""
        month_lo, _ = self._month_bounds(date_start)
        _, month_hi_exclusive = self._month_bounds(date_end)
        start = datetime.combine(month_lo, datetime.min.time())
        end = datetime.combine(month_hi_exclusive, datetime.min.time())
        return fields.Datetime.to_string(start), fields.Datetime.to_string(end)

    @api.model
    def _load_cap_bucket_maps(self, company, date_start, date_end):
        """Preload FG pickings and cap amounts for all day/month buckets in scope."""
        Picking = self.env['stock.picking'].sudo()
        dt_lo, dt_hi = self._bucket_month_datetimes(date_start, date_end)
        bucket_pickings = Picking.search(
            self._fg_candidate_picking_domain(company) + [
                ('date_done', '>=', dt_lo),
                ('date_done', '<', dt_hi),
            ],
        )
        amount_map = self._cap_amounts_sql(bucket_pickings.ids)
        for picking_id in bucket_pickings.ids:
            amount_map.setdefault(picking_id, 0.0)
        by_day_ids = defaultdict(list)
        by_month_ids = defaultdict(list)
        for picking in bucket_pickings:
            day = self._date_done_day(picking)
            by_day_ids[day].append(picking.id)
            by_month_ids[(day.year, day.month)].append(picking.id)
        return bucket_pickings, amount_map, by_day_ids, by_month_ids

    @api.model
    def _picking_may_auto_mark(self, picking, amount_map, synced_datetimes, so_fg_ids):
        if picking.id not in so_fg_ids:
            return False
        if float_is_zero(amount_map.get(picking.id, 0.0), precision_digits=2):
            return False
        if self._blocked_by_later_synced(picking, synced_datetimes):
            return False
        return True

    @api.model
    def evaluate_single_delivery(self, picking):
        """Mark or unmark only this delivery (validate / queue job path)."""
        picking.ensure_one()
        if not self._should_run_auto_eligibility():
            return True
        if (
            picking.state != 'done'
            or not picking._vat_is_outgoing_delivery()
            or not picking.date_done
            or not self.picking_has_fg(picking)
        ):
            return True
        if self.picking_is_sale_synced(picking):
            return True

        company = picking.company_id
        cap = self.env['vat.eligibility.cap'].get_for_company(company)
        amount_map = {}
        day = self._date_done_day(picking)
        day_pickings, month_pickings = self._load_bucket_pickings(company, day, amount_map, cap)
        eligible_ids = self._eligible_id_set(day_pickings | month_pickings)
        day_map = {p.id: amount_map[p.id] for p in day_pickings}
        month_map = {p.id: amount_map[p.id] for p in month_pickings}

        Picking = picking.sudo()
        so_fg_ids = self._picking_ids_so_fg([picking.id])
        company_synced = self._company_synced_datetimes(company)
        mark = (
            self._picking_may_auto_mark(picking, amount_map, company_synced, so_fg_ids)
            and self.passes_caps_cached(
                picking, eligible_ids, day_pickings, month_pickings, cap, day_map, month_map,
            )
        )
        ctx = self._engine_write_context()
        Picking.with_context(**ctx).write({
            'vat_api_eligible': mark,
        })
        if mark:
            picking.with_context(mail_notrack=True)._vat_schedule_sale_credit()
        return True

    @api.model
    def evaluate_scoped(self, company, date_start, date_end):
        """Clear unsent eligible in scope, then mark oldest ``date_done`` first."""
        if not self._should_run_auto_eligibility():
            return True
        company = company or self.env.company
        Picking = self.env['stock.picking'].sudo()
        cap = self.env['vat.eligibility.cap'].get_for_company(company)
        dt_start, dt_end = self._scope_to_datetimes(date_start, date_end)
        in_scope = Picking.search(
            self._fg_candidate_picking_domain(company) + [
                ('date_done', '>=', dt_start),
                ('date_done', '<=', dt_end),
            ],
            order='date_done asc, id asc',
        )
        if not in_scope:
            return True

        synced_ids = self._picking_ids_sale_synced_sql(in_scope.ids)
        synced = in_scope.filtered(lambda p: p.id in synced_ids)
        free = in_scope.filtered(lambda p: p.id not in synced_ids)

        ctx = self._engine_write_context()
        to_clear = free.filtered('vat_api_eligible')
        if to_clear:
            to_clear.with_context(**ctx).write({'vat_api_eligible': False})

        _, amount_map, by_day_ids, by_month_ids = self._load_cap_bucket_maps(
            company, date_start, date_end,
        )
        so_fg_ids = self._picking_ids_so_fg(free.ids)
        company_synced = self._company_synced_datetimes(company)
        eligible_ids = self._eligible_id_set(synced.filtered('vat_api_eligible'))

        to_mark = []
        for picking in free:
            day = self._date_done_day(picking)
            month_key = (day.year, day.month)
            day_ids = by_day_ids.get(day, [])
            month_ids = by_month_ids.get(month_key, [])
            day_pickings = Picking.browse(day_ids)
            month_pickings = Picking.browse(month_ids)

            if not self._picking_may_auto_mark(
                picking, amount_map, company_synced, so_fg_ids,
            ):
                continue

            if self.passes_caps_cached(
                picking,
                eligible_ids,
                day_pickings,
                month_pickings,
                cap,
                amount_map,
                amount_map,
            ):
                to_mark.append(picking.id)
                eligible_ids.add(picking.id)

        if to_mark:
            marked = Picking.browse(to_mark).with_context(**ctx)
            marked.write({'vat_api_eligible': True})
            marked.with_context(mail_notrack=True)._vat_schedule_sale_credit()
        return True

    @api.model
    def evaluate_company(self, company=None):
        """Re-evaluate the current calendar month only (no full-history scan)."""
        company = company or self.env.company
        today = fields.Date.context_today(self)
        start, end_exclusive = self._month_bounds(today)
        end_inclusive = end_exclusive - timedelta(days=1)
        return self.evaluate_scoped(company, start, end_inclusive)

    @api.model
    def evaluate_picking(self, picking):
        picking.ensure_one()
        return self.evaluate_single_delivery(picking)

    @api.model
    def cron_evaluate_all_companies(self):
        if not self.auto_eligibility_enabled():
            return True
        for company in self.env['res.company'].sudo().search([]):
            self.with_context(vat_eligibility_force_eval=True).evaluate_company(company)
        return True

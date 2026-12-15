# -*- coding: utf-8 -*-
import logging

from odoo import api, models, _
from odoo.exceptions import UserError
from odoo.tools import float_compare, float_is_zero

_logger = logging.getLogger(__name__)

SVL_REALIGN_JOB_CHANNEL = 'server_action'


class ProductProduct(models.Model):
    _inherit = 'product.product'

    @api.model
    def _svl_realign_domain_all(self):
        """Storable products in scope for company-wide refresh."""
        return [
            ('type', '=', 'product'),
            ('active', '=', True),
        ]

    def _svl_realign_physical_qty(self, product):
        """On-hand for costing (internal quants with qty > 0)."""
        return self.env['stock.picking']._internal_qty(product)

    @api.model
    def _svl_realign_min_qty_gap(self):
        param = self.env['ir.config_parameter'].sudo().get_param(
            'custom_cost_gap_tools.svl_realign_min_gap', '0.01')
        try:
            return float(param)
        except (TypeError, ValueError):
            return 0.01

    def _svl_realign_skip_product(self, product):
        if product.type != 'product':
            return _('not storable')
        if product.product_tmpl_id.cost_method != 'average':
            return _('not average cost')
        return False

    def _svl_realign_single_product(self, product, company, label=None):
        """Create one adjustment SVL layer so quantity_svl matches quant on-hand.

        Uses master standard_price as carrying rate for target value (same as
        finance test script). Does not post a stock journal — finance may book
        separately.
        """
        reason = self._svl_realign_skip_product(product)
        if reason:
            return {'state': 'skipped', 'reason': reason, 'product': product}

        product = product.with_context(force_company=company.id)
        product.invalidate_cache()
        # COST_GAP_INSTRUMENT begin
        _logger.info(
            'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
            'std=%s | other=%s | qty_svl=%s | write_date=%s | '
            'in={product_id=%s, company_id=%s, label=%s, value_svl=%s} | out={}',
            'before', 'svl_realign', product.display_name,
            product.display_name, product.default_code,
            product.standard_price, product.other_cost, product.quantity_svl,
            product.write_date,
            product.id, company.id, label, product.value_svl,
            )
        # COST_GAP_INSTRUMENT end
        phys = self._svl_realign_physical_qty(product)
        qty_svl = product.quantity_svl
        val_svl = product.value_svl
        rounding = product.uom_id.rounding
        min_gap = self._svl_realign_min_qty_gap()
        delta_qty = phys - qty_svl
        if float_compare(abs(delta_qty), min_gap, precision_rounding=rounding) < 0:
            return {'state': 'skipped', 'reason': _('already aligned'), 'product': product}

        carrying = product.standard_price
        if not carrying and not float_is_zero(qty_svl, precision_rounding=rounding):
            carrying = val_svl / qty_svl

        target_value = company.currency_id.round(phys * carrying)
        delta_value = company.currency_id.round(target_value - val_svl)
        unit = delta_value / delta_qty if delta_qty else carrying

        desc = label or _('SVL realign to quant on-hand (user action)')
        self.env['stock.valuation.layer'].sudo().create({
            'product_id': product.id,
            'company_id': company.id,
            'quantity': delta_qty,
            'unit_cost': unit,
            'value': delta_value,
            'remaining_qty': delta_qty,
            'remaining_value': delta_value,
            'description': desc,
        })
        if carrying:
            product.sudo().write({'standard_price': carrying})
        product.invalidate_cache()
        # COST_GAP_INSTRUMENT begin
        _logger.info(
            'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
            'std=%s | other=%s | qty_svl=%s | write_date=%s | '
            'in={product_id=%s, phys=%s, delta_qty=%s, delta_value=%s, '
            'carrying=%s} | out={std=%s, qty_svl=%s}',
            'after', 'svl_realign', product.display_name,
            product.display_name, product.default_code,
            product.standard_price, product.other_cost, product.quantity_svl,
            product.write_date,
            product.id, phys, delta_qty, delta_value, carrying,
            product.standard_price, product.quantity_svl,
            )
        # COST_GAP_INSTRUMENT end
        return {
            'state': 'ok',
            'product': product,
            'physical_qty': phys,
            'delta_qty': delta_qty,
            'delta_value': delta_value,
            'quantity_svl_after': product.quantity_svl,
        }

    def action_svl_realign_to_physical(self, label=None):
        """Realign SVL qty/value for selected products (quant on-hand basis)."""
        company = self.env.company
        ok, skipped, errors = [], [], []
        for product in self:
            try:
                res = self._svl_realign_single_product(
                    product, company, label=label)
                if res['state'] == 'ok':
                    ok.append(product)
                else:
                    skipped.append((product, res.get('reason')))
            except Exception as exc:
                errors.append((product, str(exc)))
        return self._svl_realign_result_action(ok, skipped, errors)

    @api.model
    def _svl_realign_batch_size(self):
        param = self.env['ir.config_parameter'].sudo().get_param(
            'custom_cost_gap_tools.svl_realign_batch_size', '100')
        try:
            size = int(param)
        except (TypeError, ValueError):
            size = 100
        return max(1, min(size, 500))

    @api.model
    def action_svl_realign_all_products(self):
        """Synchronous all-product realign (legacy; prefer queued action)."""
        products = self.search(self._svl_realign_domain_all())
        products = products.filtered(
            lambda p: p.product_tmpl_id.cost_method == 'average')
        return products.action_svl_realign_to_physical(
            label=_('SVL realign to quant on-hand (all products)'),
        )

    @api.model
    def action_svl_realign_all_products_queue(self):
        """Enqueue batch jobs on queue channel ``server_action`` (root.server_action)."""
        company = self.env.company
        products = self.search(self._svl_realign_domain_all())
        products = products.filtered(
            lambda p: p.product_tmpl_id.cost_method == 'average')
        if not products:
            raise UserError(_('No average-cost storable products found.'))
        product_ids = products.ids
        batch_size = self._svl_realign_batch_size()
        label = _('SVL realign to quant on-hand (all products, queued)')
        job_count = 0
        for offset in range(0, len(product_ids), batch_size):
            chunk = product_ids[offset:offset + batch_size]
            batch_no = offset // batch_size + 1
            desc = 'SVL realign batch %s (%s SKU(s), %s)' % (
                batch_no, len(chunk), company.display_name)
            self.with_delay(
                channel=SVL_REALIGN_JOB_CHANNEL,
                description=desc,
            )._job_svl_realign_batch(chunk, company.id, label)
            job_count += 1
        # queue_job rows are created in this transaction; UserError would roll it back.
        self.env.cr.commit()  # pylint: disable=E8102
        raise UserError(_(
            'Queued %s job(s) on channel "%s" for %s product(s) (batch size %s).\n\n'
            'Open Queue → Jobs (or Settings → Technical → Queue Jobs) to monitor '
            'progress. Ensure [queue_job] channels in odoo.conf include '
            '"server_action" (e.g. channels = root:2,server_action:1).'
        ) % (job_count, SVL_REALIGN_JOB_CHANNEL, len(product_ids), batch_size))

    @api.model
    def _job_svl_realign_batch(self, product_ids, company_id, run_label=None):
        """queue_job: realign a batch of products for one company."""
        company = self.env['res.company'].browse(company_id)
        products = self.sudo().browse(product_ids).exists()
        if not products:
            return {'adjusted': 0, 'skipped': 0, 'errors': 0}
        label = run_label or _('SVL realign to quant on-hand (queued batch)')
        stats = {'adjusted': 0, 'skipped': 0, 'errors': 0}
        for product in products:
            try:
                with self.env.cr.savepoint():
                    res = self._svl_realign_single_product(
                        product, company, label=label)
                    if res.get('state') == 'ok':
                        stats['adjusted'] += 1
                    else:
                        stats['skipped'] += 1
            except Exception:
                stats['errors'] += 1
                _logger.exception(
                    'SVL realign job failed for product %s (%s)',
                    product.id, product.display_name)
        _logger.info(
            'SVL realign batch done company=%s products=%s stats=%s',
            company_id, product_ids, stats)
        return stats

    def _svl_realign_result_action(self, ok, skipped, errors):
        lines = [
            _('SVL realign finished.'),
            _('Adjusted: %s') % len(ok),
            _('Skipped: %s') % len(skipped),
        ]
        if errors:
            lines.append(_('Errors: %s') % len(errors))
        if ok[:10]:
            lines.append('')
            lines.append(_('Sample adjusted:'))
            for p in ok[:10]:
                lines.append('  [%s] %s' % (
                    p.default_code or p.id, p.display_name[:60]))
        if skipped[:5]:
            lines.append('')
            lines.append(_('Sample skipped:'))
            for p, reason in skipped[:5]:
                lines.append('  [%s] %s — %s' % (
                    p.default_code or p.id, p.display_name[:40], reason))
        if errors:
            lines.append('')
            for p, err in errors[:5]:
                lines.append('  [%s] %s' % (p.default_code or p.id, err))
        raise UserError('\n'.join(lines))

    # ------------------------------------------------------------------
    # Shared queue helpers (channel server_action)
    # ------------------------------------------------------------------

    @api.model
    def _cost_gap_queued_popup(self, job_count, product_count, batch_size, label):
        self.env.cr.commit()  # pylint: disable=E8102
        raise UserError(_(
            'Queued %s job(s) on channel "%s" for %s product(s) '
            '(batch size %s) — %s.\n\n'
            'Open Queue → Jobs to monitor progress. Ensure [queue_job] '
            'channels include "server_action" '
            '(e.g. channels = root:2,server_action:1).'
        ) % (
            job_count,
            SVL_REALIGN_JOB_CHANNEL,
            product_count,
            batch_size,
            label,
        ))

    @api.model
    def _cost_gap_average_product_ids(self):
        products = self.search(self._svl_realign_domain_all())
        products = products.filtered(
            lambda p: p.product_tmpl_id.cost_method == 'average')
        return products.ids

    def _svl_qty_value_diffs(self, product):
        """Return (phys_qty, qty_svl, val_svl, target_value, diff_qty, diff_value)."""
        product.invalidate_cache()
        phys = self._svl_realign_physical_qty(product)
        qty_svl = product.quantity_svl
        val_svl = product.value_svl
        std = product.standard_price or 0.0
        target_value = phys * std
        return phys, qty_svl, val_svl, target_value, phys - qty_svl, target_value - val_svl

    def _svl_qty_value_needs_adjustment(self, product, qty_tol=0.1, value_tol=0.01):
        _phys, _qs, _vs, _tv, diff_qty, diff_value = self._svl_qty_value_diffs(product)
        return abs(diff_qty) > qty_tol or abs(diff_value) > value_tol

    # ------------------------------------------------------------------
    # 1) Sync Other Cost with Quant (queued)
    # ------------------------------------------------------------------

    def _sync_other_cost_single_product(self, product):
        """Copy product.other_cost onto positive internal quants."""
        quants = self.env['stock.quant'].search([
            ('product_id', '=', product.id),
            ('quantity', '>', 0),
            ('location_id.usage', '=', 'internal'),
        ])
        if not quants:
            return {'state': 'skipped', 'reason': _('no internal quants')}
        other = product.other_cost or 0.0
        if hasattr(quants, '_set_other_cost_on_stock_quant'):
            quants._set_other_cost_on_stock_quant(other)
        else:
            quants.sudo().write({'other_cost_rate': other})
        return {'state': 'ok', 'quant_count': len(quants)}

    @api.model
    def action_sync_other_cost_all_queue(self):
        """Enqueue Sync Other Cost batches on channel ``server_action``."""
        products = self.search(self._svl_realign_domain_all())
        if not products:
            raise UserError(_('No storable products found.'))
        product_ids = products.ids
        batch_size = self._svl_realign_batch_size()
        job_count = 0
        for offset in range(0, len(product_ids), batch_size):
            chunk = product_ids[offset:offset + batch_size]
            batch_no = offset // batch_size + 1
            self.with_delay(
                channel=SVL_REALIGN_JOB_CHANNEL,
                description='Sync other cost batch %s (%s SKU(s))' % (
                    batch_no, len(chunk)),
            )._job_sync_other_cost_batch(chunk)
            job_count += 1
        self._cost_gap_queued_popup(
            job_count, len(product_ids), batch_size, _('Sync Other Cost'))

    @api.model
    def _job_sync_other_cost_batch(self, product_ids):
        """queue_job: sync product.other_cost onto quants for a batch."""
        products = self.sudo().browse(product_ids).exists()
        stats = {'ok': 0, 'skipped': 0, 'errors': 0}
        for product in products:
            try:
                with self.env.cr.savepoint():
                    res = self._sync_other_cost_single_product(product)
                    if res.get('state') == 'ok':
                        stats['ok'] += 1
                    else:
                        stats['skipped'] += 1
            except Exception:
                stats['errors'] += 1
                _logger.exception(
                    'Sync other cost failed for product %s (%s)',
                    product.id, product.display_name)
        _logger.info(
            'Sync other cost batch done products=%s stats=%s',
            product_ids, stats)
        return stats

    # ------------------------------------------------------------------
    # 2) SVL Adjustment (qty OR value) — queued
    # ------------------------------------------------------------------

    def _svl_adjustment_single_product(self, product, company, label=None):
        """Create SVL layer when qty or value differs from quant × standard_price.

        Unlike ``_svl_realign_single_product``, also adjusts when qty already
        matches but value is wrong. Does not post a stock journal.
        """
        reason = self._svl_realign_skip_product(product)
        if reason:
            return {'state': 'skipped', 'reason': reason, 'product': product}

        product = product.with_context(force_company=company.id)
        phys, qty_svl, val_svl, target_value, diff_qty, diff_value = (
            self._svl_qty_value_diffs(product))
        if not self._svl_qty_value_needs_adjustment(product):
            return {'state': 'skipped', 'reason': _('already aligned'), 'product': product}

        std = product.standard_price or 0.0
        currency = company.currency_id
        diff_value = currency.round(diff_value)
        unit = (diff_value / diff_qty) if diff_qty else std
        desc = label or _('SVL Adjustment (cost gap tools)')
        self.env['stock.valuation.layer'].sudo().create({
            'product_id': product.id,
            'company_id': company.id,
            'quantity': diff_qty,
            'unit_cost': unit,
            'value': diff_value,
            'remaining_qty': diff_qty,
            'remaining_value': diff_value,
            'description': desc,
        })
        product.invalidate_cache()
        return {
            'state': 'ok',
            'product': product,
            'physical_qty': phys,
            'delta_qty': diff_qty,
            'delta_value': diff_value,
            'quantity_svl_before': qty_svl,
            'value_svl_before': val_svl,
            'target_value': target_value,
        }

    @api.model
    def action_svl_adjustment_all_queue(self):
        """Enqueue SVL Adjustment batches (qty or value) on ``server_action``."""
        company = self.env.company
        product_ids = self._cost_gap_average_product_ids()
        if not product_ids:
            raise UserError(_('No average-cost storable products found.'))
        batch_size = self._svl_realign_batch_size()
        label = _('SVL Adjustment (all average, queued)')
        job_count = 0
        for offset in range(0, len(product_ids), batch_size):
            chunk = product_ids[offset:offset + batch_size]
            batch_no = offset // batch_size + 1
            self.with_delay(
                channel=SVL_REALIGN_JOB_CHANNEL,
                description='SVL Adjustment batch %s (%s SKU(s), %s)' % (
                    batch_no, len(chunk), company.display_name),
            )._job_svl_adjustment_batch(chunk, company.id, label)
            job_count += 1
        self._cost_gap_queued_popup(
            job_count, len(product_ids), batch_size, _('SVL Adjustment'))

    @api.model
    def _job_svl_adjustment_batch(self, product_ids, company_id, run_label=None):
        """queue_job: SVL qty/value adjustment for a batch."""
        company = self.env['res.company'].browse(company_id)
        products = self.sudo().browse(product_ids).exists()
        if not products:
            return {'adjusted': 0, 'skipped': 0, 'errors': 0}
        label = run_label or _('SVL Adjustment (queued batch)')
        stats = {'adjusted': 0, 'skipped': 0, 'errors': 0}
        for product in products:
            try:
                with self.env.cr.savepoint():
                    res = self._svl_adjustment_single_product(
                        product, company, label=label)
                    if res.get('state') == 'ok':
                        stats['adjusted'] += 1
                    else:
                        stats['skipped'] += 1
            except Exception:
                stats['errors'] += 1
                _logger.exception(
                    'SVL Adjustment job failed for product %s (%s)',
                    product.id, product.display_name)
        _logger.info(
            'SVL Adjustment batch done company=%s products=%s stats=%s',
            company_id, product_ids, stats)
        return stats

    # ------------------------------------------------------------------
    # 3) SVL qty and value check (queued) → cost.gap.svl.check.run
    # ------------------------------------------------------------------

    @api.model
    def action_svl_qty_value_check_all_queue(self):
        """Enqueue mismatch scan; open a check-run record for results."""
        company = self.env.company
        product_ids = self._cost_gap_average_product_ids()
        if not product_ids:
            raise UserError(_('No average-cost storable products found.'))
        batch_size = self._svl_realign_batch_size()
        chunks = [
            product_ids[offset:offset + batch_size]
            for offset in range(0, len(product_ids), batch_size)
        ]
        run = self.env['cost.gap.svl.check.run'].create({
            'name': _('SVL qty/value check — %s (%s products)') % (
                company.display_name, len(product_ids)),
            'company_id': company.id,
            'job_total': len(chunks),
            'job_done': 0,
            'state': 'running',
        })
        for batch_no, chunk in enumerate(chunks, start=1):
            self.with_delay(
                channel=SVL_REALIGN_JOB_CHANNEL,
                description='SVL check batch %s (%s SKU(s), run %s)' % (
                    batch_no, len(chunk), run.id),
            )._job_svl_qty_value_check_batch(run.id, chunk)
        self.env.cr.commit()  # pylint: disable=E8102
        return {
            'type': 'ir.actions.act_window',
            'name': _('SVL qty/value check'),
            'res_model': 'cost.gap.svl.check.run',
            'res_id': run.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.model
    def _job_svl_qty_value_check_batch(self, run_id, product_ids):
        """queue_job: append mismatched products onto the check run."""
        run = self.env['cost.gap.svl.check.run'].sudo().browse(run_id).exists()
        if not run:
            _logger.warning(
                'SVL check batch skipped; missing run_id=%s', run_id)
            return {'mismatched': 0}
        mismatched = []
        for product in self.sudo().browse(product_ids).exists():
            try:
                if product.type != 'product':
                    continue
                if product.product_tmpl_id.cost_method != 'average':
                    continue
                if self._svl_qty_value_needs_adjustment(product):
                    mismatched.append(product.id)
            except Exception:
                _logger.exception(
                    'SVL check failed for product %s (%s)',
                    product.id, product.display_name)
        run._add_mismatched_products(mismatched)
        run._mark_batch_done()
        return {'mismatched': len(mismatched)}
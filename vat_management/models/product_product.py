# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import re

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.vat_management.models.vat_api_http import product_vat_code

_DIGITS_ONLY = re.compile(r'^[0-9]+$')
_V_FG_CODE_LENGTH = 10
_V_FG_PREFIX_LEN = 2
_V_FG_SUFFIX_LEN = _V_FG_CODE_LENGTH - _V_FG_PREFIX_LEN
_V_FG_PREFIX_BY_SHORT_CODE = {
    'WBL': '37',
    'AEL': '18',
    'GDL': '23',
}
_KNOWN_SHORT_CODES = frozenset(_V_FG_PREFIX_BY_SHORT_CODE)


class ProductProduct(models.Model):
    _inherit = 'product.product'

    v_fg_code = fields.Char(
        string='VAT FG Code',
        size=10,
        copy=False,
        index=True,
        help='Ten-digit finished-goods code for VAT (company prefix + sequential suffix).',
    )
    product_sync_ok = fields.Boolean(
        string='VAT Product Sync OK',
        default=False,
        copy=False,
        help='True after a successful VAT API finished-goods (PRODUCTINFO) send.',
    )
    raw_material_sync_ok = fields.Boolean(
        string='VAT Raw Material Sync OK',
        default=False,
        copy=False,
        help='True after a successful VAT API raw-material (RAWMATERIALINFO) send.',
    )

    _sql_constraints = [
        (
            'v_fg_code_uniq',
            'unique(v_fg_code)',
            'This VAT FG code is already used on another product variant.',
        ),
    ]

    def _vat_sync_ok_field(self, target_model):
        if target_model == 'product':
            return 'product_sync_ok'
        if target_model == 'raw_material':
            return 'raw_material_sync_ok'
        return False

    @api.model
    def _vat_set_sync_ok_products(self, target_model, products):
        field = self._vat_sync_ok_field(target_model)
        if not field or not products:
            return self.browse()
        to_mark = products.sudo().filtered(lambda product: not product[field])
        if to_mark:
            to_mark.write({field: True})
        return to_mark

    @api.model
    def _vat_set_sync_ok_by_codes(self, target_model, codes):
        """Mark products sync_ok when VAT accepted PRODUCT_CODE / MATERIAL_CODE."""
        field = self._vat_sync_ok_field(target_model)
        if not field:
            return self.browse()
        normalized = {
            (code or '').strip().upper()
            for code in codes
            if (code or '').strip()
        }
        if not normalized:
            return self.browse()
        candidates = self.sudo().with_context(active_test=False).search([
            (field, '=', False),
        ])
        products = candidates.filtered(
            lambda product: product_vat_code(product).upper() in normalized
        )
        return self._vat_set_sync_ok_products(target_model, products)

    def _vat_last_sale_order_line(self):
        """Most recent confirmed SO line for this variant (by SO date, then line id)."""
        self.ensure_one()
        lines = self.env['sale.order.line'].search([
            ('product_id', '=', self.id),
            ('order_id.state', 'in', ('sale', 'done')),
            ('display_type', '=', False),
        ])
        if not lines:
            return lines
        return lines.sorted(
            key=lambda line: (line.order_id.date_order or line.create_date, line.id),
            reverse=True,
        )[:1]

    def _vat_is_finished_goods(self):
        self.ensure_one()
        return any(self.product_tmpl_id.product_tags_ids.mapped('vat_finished_goods'))

    def _vat_write_list_price(self, price):
        """Set template ``list_price``; SQL when template is approved (ORM blocks writes)."""
        self.ensure_one()
        price = float(price)
        tmpl = self.product_tmpl_id
        if tmpl.state == 'approve':
            cr = self.env.cr
            cr.execute(
                """
                UPDATE product_template
                   SET list_price = %s,
                       write_uid = %s,
                       write_date = (now() AT TIME ZONE 'UTC')
                 WHERE id = %s
                """,
                (price, self.env.uid, tmpl.id),
            )
            sync_variants = self.sudo().search([
                ('product_tmpl_id', '=', tmpl.id),
                ('product_sync_ok', '=', True),
            ])
            if sync_variants:
                cr.execute(
                    """
                    UPDATE product_product
                       SET product_sync_ok = false,
                           write_uid = %s,
                           write_date = (now() AT TIME ZONE 'UTC')
                     WHERE id = ANY(%s)
                    """,
                    (self.env.uid, list(sync_variants.ids)),
                )
            tmpl.invalidate_cache(['list_price'], tmpl.ids)
            variants = tmpl.product_variant_ids
            variants.invalidate_cache(
                ['list_price', 'lst_price', 'product_sync_ok'],
                variants.ids,
            )
            return
        self.write({'list_price': price})

    def action_vat_set_list_price_from_last_sale(self):
        """Set ``list_price`` from the latest SO ``price_unit`` (FG-tagged variants only)."""
        updated = self.browse()
        skipped_names = []
        skipped_non_fg = []
        for product in self:
            if not product._vat_is_finished_goods():
                skipped_non_fg.append(product.display_name)
                continue
            sol = product._vat_last_sale_order_line()
            if not sol:
                skipped_names.append(product.display_name)
                continue
            product._vat_write_list_price(sol.price_unit)
            updated |= product
        if not updated and skipped_names and not skipped_non_fg:
            raise UserError(_(
                'No confirmed sale order line found for: %s'
            ) % ', '.join(skipped_names[:20]))
        if not updated and skipped_non_fg and not skipped_names:
            raise UserError(_(
                'No VAT finished-goods products in selection (skipped: %s)'
            ) % ', '.join(skipped_non_fg[:20]))
        message = _('Updated list price on %s product(s) from last sale order line.') % len(updated)
        if skipped_non_fg:
            message = '%s %s' % (
                message,
                _('Skipped (not VAT finished goods): %s') % ', '.join(skipped_non_fg[:10]),
            )
        if skipped_names:
            message = '%s %s' % (
                message,
                _('Skipped (no SO line): %s') % ', '.join(skipped_names[:10]),
            )
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT list price'),
                'message': message,
                'type': 'success' if updated else 'warning',
                'sticky': bool(skipped_names or skipped_non_fg),
            },
        }

    def action_open_vat_reset_product_sync_ok(self):
        return self._action_open_vat_reset_sync_ok('product')

    def action_open_vat_reset_raw_material_sync_ok(self):
        return self._action_open_vat_reset_sync_ok('raw_material')

    def _action_open_vat_reset_sync_ok(self, sync_kind):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can reset VAT sync flags.'))
        if not self:
            raise UserError(_('Select at least one product.'))
        return {
            'type': 'ir.actions.act_window',
            'name': (
                _('Reset VAT product sync')
                if sync_kind == 'product'
                else _('Reset VAT raw material sync')
            ),
            'res_model': 'vat.product.sync.reset.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_sync_kind': sync_kind,
                'default_product_ids': [(6, 0, self.ids)],
            },
        }

    @api.model
    def action_vat_backfill_product_sync_ok(self):
        return self._vat_backfill_sync_ok('product')

    @api.model
    def action_vat_backfill_raw_material_sync_ok(self):
        return self._vat_backfill_sync_ok('raw_material')

    @api.model
    def _vat_backfill_sync_ok(self, target_model):
        if not self.env.user.has_group('vat_management.group_vat_manager'):
            raise UserError(_('Only VAT Managers can backfill VAT sync flags.'))
        field = self._vat_sync_ok_field(target_model)
        codes = self.env['vat.api.sent.code'].sudo().search([
            ('target_model', '=', target_model),
        ]).mapped('code')
        marked = self._vat_set_sync_ok_by_codes(target_model, codes)
        states = self.env['vat.sync.state'].sudo().search([
            ('target', '=', target_model),
            ('status', '=', 'sent_ok'),
            ('res_model', '=', 'product.product'),
        ])
        from_state = self._vat_set_sync_ok_products(
            target_model,
            self.browse(states.mapped('res_id')).exists(),
        )
        total = len(marked | from_state)
        label = (
            _('product') if target_model == 'product' else _('raw material')
        )
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('VAT sync backfill'),
                'message': _(
                    'Set %(field)s on %(count)s product(s) from sent %(label)s codes.'
                ) % {
                    'field': field,
                    'count': total,
                    'label': label,
                },
                'type': 'success',
                'sticky': False,
            },
        }

    @api.model
    def _normalize_v_fg_code(self, value):
        if value is False or value is None:
            return value
        if isinstance(value, str):
            value = value.strip()
            return value or False
        return value

    @api.model
    def _company_short_code(self, company):
        if not company:
            return None
        short = getattr(company, 'short_code', None)
        if short:
            return str(short).strip().upper()
        name = (company.name or '').strip().upper()
        if name in _KNOWN_SHORT_CODES:
            return name
        return None

    @api.model
    def _v_fg_prefix_for_company(self, company):
        short = self._company_short_code(company)
        if not short:
            return None
        return _V_FG_PREFIX_BY_SHORT_CODE.get(short)

    def _v_fg_code_company(self):
        self.ensure_one()
        return self.company_id or self.env.company

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'v_fg_code' in vals:
                vals['v_fg_code'] = self._normalize_v_fg_code(vals['v_fg_code'])
        return super(ProductProduct, self).create(vals_list)

    def write(self, vals):
        if 'v_fg_code' in vals:
            vals = dict(vals)
            vals['v_fg_code'] = self._normalize_v_fg_code(vals['v_fg_code'])
        return super(ProductProduct, self).write(vals)

    @api.constrains('v_fg_code')
    def _check_v_fg_code(self):
        for product in self:
            code = product.v_fg_code
            if not code:
                continue
            if len(code) != _V_FG_CODE_LENGTH:
                raise ValidationError(_(
                    'VAT FG code must be exactly %(len)s digits on %(product)s (got "%(code)s").'
                ) % {'len': _V_FG_CODE_LENGTH, 'product': product.display_name, 'code': code})
            if not _DIGITS_ONLY.match(code):
                raise ValidationError(_(
                    'VAT FG code must contain digits only on %(product)s (got "%(code)s").'
                ) % {'product': product.display_name, 'code': code})
            expected_prefix = product._v_fg_prefix_for_company(product._v_fg_code_company())
            if not expected_prefix:
                company = product._v_fg_code_company()
                raise ValidationError(_(
                    'Cannot validate VAT FG code on %(product)s: company %(company)s has no '
                    'short code WBL, AEL, or GDL.'
                ) % {'product': product.display_name, 'company': company.display_name})
            if not code.startswith(expected_prefix):
                raise ValidationError(_(
                    'VAT FG code on %(product)s must start with %(prefix)s for company %(company)s '
                    '(got "%(code)s").'
                ) % {
                    'product': product.display_name,
                    'prefix': expected_prefix,
                    'company': product._v_fg_code_company().display_name,
                    'code': code,
                })

    @api.model
    def _max_v_fg_suffix_for_prefix(self, prefix):
        """Highest numeric suffix already used for a two-digit company prefix."""
        Product = self.env['product.product'].with_context(active_test=False)
        codes = Product.search_read(
            [('v_fg_code', '=like', prefix + '%')],
            ['v_fg_code'],
        )
        max_suffix = 0
        for row in codes:
            code = row.get('v_fg_code') or ''
            if (
                len(code) == _V_FG_CODE_LENGTH
                and _DIGITS_ONLY.match(code)
                and code.startswith(prefix)
            ):
                max_suffix = max(max_suffix, int(code[_V_FG_PREFIX_LEN:]))
        return max_suffix

    @api.model
    def _format_v_fg_code(self, prefix, suffix_int):
        return '%s%s' % (prefix, str(suffix_int).zfill(_V_FG_SUFFIX_LEN))

    @api.model
    def assign_v_fg_codes(self, records=None):
        """Assign the next free VAT FG code per company prefix to variants missing one.

        :param records: ``product.product`` recordset, or ``None`` to process all variants
            without a code (active and inactive).
        :return: recordset of products that received a new code
        """
        Product = self.env['product.product']
        if records is None:
            targets = Product.with_context(active_test=False).search([
                '|', ('v_fg_code', '=', False), ('v_fg_code', '=', ''),
            ])
        else:
            targets = records.filtered(lambda p: not p.v_fg_code)

        if not targets:
            return Product.browse()

        prefix_next = {}
        assigned = Product.browse()

        for product in targets.sorted(key=lambda p: p.id):
            company = product.company_id or self.env.company
            prefix = Product._v_fg_prefix_for_company(company)
            if not prefix:
                raise ValidationError(_(
                    'Cannot assign VAT FG code on %(product)s: company %(company)s must have '
                    'short code WBL, AEL, or GDL.'
                ) % {'product': product.display_name, 'company': company.display_name})

            if prefix not in prefix_next:
                prefix_next[prefix] = Product._max_v_fg_suffix_for_prefix(prefix) + 1

            suffix = prefix_next[prefix]
            max_suffix = 10 ** _V_FG_SUFFIX_LEN - 1
            if suffix > max_suffix:
                raise ValidationError(_(
                    'No free VAT FG codes left for prefix %(prefix)s (max suffix %(max)s).'
                ) % {'prefix': prefix, 'max': max_suffix})

            code = Product._format_v_fg_code(prefix, suffix)
            product.v_fg_code = code
            prefix_next[prefix] = suffix + 1
            assigned |= product

        return assigned

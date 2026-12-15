# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .res_users import _flagship_app_user


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _flagship_skip_gdl_auto_invoice(self):
        """Skip GDL auto-invoice on flagship sale deliveries when the shop toggle is off."""
        self.ensure_one()
        if self.env.context.get('bq_flagship_skip_auto_invoice'):
            return True
        shop = self.flagship_shop_id
        if not shop or self.flagship_role != 'sale':
            return False
        return not shop.auto_create_invoice

    def _flagship_should_post_delivery_invoice(self):
        self.ensure_one()
        shop = self.flagship_shop_id
        return bool(
            shop
            and self.flagship_role == 'sale'
            and shop.auto_create_invoice,
        )

    def _flagship_post_delivery_invoices(self):
        """Post draft customer invoices from this delivery (shop toggle is on)."""
        Move = self.env['account.move'].sudo()
        for picking in self:
            if not picking._flagship_should_post_delivery_invoice():
                continue
            invoices = Move.search([
                ('picking_id', '=', picking.id),
                ('type', 'in', ('out_invoice', 'out_refund')),
                ('state', '=', 'draft'),
            ])
            if invoices:
                invoices.post()

    def create_invoice(self, backorder=None):
        allow = self.filtered(lambda p: not p._flagship_skip_gdl_auto_invoice())
        if not allow:
            return None
        flagship_sale = allow.filtered(
            lambda p: p.flagship_shop_id and p.flagship_role == 'sale',
        )
        standard = allow - flagship_sale
        res = None
        if standard:
            res = super(StockPicking, standard).create_invoice(backorder)
        if flagship_sale:
            res = super(StockPicking, flagship_sale.sudo()).create_invoice(backorder) or res
            flagship_sale._flagship_post_delivery_invoices()
        return res

    flagship_shop_id = fields.Many2one(
        'flagship.shop', related='picking_type_id.flagship_shop_id', readonly=True,
    )
    flagship_role = fields.Selection(
        related='picking_type_id.flagship_role', readonly=True,
    )
    flagship_has_tracked_products = fields.Boolean(
        compute='_compute_flagship_has_tracked_products',
        string='Has tracked products',
    )

    @api.depends('move_lines.product_id.tracking')
    def _compute_flagship_has_tracked_products(self):
        for picking in self:
            picking.flagship_has_tracked_products = any(
                move.product_id.tracking != 'none'
                for move in picking.move_lines
            )

    def action_flagship_open_barcode(self):
        """Fullscreen barcode client for this delivery (no Inventory app access needed)."""
        self.ensure_one()
        user = self.env.user
        if not _flagship_app_user(self.env):
            raise AccessError(_('Only flagship users can scan deliveries.'))
        if self.flagship_role != 'sale':
            raise UserError(_('Barcode scan is only for flagship sale deliveries.'))
        if self.state in ('done', 'cancel'):
            raise UserError(_('This delivery is already finished.'))
        shop = self.flagship_shop_id
        if (
            shop
            and user not in shop.user_ids
            and not user.has_group('bq_flagship.group_flagship_admin')
        ):
            raise AccessError(_('You cannot scan deliveries for another flagship shop.'))
        return self.open_picking_client_action()

    @api.model
    def create(self, vals):
        picking = super(StockPicking, self).create(vals)
        picking._flagship_check_create_rights()
        return picking

    def _get_move_ids_without_package(self):
        """Flagship shop users have no stock.scrap access; core filters via scrap_ids."""
        user = self.env.user
        if user.has_group('bq_flagship.group_flagship_user') and not user.has_group(
            'stock.group_stock_user',
        ):
            self.ensure_one()
            move_ids_without_package = self.env['stock.move']
            if not self.picking_type_entire_packs:
                move_ids_without_package = self.move_lines
            else:
                for move in self.move_lines:
                    if not move.package_level_id:
                        if move.state in ('assigned', 'done'):
                            if any(
                                not ml.package_level_id for ml in move.move_line_ids
                            ):
                                move_ids_without_package |= move
                        else:
                            move_ids_without_package |= move
            return move_ids_without_package.filtered(lambda move: not move.scrapped)
        return super(StockPicking, self)._get_move_ids_without_package()

    def _flagship_shop_operator(self):
        user = self.env.user
        return (
            user.has_group('bq_flagship.group_flagship_user')
            and not user.has_group('stock.group_stock_user')
        )

    def _flagship_operator_pickings(self):
        user = self.env.user
        return self.filtered(
            lambda p: (
                p._flagship_shop_operator()
                and p.flagship_shop_id
                and user in p.flagship_shop_id.user_ids
            )
        )

    def _flagship_barcode_airbag_pickings(self):
        """Terminal flagship sale deliveries: shop operators must not mutate barcode state."""
        if self.env.user.has_group('stock.group_stock_user'):
            return self.browse()
        return self._flagship_operator_pickings().filtered(
            lambda p: p.flagship_role == 'sale' and p.state in ('done', 'cancel'),
        )

    def _flagship_assert_barcode_mutation_allowed(self):
        if self._flagship_barcode_airbag_pickings():
            raise UserError(_(
                'This delivery is already validated. Close the barcode screen.'
            ))

    @api.depends('state', 'is_locked', 'is_transfer_release', 'flagship_role')
    def _compute_show_validate(self):
        super(StockPicking, self)._compute_show_validate()
        for picking in self.filtered('flagship_role'):
            if (
                picking.state in ('waiting', 'confirmed', 'assigned')
                and picking.is_locked
                and picking.is_transfer_release
            ):
                picking.show_validate = True

    def action_confirm(self):
        res = super(StockPicking, self).action_confirm()
        internal_flagship = self.filtered(
            lambda p: p.flagship_role and not p.is_transfer_release,
        )
        if internal_flagship:
            internal_flagship.sudo().write({'is_transfer_release': True})
        return res

    def action_assign(self):
        flagship = self._flagship_operator_pickings()
        rest = self - flagship
        res = True
        if rest:
            res = super(StockPicking, rest).action_assign()
        if flagship:
            res = super(StockPicking, flagship.sudo()).action_assign() and res
        return res

    def _flagship_process_with_sudo(self):
        """All pickings in recordset are flagship shop-operator pickings."""
        return bool(self) and self == self._flagship_operator_pickings()

    def button_validate(self):
        flagship = self._flagship_operator_pickings()
        rest = self - flagship
        if rest:
            res = super(StockPicking, rest).button_validate()
        else:
            res = True
        if flagship:
            try:
                res_flag = super(StockPicking, flagship).button_validate()
            except AccessError:
                res_flag = super(StockPicking, flagship.sudo()).button_validate()
            if rest:
                res = res_flag if res is True else res
            else:
                res = res_flag
        return res

    def action_done(self):
        flagship = self._flagship_operator_pickings()
        rest = self - flagship
        res = True
        if rest:
            res = super(StockPicking, rest).action_done()
        if flagship:
            res_flag = super(StockPicking, flagship.sudo()).action_done()
            res = res_flag if not rest else (res_flag if res is True else res)
        return res

    def _flagship_check_create_rights(self):
        user = self.env.user
        if user.has_group('bq_flagship.group_flagship_admin'):
            return
        if not user.has_group('bq_flagship.group_flagship_user'):
            return
        for picking in self:
            if picking.flagship_role == 'transfer':
                raise AccessError(_(
                    'Flagship users cannot create replenishment transfers. '
                    'HQ creates transfers to your shop.'
                ))
            shop = picking.picking_type_id.flagship_shop_id
            if shop and user not in shop.user_ids:
                raise AccessError(_('You cannot create pickings for another flagship shop.'))

    def get_barcode_view_state(self):
        blocked = self._flagship_barcode_airbag_pickings()
        if not blocked:
            return super(StockPicking, self).get_barcode_view_state()
        fresh = self - blocked
        parts = []
        if fresh:
            parts.extend(super(StockPicking, fresh).get_barcode_view_state())
        ctx = dict(self.env.context, manual_barcode_skip_reconcile=True)
        parts.extend(
            super(StockPicking, blocked.with_context(ctx)).get_barcode_view_state()
        )
        return parts

    def on_barcode_scanned(self, barcode):
        self._flagship_assert_barcode_mutation_allowed()
        return super(StockPicking, self).on_barcode_scanned(barcode)

    def barcode_clear_scan_line(self, line_id):
        self._flagship_assert_barcode_mutation_allowed()
        return super(StockPicking, self).barcode_clear_scan_line(line_id)

    def register_manual_barcode_package_scan(self, package_id):
        self._flagship_assert_barcode_mutation_allowed()
        return super(StockPicking, self).register_manual_barcode_package_scan(package_id)
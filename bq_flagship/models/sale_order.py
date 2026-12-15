# -*- coding: utf-8 -*-
from odoo import SUPERUSER_ID, api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .account_analytic import _flagship_blocks_analytic


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    flagship_shop_id = fields.Many2one('flagship.shop', string='Flagship Shop', index=True)

    flagship_approval_bypassed = fields.Boolean(
        string='Flagship approval bypassed',
        readonly=True,
        copy=False,
    )
    flagship_approval_bypass_user_id = fields.Many2one(
        'res.users',
        string='Flagship approval bypassed by',
        readonly=True,
        copy=False,
    )
    flagship_approval_bypass_date = fields.Datetime(
        string='Flagship approval bypass date',
        readonly=True,
        copy=False,
    )
    can_flagship_confirm_sale = fields.Boolean(
        compute='_compute_can_flagship_confirm_sale',
        string='Can confirm flagship sale',
    )

    @api.depends(
        'state', 'flagship_shop_id', 'partner_id', 'partner_id.is_flagship',
        'order_line', 'order_line.product_id', 'order_line.product_id.is_flagship',
    )
    @api.depends_context('uid')
    def _compute_can_flagship_confirm_sale(self):
        user = self.env.user
        for order in self:
            order.can_flagship_confirm_sale = order._flagship_can_confirm_as_user(user)

    def _flagship_is_retail_sale(self):
        """Flagship shop order with flagship catalog on customer and all lines."""
        self.ensure_one()
        if not self.flagship_shop_id:
            return False
        if not self.partner_id or not self.partner_id.is_flagship:
            return False
        lines = self.order_line.filtered(lambda l: not l.display_type)
        if not lines:
            return False
        return all(line.product_id.is_flagship for line in lines)

    def _flagship_can_confirm_as_user(self, user=None):
        user = user or self.env.user
        if self.state != 'draft':
            return False
        if not self._flagship_is_retail_sale():
            return False
        if user.has_group('bq_flagship.group_flagship_admin'):
            return True
        if not (
            user.has_group('bq_flagship.group_flagship_user')
            or user.has_group('bq_flagship.group_flagship_manager')
        ):
            return False
        return user in self.flagship_shop_id.user_ids

    def _flagship_apply_sale_approval_bypass(self):
        """Mark audit trail (same idea as cash fast-track) then confirm."""
        now = fields.Datetime.now()
        user = self.env.user
        vals = {
            'flagship_approval_bypassed': True,
            'flagship_approval_bypass_user_id': user.id,
            'flagship_approval_bypass_date': now,
            'sale_payment_method': 'cash',
        }
        if 'approval_bypassed' in self._fields:
            vals.update({
                'approval_bypassed': True,
                'approval_bypass_user_id': user.id,
                'approval_bypass_date': now,
            })
        self.sudo().write(vals)
        for order in self:
            order.sudo().with_context(mail_create_nosubscribe=True).message_post(body=_(
                'Approval pipeline bypassed: flagship shop retail sale '
                '(RSM / Manager / Audit steps skipped).'
            ))

    def action_flagship_confirm_sale(self):
        """Confirm a flagship order without the zone approval pipeline."""
        for order in self:
            if not order._flagship_can_confirm_as_user():
                raise UserError(_(
                    'This order cannot be confirmed: it must be a draft flagship '
                    'shop sale with a flagship customer and flagship products.'
                ))
        self._flagship_apply_sale_approval_bypass()
        return self.with_context(flagship_sale_confirm=True).action_confirm()

    @api.depends('state', 'rsm_user_id', 'agm_user_id')
    @api.depends_context('uid')
    def _compute_approval_permissions(self):
        super(SaleOrder, self)._compute_approval_permissions()
        for order in self.filtered('flagship_shop_id'):
            order.can_rsm_approve = False
            order.can_agm_approve = False

    @api.model
    def _flagship_single_shop_for_user(self):
        """Return the shop when the user is assigned to exactly one flagship shop."""
        user = self.env.user
        if not (
            user.has_group('bq_flagship.group_flagship_user')
            or user.has_group('bq_flagship.group_flagship_admin')
        ):
            return self.env['flagship.shop'].browse()
        shops = user.flagship_shop_ids
        return shops if len(shops) == 1 else self.env['flagship.shop'].browse()

    def _flagship_shop_binding_values(self, shop):
        """Warehouse, pricelist, GDL branch (shop_id), analytic for a flagship shop."""
        self.ensure_one()
        if not shop:
            return {}
        values = {
            'flagship_shop_id': shop.id,
            'warehouse_id': shop.warehouse_id.id,
            'pricelist_id': shop.pricelist_id.id,
        }
        if 'shop_id' in self._fields and shop.location_id:
            values['shop_id'] = shop.location_id.id
        if shop.analytic_account_id:
            values['analytic_account_id'] = shop.analytic_account_id.id
        return values

    def _flagship_shop_for_order(self):
        self.ensure_one()
        if self.flagship_shop_id:
            return self.flagship_shop_id
        return self.env['sale.order']._flagship_single_shop_for_user()

    def _flagship_sale_user_needs_shop_pricelist(self):
        """Shop-scoped users must not read the customer's (global) pricelist on onchange."""
        user = self.env.user
        if user.has_group('sales_team.group_sale_manager'):
            return False
        if user.has_group('bq_flagship.group_flagship_admin'):
            return False
        return (
            user.has_group('bq_flagship.group_flagship_user')
            or user.has_group('bq_flagship.group_flagship_manager')
        )

    def _flagship_use_custom_partner_onchange(self):
        """When partner onchange must apply flagship shop warehouse / branch / pricelist."""
        if self._flagship_sale_user_needs_shop_pricelist():
            return True
        if not self.env.user.has_group('bq_flagship.group_flagship_admin'):
            return False
        if self.flagship_shop_id:
            return True
        if self._flagship_single_shop_for_user():
            return True
        return bool(self.partner_id and self.partner_id.is_flagship)

    def _flagship_partner_onchange_values(self):
        """Core sale onchange fields without touching product.pricelist on the customer."""
        self.ensure_one()
        if not self.partner_id:
            vals = {
                'partner_invoice_id': False,
                'partner_shipping_id': False,
                'fiscal_position_id': False,
            }
            shop = self._flagship_single_shop_for_user()
            if shop:
                vals.update(self._flagship_shop_binding_values(shop))
            return vals

        partner = self.partner_id.sudo()
        addr = partner.address_get(['delivery', 'invoice'])
        partner_user = partner.user_id or partner.commercial_partner_id.user_id
        shop = self._flagship_shop_for_order()
        if not shop:
            shop = self._flagship_single_shop_for_user()

        values = {
            'pricelist_id': shop.pricelist_id.id if shop else False,
            'payment_term_id': partner.property_payment_term_id.id or False,
            'partner_invoice_id': addr['invoice'],
            'partner_shipping_id': addr['delivery'],
        }
        if shop:
            values.update(self._flagship_shop_binding_values(shop))

        user_id = partner_user.id
        if not self.env.context.get('not_self_saleperson'):
            user_id = user_id or self.env.context.get('default_user_id', self.env.uid)
        if user_id and self.user_id.id != user_id:
            values['user_id'] = user_id

        if (
            self.env['ir.config_parameter'].sudo().get_param('account.use_invoice_terms')
            and self.env.company.invoice_terms
        ):
            values['note'] = self.with_context(lang=partner.lang).env.company.invoice_terms
        if not self.env.context.get('not_self_saleperson') or not self.team_id:
            values['team_id'] = self.env['crm.team'].with_context(
                default_team_id=partner.team_id.id,
            )._get_default_team_id(
                domain=[
                    '|',
                    ('company_id', '=', self.company_id.id),
                    ('company_id', '=', False),
                ],
                user_id=user_id,
            )
        return values

    @api.model
    def default_get(self, fields_list):
        res = super(SaleOrder, self).default_get(fields_list)
        shop = self._flagship_single_shop_for_user()
        if shop:
            if 'flagship_shop_id' in fields_list and not res.get('flagship_shop_id'):
                res['flagship_shop_id'] = shop.id
            if 'warehouse_id' in fields_list:
                res['warehouse_id'] = shop.warehouse_id.id
            if 'pricelist_id' in fields_list:
                res['pricelist_id'] = shop.pricelist_id.id
            if 'shop_id' in fields_list and 'shop_id' in self._fields:
                res['shop_id'] = shop.location_id.id
        return res

    @api.onchange('partner_id')
    def onchange_partner_id(self):
        if self._flagship_use_custom_partner_onchange():
            for order in self:
                order.update(order._flagship_partner_onchange_values())
                if order.partner_id:
                    order.fiscal_position_id = self.env['account.fiscal.position'].with_context(
                        force_company=order.company_id.id,
                    ).get_fiscal_position(
                        order.partner_id.id,
                        order.partner_shipping_id.id,
                    )
            return
        res = super(SaleOrder, self).onchange_partner_id()
        for order in self.filtered('flagship_shop_id'):
            order.update(order._flagship_shop_binding_values(order.flagship_shop_id))
        return res

    @api.onchange('flagship_shop_id')
    def _onchange_flagship_shop_id(self):
        for order in self:
            if not order.flagship_shop_id:
                continue
            order.update(order._flagship_shop_binding_values(order.flagship_shop_id))

    @api.model
    def create(self, vals):
        vals = dict(vals)
        vals = self._flagship_apply_defaults(vals)
        analytic_id = False
        if vals.get('analytic_account_id') and _flagship_blocks_analytic(self.env.user):
            analytic_id = vals.pop('analytic_account_id')
        order = super(SaleOrder, self).create(vals)
        if analytic_id:
            sudo_env = api.Environment(
                self.env.cr, SUPERUSER_ID, dict(
                    self.env.context, flagship_internal_write=True,
                ),
            )
            sudo_env['sale.order'].browse(order.id).write({
                'analytic_account_id': analytic_id,
            })
        return order

    @api.model
    def _flagship_apply_shop_branch(self, order_vals, shop):
        if 'shop_id' in self._fields and shop.location_id:
            order_vals['shop_id'] = shop.location_id.id

    @api.model
    def _flagship_apply_defaults(self, vals):
        shop_id = vals.get('flagship_shop_id')
        if not shop_id:
            user = self.env.user
            shops = user.flagship_shop_ids
            if len(shops) == 1:
                shop_id = shops.id
                vals['flagship_shop_id'] = shop_id
        if shop_id:
            shop = self.env['flagship.shop'].browse(shop_id)
            vals['warehouse_id'] = shop.warehouse_id.id
            vals['pricelist_id'] = shop.pricelist_id.id
            self._flagship_apply_shop_branch(vals, shop)
            if shop.analytic_account_id:
                vals['analytic_account_id'] = shop.analytic_account_id.id
            if shop.default_partner_id and not vals.get('partner_id'):
                vals['partner_id'] = shop.default_partner_id.id
        return vals

    @api.constrains('partner_id', 'flagship_shop_id')
    def _check_flagship_partner_catalog(self):
        if self.env.su:
            return
        for order in self.filtered(lambda o: o.flagship_shop_id and o.partner_id):
            if not order.partner_id.is_flagship:
                raise UserError(_(
                    'Only flagship customers can be used on flagship sales orders.'
                ))

    @api.constrains('flagship_shop_id', 'warehouse_id', 'pricelist_id', 'analytic_account_id')
    def _check_flagship_shop_binding(self):
        for order in self.filtered('flagship_shop_id'):
            shop = order.flagship_shop_id
            if order.warehouse_id != shop.warehouse_id:
                raise UserError(_('Warehouse must match the flagship shop warehouse.'))
            if order.pricelist_id != shop.pricelist_id:
                raise UserError(_('Pricelist must match the flagship shop pricelist.'))
            if (
                order.analytic_account_id
                and shop.analytic_account_id
                and order.analytic_account_id != shop.analytic_account_id
            ):
                raise UserError(_('Analytic account must match the flagship shop.'))

    def write(self, vals):
        self._flagship_enforce_non_admin(vals)
        if vals.get('flagship_shop_id'):
            merged = dict(vals)
            merged = self._flagship_apply_defaults(merged)
            vals.update(merged)
        res = super(SaleOrder, self).write(vals)
        return res

    def _flagship_enforce_non_admin(self, vals):
        if self.env.context.get('flagship_internal_write'):
            return
        if self.env.uid == SUPERUSER_ID:
            return
        if self.env.user.has_group('bq_flagship.group_flagship_admin'):
            return
        if not self.env.user.has_group('bq_flagship.group_flagship_user'):
            return
        locked = {'warehouse_id', 'pricelist_id', 'analytic_account_id'} & set(vals.keys())
        if locked and self.filtered('flagship_shop_id'):
            raise AccessError(_(
                'Flagship users cannot change warehouse, pricelist or analytic account on shop orders.'
            ))
        if 'flagship_shop_id' in vals:
            new_shop = self.env['flagship.shop'].browse(vals['flagship_shop_id'])
            for order in self:
                if new_shop and self.env.user not in new_shop.user_ids:
                    raise AccessError(_('You cannot assign a shop you do not belong to.'))

    def action_confirm(self):
        if (
            not self.env.context.get('flagship_sale_confirm')
            and not self.env.su
        ):
            blocked = self.filtered(
                lambda o: o.flagship_shop_id
                and o.state == 'draft'
                and not o.flagship_approval_bypassed
                and (
                    self.env.user.has_group('bq_flagship.group_flagship_user')
                    or self.env.user.has_group('bq_flagship.group_flagship_manager')
                )
                and not self.env.user.has_group('bq_flagship.group_flagship_admin')
            )
            if blocked:
                raise UserError(_(
                    'Use "Confirm order" on flagship sales. The standard confirm '
                    'path still requires RSM / Manager / Audit approval.'
                ))
        flagship_partners = self.filtered(
            lambda o: o.flagship_shop_id and o.partner_id.is_flagship,
        )
        for order in flagship_partners:
            if order.partner_id.state != 'approved':
                order.partner_id.sudo().write({'state': 'approved'})
        res = super(SaleOrder, self).action_confirm()
        for order in self.filtered(lambda o: o.flagship_shop_id and o.flagship_shop_id.auto_validate_delivery):
            pickings = order.picking_ids.filtered(lambda p: p.picking_type_id.flagship_role == 'sale')
            order._flagship_validate_pickings(pickings)
        return res

    def _flagship_validate_pickings(self, pickings):
        for picking in pickings.filtered(lambda p: p.state not in ('done', 'cancel')):
            picking.action_assign()
            for move in picking.move_lines:
                if move.state in ('done', 'cancel'):
                    continue
                qty = move.reserved_availability or move.product_uom_qty
                move.quantity_done = qty
            ctx = {
                'skip_backorder': True,
                'skip_sms': True,
            }
            shop = picking.flagship_shop_id or picking.picking_type_id.flagship_shop_id
            if shop and not shop.auto_create_invoice:
                ctx['bq_flagship_skip_auto_invoice'] = True
            picking.with_context(**ctx).button_validate()
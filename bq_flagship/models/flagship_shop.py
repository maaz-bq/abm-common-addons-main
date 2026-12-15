# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class FlagshipShop(models.Model):
    _name = 'flagship.shop'
    _description = 'Flagship Shop'
    _order = 'name'

    name = fields.Char(required=True)
    code = fields.Char(required=True, size=5, help='Warehouse code (max 5 characters).')
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company,
    )
    active = fields.Boolean(default=True)
    warehouse_id = fields.Many2one('stock.warehouse', readonly=True, copy=False)
    location_id = fields.Many2one(
        'stock.location', related='warehouse_id.lot_stock_id', store=True, readonly=True,
    )
    view_location_id = fields.Many2one(
        'stock.location', related='warehouse_id.view_location_id', store=True, readonly=True,
    )
    source_location_id = fields.Many2one(
        'stock.location', required=True, domain="[('usage', '=', 'internal')]",
    )
    return_location_id = fields.Many2one(
        'stock.location', required=True, domain="[('usage', '=', 'internal')]",
    )
    pricelist_id = fields.Many2one('product.pricelist', readonly=True, copy=False)
    analytic_account_id = fields.Many2one('account.analytic.account', readonly=True, copy=False)
    analytic_group_id = fields.Many2one(
        'account.analytic.group',
        string='Analytic Group',
        domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]",
    )
    transfer_type_id = fields.Many2one('stock.picking.type', readonly=True, copy=False)
    return_type_id = fields.Many2one('stock.picking.type', readonly=True, copy=False)
    user_ids = fields.Many2many(
        'res.users', 'flagship_shop_users_rel', 'shop_id', 'user_id',
        string='Shop Users',
    )
    default_partner_id = fields.Many2one('res.partner', string='Walk-in Customer')
    auto_validate_delivery = fields.Boolean(
        default=True,
        help='When a flagship sale order is confirmed, validate its delivery automatically.',
    )
    auto_create_invoice = fields.Boolean(
        string='Auto-create & post invoice on delivery',
        default=False,
        help='If enabled, validating the sale delivery creates and posts the customer '
             'invoice (sudo, without Billing access for shop users). Flagship Admin only.',
    )
    payment_journal_id = fields.Many2one(
        'account.journal',
        string='Payment journal',
        domain="[('type', 'in', ('bank', 'cash')), ('company_id', '=', company_id)]",
        help='Default journal for customer payments received at this shop.',
    )
    payment_credit_account_id = fields.Many2one(
        'account.account',
        string='Payment credit account',
        domain="[('company_id', '=', company_id)]",
        help='Account credited on customer payments (receivable / clearing). '
             'Leave empty to use the partner receivable account.',
    )

    @api.model
    def _flagship_products_on_hand_action(self):
        shop = self._flagship_default_shop_for_user()
        action = self.env.ref('bq_flagship.action_flagship_products_on_hand').read()[0]
        ctx = dict(action.get('context') or {})
        if isinstance(ctx, str):
            ctx = eval(ctx) if ctx else {}
        if shop:
            ctx['location'] = shop.location_id.id
        action['context'] = ctx
        return action

    @api.model
    def _flagship_default_shop_for_user(self):
        user = self.env.user
        if user.has_group('bq_flagship.group_flagship_admin'):
            return self.browse()
        shops = user.flagship_shop_ids
        return shops if len(shops) == 1 else self.browse()

    _sql_constraints = [
        (
            'code_company_uniq',
            'unique(code, company_id)',
            'Shop code must be unique per company.',
        ),
    ]

    @api.constrains('source_location_id', 'return_location_id')
    def _check_hq_locations(self):
        for shop in self:
            for loc in (shop.source_location_id, shop.return_location_id):
                if loc and loc.flagship_store:
                    raise ValidationError(_(
                        'HQ source and return locations must not be flagship shop locations.'
                    ))

    def unlink(self):
        raise UserError(_('Archive the shop instead of deleting it.'))

    @api.model
    def create(self, vals):
        company = self.env['res.company'].browse(vals.get('company_id') or self.env.company.id)
        self._validate_location_vals(vals, company)
        code = vals['code']
        if len(code) > 5:
            raise ValidationError(_('Shop code must be at most 5 characters.'))

        Warehouse = self.env['stock.warehouse'].sudo().with_context(
            flagship_warehouse_names=True,
        )
        warehouse = Warehouse.create({
            'name': vals['name'],
            'code': code,
            'company_id': company.id,
            'reception_steps': 'one_step',
            'delivery_steps': 'ship_only',
        })

        shop = super(FlagshipShop, self).create(vals)
        warehouse.sudo().write({'flagship_shop_id': shop.id})

        group = shop.analytic_group_id
        if not group:
            group = company.flagship_default_analytic_group_id
        if not group:
            group = self.env['account.analytic.group'].sudo().create({
                'name': vals['name'],
                'company_id': company.id,
            })
            shop.analytic_group_id = group.id

        analytic = self.env['account.analytic.account'].sudo().create({
            'name': vals['name'],
            'company_id': company.id,
            'group_id': group.id,
        })
        pricelist = self.env['product.pricelist'].sudo().create({
            'name': '%s Pricelist' % vals['name'],
            'currency_id': company.currency_id.id,
            'company_id': company.id,
            'flagship_shop_id': shop.id,
        })

        PickingType = self.env['stock.picking.type'].sudo()
        lot_stock = warehouse.lot_stock_id
        transfer_type = PickingType.create({
            'name': _('Transfer to Flagship – %s') % shop.name,
            'warehouse_id': warehouse.id,
            'code': 'internal',
            'sequence_code': 'TTF',
            'default_location_src_id': shop.source_location_id.id,
            'default_location_dest_id': lot_stock.id,
            'company_id': company.id,
            'flagship_role': 'transfer',
        })
        return_type = PickingType.create({
            'name': _('Return to HQ – %s') % shop.name,
            'warehouse_id': warehouse.id,
            'code': 'internal',
            'sequence_code': 'RHQ',
            'default_location_src_id': lot_stock.id,
            'default_location_dest_id': shop.return_location_id.id,
            'company_id': company.id,
            'flagship_role': 'return',
        })
        if warehouse.out_type_id:
            out_vals = {'flagship_role': 'sale'}
            if 'serial_assignment_mode' in PickingType._fields:
                out_vals['serial_assignment_mode'] = 'manual'
            warehouse.out_type_id.sudo().write(out_vals)

        shop.write({
            'warehouse_id': warehouse.id,
            'pricelist_id': pricelist.id,
            'analytic_account_id': analytic.id,
            'transfer_type_id': transfer_type.id,
            'return_type_id': return_type.id,
        })
        shop._flag_locations_under_shop()
        return shop

    def _flag_locations_under_shop(self):
        if not self.view_location_id:
            return
        locations = self.env['stock.location'].sudo().search([
            ('id', 'child_of', self.view_location_id.id),
        ])
        locations.write({'flagship_store': True})

    @api.model
    def action_refresh_flagship_store_flag(self):
        """Re-apply flagship_store on existing shops (module upgrade / migration)."""
        for shop in self.sudo().search([('view_location_id', '!=', False)]):
            shop._flag_locations_under_shop()
        return True

    _FLAGSHIP_LOCATION_READ_DOMAIN = (
        "['|', ('id', 'child_of', user.flagship_location_ids.ids), "
        "('usage', 'in', ('customer', 'supplier', 'view'))]"
    )

    @api.model
    def sync_flagship_location_read_rule(self):
        """Allow partner locations for sale delivery barcode (stock_barcode state RPC)."""
        rule = self.env.ref('bq_flagship.rule_stock_location_fs', raise_if_not_found=False)
        if rule and rule.domain_force != self._FLAGSHIP_LOCATION_READ_DOMAIN:
            rule.sudo().write({'domain_force': self._FLAGSHIP_LOCATION_READ_DOMAIN})
        return True

    @api.model
    def remove_production_demo_artifacts(self):
        """Remove demo menus/params left from older module versions (not shipped anymore)."""
        env = self.env(su=True)
        for xmlid in (
            'bq_flagship.menu_flagship_ensure_demo_incoming',
            'bq_flagship.menu_flagship_ensure_cumilla_serial_demo',
            'bq_flagship.action_ensure_demo_incoming_transfer',
            'bq_flagship.action_ensure_cumilla_serial_barcode_demo',
            'bq_flagship.icp_flagship_allow_demo_loaders',
            'bq_flagship.demo_analytic_group_heron',
        ):
            rec = env.ref(xmlid, raise_if_not_found=False)
            if rec:
                rec.unlink()
        ICP = self.env['ir.config_parameter'].sudo()
        for key in ('bq_flagship.allow_demo_loaders',):
            param = ICP.search([('key', '=', key)], limit=1)
            if param:
                param.unlink()
        return True

    @api.model
    def sync_flagship_admin_group_implied(self):
        """HQ admin: standard Odoo manager groups, not shop-operator User/Manager."""
        admin = self.env.ref('bq_flagship.group_flagship_admin', raise_if_not_found=False)
        if not admin:
            return True
        implied = self.env['res.groups']
        for xmlid in (
            'base.group_user',
            'stock.group_stock_manager',
            'sales_team.group_sale_manager',
            'analytic.group_analytic_accounting',
            'account.group_account_manager',
            'mrp.group_mrp_manager',
        ):
            grp = self.env.ref(xmlid, raise_if_not_found=False)
            if grp:
                implied |= grp
        for drop_xmlid in (
            'bq_flagship.group_flagship_manager',
            'bq_flagship.group_flagship_user',
        ):
            drop = self.env.ref(drop_xmlid, raise_if_not_found=False)
            if drop:
                implied -= drop
        if implied != admin.implied_ids:
            admin.sudo().write({'implied_ids': [(6, 0, implied.ids)]})
        return True

    @api.model
    def sync_flagship_barcode_serial_setup(self):
        """Lot/serial security groups + manual barcode on flagship sale deliveries."""
        group_user = self.env.ref('bq_flagship.group_flagship_user', raise_if_not_found=False)
        if group_user:
            implied = group_user.implied_ids
            for xmlid in ('stock.group_production_lot', 'stock.group_tracking_lot'):
                extra = self.env.ref(xmlid, raise_if_not_found=False)
                if extra and extra not in implied:
                    implied |= extra
            if implied != group_user.implied_ids:
                group_user.sudo().write({'implied_ids': [(6, 0, implied.ids)]})

        PickingType = self.env['stock.picking.type'].sudo()
        if 'serial_assignment_mode' not in PickingType._fields:
            return True
        sale_types = PickingType.search([('flagship_role', '=', 'sale')])
        for picking_type in sale_types.filtered(
            lambda pt: pt.serial_assignment_mode != 'manual',
        ):
            picking_type.write({'serial_assignment_mode': 'manual'})
        return True

    @api.model
    def purge_aborted_flagship_scan_metadata(self):
        """DBs upgraded on discount/scan branches left ir.model data for removed models."""
        cr = self.env.cr
        env = self.env(su=True)
        for xmlid in (
            'bq_flagship.view_order_form_flagship_scan_sell',
            'bq_flagship.action_flagship_scan_sell',
            'bq_flagship.menu_flagship_scan_sell',
            'bq_flagship.assets_backend',
        ):
            rec = env.ref(xmlid, raise_if_not_found=False)
            if rec:
                rec.unlink()

        def _sql_purge_model(model_name):
            cr.execute("DELETE FROM ir_model_data WHERE model = %s", (model_name,))
            cr.execute(
                """
                DELETE FROM ir_model_data
                WHERE model = 'ir.model.fields'
                  AND res_id IN (
                      SELECT id FROM ir_model_fields WHERE model = %s
                  )
                """,
                (model_name,),
            )
            cr.execute(
                """
                DELETE FROM ir_model_data
                WHERE model = 'ir.model.access'
                  AND res_id IN (
                      SELECT a.id FROM ir_model_access a
                      JOIN ir_model m ON m.id = a.model_id
                      WHERE m.model = %s
                  )
                """,
                (model_name,),
            )
            cr.execute(
                """
                DELETE FROM ir_model_data
                WHERE model = 'ir.rule'
                  AND res_id IN (
                      SELECT r.id FROM ir_rule r
                      JOIN ir_model m ON m.id = r.model_id
                      WHERE m.model = %s
                  )
                """,
                (model_name,),
            )
            cr.execute(
                """
                DELETE FROM ir_model_access
                WHERE model_id IN (SELECT id FROM ir_model WHERE model = %s)
                """,
                (model_name,),
            )
            cr.execute(
                """
                DELETE FROM ir_rule
                WHERE model_id IN (SELECT id FROM ir_model WHERE model = %s)
                """,
                (model_name,),
            )
            cr.execute("DELETE FROM ir_model_fields WHERE model = %s", (model_name,))
            cr.execute(
                """
                DELETE FROM ir_model_data
                WHERE model = 'ir.model'
                  AND res_id IN (SELECT id FROM ir_model WHERE model = %s)
                """,
                (model_name,),
            )
            cr.execute("DELETE FROM ir_model WHERE model = %s", (model_name,))

        _sql_purge_model('flagship.scan.log')
        cr.execute(
            "DELETE FROM ir_model_data WHERE module = %s AND name LIKE %s",
            ('bq_flagship', '%scan_log%'),
        )
        so_scan_fields = (
            'flagship_scan_input',
            'flagship_from_scan_menu',
            'flagship_last_scan_level',
            'flagship_last_scan_message',
            'flagship_scan_log_ids',
        )
        cr.execute(
            """
            DELETE FROM ir_model_data
            WHERE model = 'ir.model.fields'
              AND res_id IN (
                  SELECT id FROM ir_model_fields
                  WHERE model = 'sale.order' AND name = ANY(%s)
              )
            """,
            (list(so_scan_fields),),
        )
        cr.execute(
            """
            DELETE FROM ir_model_fields
            WHERE model = 'sale.order' AND name = ANY(%s)
            """,
            (list(so_scan_fields),),
        )
        cr.execute("DROP TABLE IF EXISTS flagship_scan_log CASCADE")
        return True

    @api.model
    def _validate_location_vals(self, vals, company):
        Location = self.env['stock.location']
        for fname in ('source_location_id', 'return_location_id'):
            loc_id = vals.get(fname)
            if not loc_id:
                continue
            loc = Location.browse(loc_id)
            if loc.usage != 'internal':
                raise ValidationError(_('Location %s must be internal usage.') % loc.display_name)
            if loc.company_id and loc.company_id != company:
                raise ValidationError(_('Location %s must belong to the shop company.') % loc.display_name)
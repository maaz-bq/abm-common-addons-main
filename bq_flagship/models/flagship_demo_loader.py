# -*- coding: utf-8 -*-
import logging

from odoo import SUPERUSER_ID, api, models, _

_logger = logging.getLogger(__name__)

DEMO_PASSWORD = 'FlagshipDemo2026!'


def _demo_set_location_qty(cr, product_id, location, qty):
    """Set on-hand qty without triggering GDL quant extensions."""
    company_id = location.company_id.id
    cr.execute(
        """
        SELECT id FROM stock_quant
        WHERE product_id = %s AND location_id = %s
          AND COALESCE(lot_id, 0) = 0 AND COALESCE(package_id, 0) = 0
        LIMIT 1
        """,
        (product_id, location.id),
    )
    row = cr.fetchone()
    if row:
        cr.execute(
            "UPDATE stock_quant SET quantity = %s, write_date = NOW() AT TIME ZONE 'UTC' WHERE id = %s",
            (qty, row[0]),
        )
    else:
        cr.execute(
            """
            INSERT INTO stock_quant (
                product_id, location_id, quantity, reserved_quantity,
                company_id, create_uid, write_uid, create_date, write_date
            ) VALUES (%s, %s, %s, 0, %s, 1, 1, NOW() AT TIME ZONE 'UTC', NOW() AT TIME ZONE 'UTC')
            """,
            (product_id, location.id, qty, company_id),
        )


def _demo_ensure_loc_category_accounts(env, product, locations):
    """GDL internal transfer validate needs cat.loc.acc.settings per location."""
    if 'cat.loc.acc.settings' not in env.registry or not product.categ_id:
        return
    CatLoc = env['cat.loc.acc.settings'].sudo()
    company = product.company_id
    if not company and locations:
        company = locations[:1].company_id
    if not company:
        company = env.company
    template = CatLoc.search([('cat_id', '=', product.categ_id.id)], limit=1)
    account = template.account_id if template else env['account.account'].sudo().browse()
    if not account:
        account = env['account.account'].sudo().search([
            ('company_id', '=', company.id),
        ], limit=1)
    if not account:
        return
    for location in locations:
        if CatLoc.search([
            ('cat_id', '=', product.categ_id.id),
            ('location_id', '=', location.id),
        ], limit=1):
            continue
        CatLoc.create({
            'cat_id': product.categ_id.id,
            'location_id': location.id,
            'account_id': account.id,
        })


def _ensure_demo_incoming_transfer(env, shop, product, hq_source):
    """One open HQ→shop transfer with origin FLAGSHIP-DEMO-INCOMING (sequence name, not fixed)."""
    Picking = env['stock.picking'].sudo()
    open_transfer = Picking.search([
        ('picking_type_id', '=', shop.transfer_type_id.id),
        ('origin', '=', 'FLAGSHIP-DEMO-INCOMING'),
        ('state', 'not in', ('done', 'cancel')),
    ], limit=1)
    if open_transfer:
        open_transfer.write({'is_transfer_release': True})
        return open_transfer
    picking = Picking.create({
        'origin': 'FLAGSHIP-DEMO-INCOMING',
        'picking_type_id': shop.transfer_type_id.id,
        'location_id': hq_source.id,
        'location_dest_id': shop.location_id.id,
        'move_lines': [(0, 0, {
            'name': product.display_name,
            'product_id': product.id,
            'product_uom_qty': 10,
            'product_uom': product.uom_id.id,
            'location_id': hq_source.id,
            'location_dest_id': shop.location_id.id,
        })],
    })
    picking.action_confirm()
    picking.write({'is_transfer_release': True})
    return picking


class FlagshipShop(models.Model):
    _inherit = 'flagship.shop'

    @api.model
    def ensure_cumilla_serial_barcode_demo(self):
        """20 serial units at HCUM for delivery barcode testing (idempotent)."""
        env = self.env(user=SUPERUSER_ID)
        shop = self.sudo().search([('code', '=', 'HCUM')], limit=1)
        if not shop:
            raise ValueError(_('Demo shop HCUM not found. Run flagship demo scenarios first.'))
        ProductTmpl = env['product.template'].sudo()
        demo_name = 'Flagship Demo Serial Phone'
        tmpl = ProductTmpl.search([
            '|',
            ('default_code', '=', 'FLAGSHIP-DEMO-SERIAL'),
            ('name', '=', demo_name),
        ], limit=1)
        ref_prod = env['product.product'].sudo().search([
            ('type', '=', 'product'), ('sale_ok', '=', True),
        ], limit=1)
        categ = ref_prod.categ_id if ref_prod else env.ref('product.product_category_all')
        if not tmpl:
            tmpl = ProductTmpl.create({
                'name': demo_name,
                'type': 'product',
                'categ_id': categ.id,
                'tracking': 'serial',
                'is_flagship': True,
                'sale_ok': True,
                'list_price': 15000.0,
                'default_code': 'FLAGSHIP-DEMO-SERIAL',
                'barcode': 'FLAGSHIP-DEMO-SERIAL',
            })
        else:
            tmpl.write({
                'default_code': 'FLAGSHIP-DEMO-SERIAL',
                'barcode': 'FLAGSHIP-DEMO-SERIAL',
                'tracking': 'serial',
                'is_flagship': True,
                'sale_ok': True,
                'categ_id': categ.id,
            })
        product = tmpl.product_variant_id
        partner = env['res.partner'].sudo().search([
            ('name', '=', 'Flagship Demo Walk-in Customer'),
        ], limit=1)
        if partner:
            if partner.state != 'approved':
                partner.sudo().write({
                    'is_flagship': True,
                    'customer_rank': 1,
                    'state': 'approved',
                })
            elif not partner.is_flagship:
                env.cr.execute(
                    'UPDATE res_partner SET is_flagship = %s WHERE id = %s',
                    (True, partner.id),
                )
                partner.invalidate_cache(['is_flagship'])
        shop.write({
            'auto_validate_delivery': False,
            'default_partner_id': partner.id if partner else False,
        })
        if shop.pricelist_id and not shop.pricelist_id.item_ids.filtered(
            lambda i: i.product_id == product or i.applied_on == '3_global'
        ):
            env['product.pricelist.item'].sudo().create({
                'pricelist_id': shop.pricelist_id.id,
                'applied_on': '1_product',
                'product_id': product.id,
                'compute_price': 'fixed',
                'fixed_price': 15000.0,
            })
        Lot = env['stock.production.lot'].sudo()
        Quant = env['stock.quant'].sudo()
        created_serials = []
        for idx in range(1, 21):
            serial_name = 'DEMO-SN-CUM-%03d' % idx
            lot = Lot.search([
                ('name', '=', serial_name),
                ('product_id', '=', product.id),
            ], limit=1)
            if not lot:
                lot = Lot.create({
                    'name': serial_name,
                    'product_id': product.id,
                    'company_id': shop.company_id.id,
                })
            existing = Quant.search([
                ('product_id', '=', product.id),
                ('location_id', '=', shop.location_id.id),
                ('lot_id', '=', lot.id),
            ], limit=1)
            if not existing:
                Quant._update_available_quantity(product, shop.location_id, 1.0, lot_id=lot)
            elif existing.quantity < 1:
                Quant._update_available_quantity(
                    product, shop.location_id, 1.0 - existing.quantity, lot_id=lot,
                )
            created_serials.append(serial_name)
        _logger.info(
            'Cumilla serial barcode demo: %s lots at %s',
            len(created_serials), shop.location_id.display_name,
        )
        return {
            'product': product.display_name,
            'product_id': product.id,
            'shop': shop.name,
            'location': shop.location_id.display_name,
            'serial_count': len(created_serials),
            'serials_sample': created_serials[:5],
            'scan_hint': _('Scan serial labels DEMO-SN-CUM-001 … 020 on the delivery barcode page.'),
        }

    @api.model
    def ensure_demo_incoming_transfer(self):
        """Create or refresh the Cumilla demo incoming transfer (Flagship Admin / shell)."""
        env = self.env(user=SUPERUSER_ID)
        shop = self.sudo().search([('code', '=', 'HCUM')], limit=1)
        if not shop:
            raise ValueError(_('Demo shop HCUM not found. Run full load_demo_scenarios first.'))
        pid = env['ir.config_parameter'].sudo().get_param('bq_flagship.demo_product_id')
        product = env['product.product'].sudo().browse(int(pid)) if pid else env['product.product'].browse()
        if not product:
            product = env['product.product'].sudo().search([
                ('type', '=', 'product'), ('sale_ok', '=', True),
            ], limit=1)
        hq_source = shop.source_location_id
        if not hq_source:
            parent = env.ref('stock.stock_location_stock')
            hq_source = env['stock.location'].sudo().search([
                ('name', '=', 'Flagship Demo HQ Source'),
                ('company_id', '=', shop.company_id.id),
            ], limit=1) or env['stock.location'].sudo().create({
                'name': 'Flagship Demo HQ Source',
                'usage': 'internal',
                'location_id': parent.id,
                'company_id': shop.company_id.id,
            })
        picking = _ensure_demo_incoming_transfer(env, shop, product, hq_source)
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'stock.picking',
            'res_id': picking.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.model
    def load_demo_scenarios(self):
        """Idempotent demo users, shops, stock, and one HQ→Cumilla transfer (to validate)."""
        ICP = self.env['ir.config_parameter'].sudo()
        if ICP.get_param('bq_flagship.demo_scenarios_loaded') == '1':
            _logger.info('bq_flagship demo scenarios already loaded (skip).')
            return True
        if self.env.context.get('skip_flagship_demo_scenarios'):
            return True
        env = self.env(user=SUPERUSER_ID)
        company = env.ref('base.main_company')
        Tag = 'bq_flagship_demo'
        _logger.info('Loading %s flagship demo scenarios…', Tag)

        group_user = env.ref('bq_flagship.group_flagship_user')
        group_manager = env.ref('bq_flagship.group_flagship_manager')
        group_admin = env.ref('bq_flagship.group_flagship_admin')
        group_stock_user = env.ref('stock.group_stock_user')

        analytic_group = env['account.analytic.group'].search([
            ('name', '=', 'Heron'),
            ('company_id', '=', company.id),
        ], limit=1)
        if not analytic_group:
            analytic_group = env['account.analytic.group'].create({
                'name': 'Heron',
                'company_id': company.id,
            })
        company.write({'flagship_default_analytic_group_id': analytic_group.id})

        parent_loc = env.ref('stock.stock_location_stock')
        Location = env['stock.location'].sudo()
        hq_source = Location.search([
            ('name', '=', 'Flagship Demo HQ Source'),
            ('company_id', '=', company.id),
        ], limit=1)
        if not hq_source:
            hq_source = Location.create({
                'name': 'Flagship Demo HQ Source',
                'usage': 'internal',
                'location_id': parent_loc.id,
                'company_id': company.id,
            })
        hq_return = Location.search([
            ('name', '=', 'Flagship Demo HQ Return'),
            ('company_id', '=', company.id),
        ], limit=1)
        if not hq_return:
            hq_return = Location.create({
                'name': 'Flagship Demo HQ Return',
                'usage': 'internal',
                'location_id': parent_loc.id,
                'company_id': company.id,
            })

        partner = env['res.partner'].sudo().search([
            ('name', '=', 'Flagship Demo Walk-in Customer'),
        ], limit=1)
        if not partner:
            partner = env['res.partner'].sudo().create({
                'name': 'Flagship Demo Walk-in Customer',
                'customer_rank': 1,
            })
        if 'state' in partner._fields and partner.state != 'approved':
            partner.sudo().write({'state': 'approved'})

        product = env['product.product'].sudo().search([
            ('name', '=', 'Flagship Demo FG'),
        ], limit=1)
        if not product:
            product = env['product.product'].sudo().search([
                ('type', '=', 'product'),
                ('sale_ok', '=', True),
            ], limit=1)
        if not product:
            raise ValueError(_(
                'Flagship demo: no storable product found in database. '
                'Create any stockable product first, then upgrade bq_flagship again.'
            ))
        env['ir.config_parameter'].sudo().set_param(
            'bq_flagship.demo_product_id', str(product.id),
        )

        demo_locations = hq_source | hq_return
        shops = {}
        for code, name in (
            ('HCUM', 'Heron Cumilla'),
            ('HBAN', 'Heron Banani'),
            ('HMIR', 'Heron Mirpur'),
        ):
            shop = self.sudo().search([
                ('code', '=', code),
                ('company_id', '=', company.id),
            ], limit=1)
            if not shop:
                shop = self.sudo().create({
                    'name': name,
                    'code': code,
                    'company_id': company.id,
                    'source_location_id': hq_source.id,
                    'return_location_id': hq_return.id,
                    'analytic_group_id': analytic_group.id,
                    'default_partner_id': partner.id,
                })
            else:
                shop.sudo().write({
                    'default_partner_id': partner.id,
                    'source_location_id': hq_source.id,
                    'return_location_id': hq_return.id,
                })
                shop._flag_locations_under_shop()
            shops[code] = shop
            demo_locations |= shop.location_id | shop.return_location_id
            if not shop.pricelist_id.item_ids:
                env['product.pricelist.item'].sudo().create({
                    'pricelist_id': shop.pricelist_id.id,
                    'applied_on': '3_global',
                    'compute_price': 'fixed',
                    'fixed_price': 150.0,
                })

        def _ensure_user(login, name, groups, shop_records=None):
            Users = env['res.users'].sudo()
            user = Users.search([('login', '=', login)], limit=1)
            group_ids = [(6, 0, groups)]
            vals = {
                'name': name,
                'login': login,
                'email': login,
                'company_id': company.id,
                'company_ids': [(6, 0, company.ids)],
                'groups_id': group_ids,
                'active': True,
            }
            if user:
                user.write(vals)
            else:
                vals['password'] = DEMO_PASSWORD
                user = Users.with_context(
                    no_reset_password=True,
                    mail_create_nolog=True,
                    mail_notrack=True,
                ).create(vals)
            if shop_records is not None:
                for shop in shop_records:
                    shop.sudo().write({'user_ids': [(4, user.id)]})
            return user

        _ensure_user(
            'flagship_demo_admin',
            'Flagship Demo Admin (HQ)',
            [env.ref('base.group_user').id, group_admin.id],
        )
        _ensure_user(
            'flagship_demo_hq',
            'Flagship Demo HQ Stock (replenish)',
            [env.ref('base.group_user').id, group_stock_user.id],
        )
        _ensure_user(
            'flagship_demo_cumilla',
            'Flagship Demo Cumilla User',
            [env.ref('base.group_user').id, group_user.id],
            shops['HCUM'],
        )
        _ensure_user(
            'flagship_demo_cumilla_mgr',
            'Flagship Demo Cumilla Manager',
            [env.ref('base.group_user').id, group_manager.id],
            shops['HCUM'],
        )
        _ensure_user(
            'flagship_demo_banani',
            'Flagship Demo Banani User',
            [env.ref('base.group_user').id, group_user.id],
            shops['HBAN'],
        )
        _ensure_user(
            'flagship_demo_multi',
            'Flagship Demo Multi-Shop User',
            [env.ref('base.group_user').id, group_user.id],
            shops['HCUM'] | shops['HBAN'],
        )
        noshop = _ensure_user(
            'flagship_demo_noshop',
            'Flagship Demo No Shop (negative test)',
            [env.ref('base.group_user').id, group_user.id],
            shop_records=self.browse(),
        )
        for shop in self.sudo().search([('code', 'in', ('HCUM', 'HBAN', 'HMIR'))]):
            shop.write({'user_ids': [(3, noshop.id)]})

        _demo_ensure_loc_category_accounts(env, product, demo_locations)
        if 'is_transfer_journal' in Location._fields:
            demo_locations.sudo().write({'is_transfer_journal': False})

        cr = env.cr
        _demo_set_location_qty(cr, product.id, hq_source, 500)
        _demo_set_location_qty(cr, product.id, shops['HCUM'].location_id, 25)
        _demo_set_location_qty(cr, product.id, shops['HBAN'].location_id, 15)
        _demo_set_location_qty(cr, product.id, shops['HMIR'].location_id, 0)
        env['stock.quant'].invalidate_cache()

        _ensure_demo_incoming_transfer(env, shops['HCUM'], product, hq_source)

        cr.execute(
            'UPDATE product_template SET is_flagship = %s WHERE id = %s',
            (True, product.product_tmpl_id.id),
        )
        cr.execute(
            'UPDATE product_product SET is_flagship = %s WHERE product_tmpl_id = %s',
            (True, product.product_tmpl_id.id),
        )
        product.invalidate_cache(['is_flagship'])
        journal = env['account.journal'].sudo().search([
            ('type', 'in', ('cash', 'bank')),
            ('company_id', '=', company.id),
        ], limit=1)
        for shop in shops.values():
            if journal:
                shop.sudo().write({'payment_journal_id': journal.id})
            if shop.default_partner_id:
                cr.execute(
                    'UPDATE res_partner SET is_flagship = %s WHERE id = %s',
                    (True, shop.default_partner_id.id),
                )

        ICP.set_param('bq_flagship.demo_scenarios_loaded', '1')
        _logger.info('%s: demo scenarios ready (password: %s)', Tag, DEMO_PASSWORD)
        return True
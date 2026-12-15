# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""Schedule VAT pushes and clear sync_ok when mapped master fields change."""

from odoo import api, models


# Fields that feed CUSTOMERINFO / SUPPLIERINFO payloads (wizard partner rows).
_PARTNER_CUSTOMER_MAPPED = frozenset({
    'name', 'partner_code', 'street', 'street2', 'city', 'phone', 'mobile',
    'vat', 'mobile_customer_type', 'state', 'company_id', 'active',
    'parent_id', 'child_ids',
})
_PARTNER_SUPPLIER_MAPPED = frozenset({
    'name', 'partner_code', 'vendor_code', 'street', 'street2', 'phone', 'mobile',
    'vat', 'mobile_customer_type', 'state', 'company_id', 'active',
    'parent_id', 'child_ids',
})

# Fields that feed PRODUCTINFO / RAWMATERIALINFO (template + variant).
_PRODUCT_TMPL_MAPPED = frozenset({
    'name', 'list_price', 'product_code', 'default_code', 'commercial_code',
    'commercial_desc', 'hs_code', 'tariff_type', 'vat_type', 'carton_size',
    'taxes_id', 'atv_percent', 'sd_percent', 'ait_percent', 'cd_percent',
    'rd_percent', 'cfd_percent', 'sd_price', 'uom_id', 'company_id',
    'product_tags_ids', 'active', 'state',
})
_PRODUCT_VARIANT_MAPPED = frozenset({
    'name', 'list_price', 'default_code', 'barcode', 'active', 'taxes_id',
    'uom_id', 'product_tmpl_id',
})

_UOM_MAPPED = frozenset({
    'name', 'unique_identifier', 'active',
})

_BRANCH_MAPPED = frozenset({
    'name', 'store_no', 'store_address', 'vat_reg', 'store_manager_id',
    'email', 'mobile', 'phone', 'store_zone_id', 'company_id', 'active', 'state',
    'vat_sale_branch',
})

_SYNC_OK_ONLY_BRANCH = frozenset({'branch_sync_ok'})

_SYNC_OK_ONLY_PARTNER = frozenset({'customer_sync_ok', 'supplier_sync_ok'})
_SYNC_OK_ONLY_PRODUCT = frozenset({'product_sync_ok', 'raw_material_sync_ok'})
_SYNC_OK_ONLY_UOM = frozenset({'unit_sync_ok'})


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def _vat_clear_partner_sync_ok(self, vals):
        """Clear customer/supplier sync_ok when a mapped master field changes."""
        keys = set(vals)
        if not keys or keys <= _SYNC_OK_ONLY_PARTNER:
            return
        clear_customer = bool(keys & _PARTNER_CUSTOMER_MAPPED)
        clear_supplier = bool(keys & _PARTNER_SUPPLIER_MAPPED)
        if not clear_customer and not clear_supplier:
            return
        Partner = self.sudo()
        for partner in Partner:
            commercial = partner.commercial_partner_id
            targets = commercial | partner
            payload = {}
            if clear_customer and any(p.customer_sync_ok for p in targets):
                payload['customer_sync_ok'] = False
            if clear_supplier and any(p.supplier_sync_ok for p in targets):
                payload['supplier_sync_ok'] = False
            if payload:
                # Bypass zb_partner_approve via sync_ok-only write on res_partner.
                targets.filtered(
                    lambda p: (
                        (payload.get('customer_sync_ok') is False and p.customer_sync_ok)
                        or (payload.get('supplier_sync_ok') is False and p.supplier_sync_ok)
                    )
                ).write(payload)

    def _vat_schedule_partners(self):
        partners = self.mapped('commercial_partner_id')
        customers = partners.filtered(lambda partner: (
            not partner.parent_id
            and partner.mobile_customer_type != 'vendor'
            and partner.state == 'approved'
            and not partner.customer_sync_ok
        ))
        suppliers = partners.filtered(lambda partner: (
            not partner.parent_id
            and partner.mobile_customer_type == 'vendor'
            and partner.state == 'approved'
            and not partner.supplier_sync_ok
        ))
        gateway = self.env['vat.api.gateway']
        if customers:
            gateway.schedule('customer', customers.ids)
        if suppliers:
            gateway.schedule('supplier', suppliers.ids)

    @api.model
    def create(self, vals):
        partner = super(ResPartner, self).create(vals)
        partner._vat_schedule_partners()
        return partner

    def write(self, vals):
        result = super(ResPartner, self).write(vals)
        self._vat_clear_partner_sync_ok(vals)
        self._vat_schedule_partners()
        return result


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    def _vat_clear_product_sync_ok_from_template(self, vals):
        keys = set(vals)
        if not keys or not (keys & _PRODUCT_TMPL_MAPPED):
            return
        variants = self.mapped('product_variant_ids').sudo()
        to_clear_fg = variants.filtered('product_sync_ok')
        to_clear_rm = variants.filtered('raw_material_sync_ok')
        if to_clear_fg:
            to_clear_fg.write({'product_sync_ok': False})
        if to_clear_rm:
            to_clear_rm.write({'raw_material_sync_ok': False})

    @api.model
    def create(self, vals):
        template = super(ProductTemplate, self).create(vals)
        template.product_variant_ids._vat_schedule_products()
        return template

    def write(self, vals):
        result = super(ProductTemplate, self).write(vals)
        self._vat_clear_product_sync_ok_from_template(vals)
        self.mapped('product_variant_ids')._vat_schedule_products()
        return result


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def _vat_clear_product_sync_ok_from_variant(self, vals):
        keys = set(vals)
        if not keys or keys <= _SYNC_OK_ONLY_PRODUCT:
            return
        if not (keys & _PRODUCT_VARIANT_MAPPED):
            return
        to_clear_fg = self.sudo().filtered('product_sync_ok')
        to_clear_rm = self.sudo().filtered('raw_material_sync_ok')
        if to_clear_fg:
            to_clear_fg.write({'product_sync_ok': False})
        if to_clear_rm:
            to_clear_rm.write({'raw_material_sync_ok': False})

    def _vat_schedule_products(self):
        approved = self.filtered(lambda product: product.state == 'approve' and product.active)
        gateway = self.env['vat.api.gateway']
        finished = approved.filtered(
            lambda product: (
                not product.product_sync_ok
                and any(product.product_tmpl_id.product_tags_ids.mapped('vat_finished_goods'))
            )
        )
        raw = approved.filtered(
            lambda product: (
                not product.raw_material_sync_ok
                and any(product.product_tmpl_id.product_tags_ids.mapped('vat_raw_materials'))
            )
        )
        if finished:
            gateway.schedule('product', finished.ids)
        if raw:
            gateway.schedule('raw_material', raw.ids)

    @api.model
    def create(self, vals):
        product = super(ProductProduct, self).create(vals)
        product._vat_schedule_products()
        return product

    def write(self, vals):
        result = super(ProductProduct, self).write(vals)
        self._vat_clear_product_sync_ok_from_variant(vals)
        self._vat_schedule_products()
        return result


class ProductTags(models.Model):
    _inherit = 'product.tags'

    def _vat_schedule_tagged_products(self):
        variants = self.mapped('product_tmpl_ids').mapped('product_variant_ids')
        if variants:
            variants._vat_schedule_products()

    @api.model
    def create(self, vals):
        tag = super(ProductTags, self).create(vals)
        if tag.vat_finished_goods or tag.vat_raw_materials:
            tag._vat_schedule_tagged_products()
        return tag

    def write(self, vals):
        result = super(ProductTags, self).write(vals)
        if {'vat_finished_goods', 'vat_raw_materials', 'product_tmpl_ids'} & set(vals):
            # Tag membership / VAT flags change mapped product eligibility and payload.
            variants = self.mapped('product_tmpl_ids').mapped('product_variant_ids').sudo()
            to_clear_fg = variants.filtered('product_sync_ok')
            to_clear_rm = variants.filtered('raw_material_sync_ok')
            if to_clear_fg:
                to_clear_fg.write({'product_sync_ok': False})
            if to_clear_rm:
                to_clear_rm.write({'raw_material_sync_ok': False})
            self._vat_schedule_tagged_products()
        return result


class AccountTax(models.Model):
    _inherit = 'account.tax'

    def write(self, vals):
        result = super(AccountTax, self).write(vals)
        # PRODUCT_VAT / VAT_RATE use the first customer tax amount.
        if {'amount', 'active', 'type_tax_use', 'name'} & set(vals):
            products = self.env['product.product'].sudo().search([
                ('taxes_id', 'in', self.ids),
                '|',
                ('product_sync_ok', '=', True),
                ('raw_material_sync_ok', '=', True),
            ])
            if products:
                products.filtered('product_sync_ok').write({'product_sync_ok': False})
                products.filtered('raw_material_sync_ok').write({'raw_material_sync_ok': False})
                products._vat_schedule_products()
        return result


class StockLocation(models.Model):
    _inherit = 'stock.location'

    def _vat_clear_branch_sync_ok(self, vals):
        keys = set(vals)
        if not keys or keys <= _SYNC_OK_ONLY_BRANCH:
            return
        if not (keys & _BRANCH_MAPPED):
            return
        to_clear = self.sudo().filtered('branch_sync_ok')
        if to_clear:
            to_clear.write({'branch_sync_ok': False})

    def _vat_schedule_branches(self):
        ready = self.filtered(lambda loc: (
            loc.vat_sale_branch
            and loc.usage == 'internal'
            and loc.state == 'done'
            and loc.store_no
            and loc.active
            and not loc.branch_sync_ok
        ))
        if ready:
            self.env['vat.api.gateway'].schedule('branch', ready.ids)

    @api.model
    def create(self, vals):
        location = super(StockLocation, self).create(vals)
        location._vat_schedule_branches()
        return location

    def write(self, vals):
        result = super(StockLocation, self).write(vals)
        self._vat_clear_branch_sync_ok(vals)
        self._vat_schedule_branches()
        return result


class UoM(models.Model):
    _inherit = 'uom.uom'

    def _vat_clear_unit_sync_ok(self, vals):
        keys = set(vals)
        if not keys or keys <= _SYNC_OK_ONLY_UOM:
            return
        if not (keys & _UOM_MAPPED):
            return
        to_clear = self.sudo().filtered('unit_sync_ok')
        if to_clear:
            to_clear.write({'unit_sync_ok': False})

    def _vat_schedule_uom(self):
        ready = self.filtered(
            lambda uom: uom.unique_identifier and uom.active and not uom.unit_sync_ok
        )
        if ready:
            self.env['vat.api.gateway'].schedule('unit', ready.ids)

    @api.model
    def create(self, vals):
        uom = super(UoM, self).create(vals)
        uom._vat_schedule_uom()
        return uom

    def write(self, vals):
        result = super(UoM, self).write(vals)
        self._vat_clear_unit_sync_ok(vals)
        self._vat_schedule_uom()
        return result


class Inventory(models.Model):
    _inherit = 'stock.inventory'

    def _vat_schedule_opening(self):
        done = self.filtered(lambda inventory: inventory.state == 'done')
        lines = done.mapped('line_ids').filtered(lambda line: line.product_id)
        if lines:
            self.env['vat.api.gateway'].schedule('opening_stock', lines.ids)

    def write(self, vals):
        result = super(Inventory, self).write(vals)
        self._vat_schedule_opening()
        return result


class StockScrap(models.Model):
    _inherit = 'stock.scrap'

    def _vat_schedule_wastage(self):
        done = self.filtered(lambda scrap: scrap.state == 'done' and scrap.product_id)
        if done:
            self.env['vat.api.gateway'].schedule('wastage', done.ids)

    def write(self, vals):
        result = super(StockScrap, self).write(vals)
        self._vat_schedule_wastage()
        return result

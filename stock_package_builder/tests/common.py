# -*- coding: utf-8 -*-
import uuid

from odoo.tests.common import SavepointCase


class PackageBuilderCommon(SavepointCase):

    @classmethod
    def setUpClass(cls):
        super(PackageBuilderCommon, cls).setUpClass()
        cls.Product = cls.env['product.product']
        cls.Lot = cls.env['stock.production.lot']
        cls.Quant = cls.env['stock.quant']
        cls.Package = cls.env['stock.quant.package']

        cls.wh = cls.env['stock.warehouse'].search([
            ('company_id', '=', cls.env.company.id),
        ], limit=1)
        cls.stock_loc = cls.wh.lot_stock_id
        cls.branch_loc = cls.env['stock.location'].create({
            'name': 'TEST-PB-BRANCH-%s' % uuid.uuid4().hex[:6],
            'location_id': cls.stock_loc.id,
            'usage': 'internal',
        })

    @classmethod
    def _unique_name(cls, prefix):
        return '%s-%s' % (prefix, uuid.uuid4().hex[:10])

    @classmethod
    def _default_product_categ(cls):
        categ = cls.env['product.category'].search([], limit=1)
        if not categ:
            categ = cls.env.ref('product.product_category_all', raise_if_not_found=False)
        return categ

    @classmethod
    def _create_serial_product(cls):
        code = cls._unique_name('TEST-PB-SRL')
        tmpl = cls.env['product.template'].create({
            'name': 'PB Test Serial %s' % code,
            'type': 'product',
            'tracking': 'serial',
            'default_code': code,
            'categ_id': cls._default_product_categ().id,
        })
        return tmpl.product_variant_id

    def _create_lot(self, product, name=None):
        name = name or self._unique_name('TEST-PB-SN')
        return self.Lot.create({
            'name': name,
            'product_id': product.id,
            'company_id': self.env.company.id,
        })

    def _add_loose_serial(self, product, location, lot_name=None):
        lot = self._create_lot(product, lot_name)
        self.Quant._update_available_quantity(
            product, location, 1.0, lot_id=lot,
        )
        return lot

    def _create_package(self, location, product):
        return self.Package.create({
            'name': self._unique_name('TEST-PB-PACK'),
            'build_location_id': location.id,
            'product_id': product.id,
        })

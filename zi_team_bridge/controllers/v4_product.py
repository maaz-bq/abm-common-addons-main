# -*- coding: utf-8 -*-
from odoo import http

from odoo.addons.zi_team_bridge.controllers.v4_api import TeamV4ApiMixin, json_err, json_ok
from odoo.addons.zi_team_bridge.utils.product_domain import (
    product_active_domain,
    product_catalog_domain,
)


class TeamV4ProductController(http.Controller, TeamV4ApiMixin):

    @http.route('/api/v4/product_list', type='json', auth='none', methods=['POST'], csrf=False)
    def product_list(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/product_list')
        if err:
            return err
        recs = env['product.product'].search(product_catalog_domain(env, kw))
        rows = []
        for rec in recs:
            name = rec.name
            if 'name_for_app_ecom' in rec._fields and rec.name_for_app_ecom:
                name = rec.name_for_app_ecom
            rows.append({
                'id': rec.id,
                'name': name or None,
                'price': rec.list_price or None,
                'sku': rec.product_code if 'product_code' in rec._fields else None,
                'category': rec.categ_id.name if rec.categ_id else None,
                'detail': rec.description or None,
                'image': rec.image_1920 if rec.image_1920 else None,
                'brand': rec.brand.name if 'brand' in rec._fields and rec.brand else None,
                'complain_product': bool(rec.complain_product) if 'complain_product' in rec._fields else False,
            })
        return json_ok(rows)

    @http.route('/api/v4/product/stock', type='json', auth='none', methods=['POST'], csrf=False)
    def product_stock(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/product/stock')
        if err:
            return err
        domain = product_active_domain(env, kw)
        fields_to_read = kw.get('fields_to_read')
        if not fields_to_read:
            fields_to_read = ['id', 'name', 'list_price', 'categ_id', 'active']
            if 'Access to product costs' in env.user.groups_id.mapped('name'):
                extra = ['standard_price']
                if 'other_cost' in env['product.product']._fields:
                    extra.append('other_cost')
                fields_to_read.extend(extra)
        try:
            rows = env['product.product'].search_read(domain, fields=fields_to_read)
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok(rows)

    @http.route('/api/v4/product/stock/<int:product_id>', type='json', auth='none', methods=['POST'], csrf=False)
    def product_stock_detail(self, product_id=None, **kw):
        env, claims, err = self._auth(kw, '/api/v4/product/stock/<id>')
        if err:
            return err
        product_id = product_id or kw.get('product_id')
        if product_id is None:
            return json_err(400, 'Invalid product ID')
        domain = [('location_id.usage', '=', 'internal'), ('product_id', '=', product_id)]
        if kw.get('location_id'):
            domain.append(('location_id', '=', kw.get('location_id')))
        fields_to_read = kw.get('fields_to_read') or [
            'id', 'display_name', 'location_id', 'quantity', 'product_uom_id',
        ]
        try:
            rows = env['stock.quant'].search_read(domain, fields=fields_to_read)
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok(rows)

    @http.route('/api/v4/product/category', type='json', auth='none', methods=['POST'], csrf=False)
    def product_category(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/product/category')
        if err:
            return err
        fields_to_read = kw.get('fields_to_read') or ['id', 'name']
        try:
            rows = env['product.category'].search_read(fields=fields_to_read)
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok(rows)

    @http.route('/api/v4/product/pricelist', type='json', auth='none', methods=['POST'], csrf=False)
    def product_pricelist(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/product/pricelist')
        if err:
            return err
        domain = ['|', ('company_id', '=', False), ('company_id', '=', env.user.company_id.id)]
        fields_to_read = kw.get('fields_to_read') or ['id', 'name']
        try:
            rows = env['product.pricelist'].search_read(domain, fields=fields_to_read)
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok(rows)

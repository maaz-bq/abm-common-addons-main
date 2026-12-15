# -*- coding: utf-8 -*-
"""Shared product search domains for Team v4 product endpoints."""


def product_active_domain(env, kw):
    """Domain for /api/v4/product/stock — active products, optional filters."""
    domain = [('active', '=', True)]
    category_id = kw.get('category_id')
    if category_id not in (None, False, ''):
        domain.append(('categ_id', '=', int(category_id)))
    product_name = kw.get('product_name')
    if product_name:
        if 'product_code' in env['product.product']._fields:
            domain.extend([
                '|',
                ('name', 'ilike', product_name),
                ('product_code', 'ilike', product_name),
            ])
        else:
            domain.append(('name', 'ilike', product_name))
    return domain


def product_catalog_domain(env, kw):
    """Domain for /api/v4/product_list — Team mobile catalog.

    When ``app_sell`` exists and at least one active product is flagged, keep
    the legacy v3 catalog filter. Otherwise return the same active pool as
    ``product/stock`` (AEL engineering often has no app_sell flags set).
    """
    domain = product_active_domain(env, kw)
    Product = env['product.product']
    if 'app_sell' not in Product._fields:
        return domain
    if kw.get('app_sell_only'):
        domain.append(('app_sell', '=', True))
        return domain
    if Product.search_count(domain + [('app_sell', '=', True)]):
        domain.append(('app_sell', '=', True))
    return domain

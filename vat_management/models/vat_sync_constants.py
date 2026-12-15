# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""Send order and upstream dependencies (Odoo sender plan §3–§4)."""

# CUSTOMERINFO: all top-level partner types except vendor (SUPPLIERINFO).
CUSTOMER_MOBILE_TYPES_EXCLUDE = ('vendor',)

# target key -> wizard target_model (vat.data.send.wizard)
SYNC_TARGET_ORDER = [
    'unit',
    'branch',
    'customer',
    'supplier',
    'product',
    'raw_material',
    'sale',
    'purchase',
    'opening_stock',
    'wastage',
    'credit_note',
]

SYNC_LAYERS = [
    ('layer1', ('unit', 'branch', 'customer', 'supplier')),
    ('layer2', ('product', 'raw_material')),
    ('layer3', ('sale', 'purchase', 'opening_stock', 'wastage')),
    ('layer4', ('credit_note',)),
]

# Sale/credit send: product lines tied to eligible done outgoing deliveries.
SALE_LINE_PICKING_PREFIX = 'sale_line_ids.move_ids.picking_id'
REVERSED_SALE_LINE_PICKING_PREFIX = (
    'move_id.reversed_entry_id.invoice_line_ids.sale_line_ids.move_ids.picking_id'
)


def sale_line_eligible_picking_domain(prefix=SALE_LINE_PICKING_PREFIX):
    """Domain leaves AND-ed on ``prefix`` (outgoing done + vat_api_eligible)."""
    return [
        (prefix + '.vat_api_eligible', '=', True),
        (prefix + '.state', '=', 'done'),
        (prefix + '.picking_type_id.code', '=', 'outgoing'),
    ]


def vat_finished_goods_product_domain(relation='product_id'):
    """Domain leaf: variant's template has a tag with ``vat_finished_goods``."""
    field = 'product_tmpl_id.product_tags_ids.vat_finished_goods'
    if relation:
        field = '%s.%s' % (relation, field)
    return (field, '=', True)


def credit_note_eligible_picking_domain():
    """(sale-line pickings eligible) OR (reversed invoice sale-line pickings eligible)."""
    direct = sale_line_eligible_picking_domain(SALE_LINE_PICKING_PREFIX)
    reversed_path = sale_line_eligible_picking_domain(REVERSED_SALE_LINE_PICKING_PREFIX)
    return ['|', '&', '&'] + direct + ['&', '&'] + reversed_path


# Hard upstream: dependent target -> tuple of master targets that must be SENT_OK
SYNC_UPSTREAM = {
    'product': ('unit',),
    'raw_material': ('unit',),
    'sale': ('branch', 'customer', 'product'),
    'purchase': ('branch', 'supplier', 'product'),
    'opening_stock': ('product', 'raw_material'),
    'wastage': ('product', 'raw_material'),
    'credit_note': ('sale', 'product'),
}

STATE_OPEN = ('pending', 'changed', 'waiting_dep')
STATE_SENDABLE = STATE_OPEN + ('held',)
# Terminal: excluded from drain, populate revive, and retest reset.
STATE_CANCEL = ('cancel',)

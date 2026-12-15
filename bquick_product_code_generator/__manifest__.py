{
    'name': 'Product Code Generator',
    'version': '1.0.0',
    'category': 'Product Management',
    'description': """
    """,
    'depends': [
        'product',
        'product_category_code',
        'product_lot_sequence',
        'purchase',
    ],
    'data': [
        'data/product_category_sequence.xml',
        'data/product_code_action.xml',
        'data/category_code_action.xml',
    ],
    'installable': True,
    'auto_install': False,
    'license': 'OEEL-1',
}

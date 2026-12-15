{
    "name": "Custom Base Extension",
    "summary": "Utilities Functions for Base Model for Odoo v13",
    "version": "1.0.0",
    'category': 'Extra Tools',
    "description": "Utilities Functions for Base Model for Odoo v13",
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    "depends": [
        'base', 'web'
    ],
    "data": [
        'view/ir_module_module.xml',
        'view/ir_rule.xml',
        'view/ir_ui_menu.xml',
        'view/ir_actions_server.xml',
        'view/action.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}

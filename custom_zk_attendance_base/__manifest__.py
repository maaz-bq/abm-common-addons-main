
{
    'name': "Custom ZK Attendance Base",
    'version': '1.0.0',
    'category': 'Technical Settings',
    'summary': """Custom ZK Attendance Base for Odoo v13""",
    'description': """Custom ZK Attendance Base for Odoo v13""",
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['web', 'base_setup'],
    'data': [
        'data/base_data.xml',
        'views/assets.xml',
        ],
    'pre_init_hook': 'pre_init_hook',
    'post_init_hook': 'post_init_hook',
    'uninstall_hook': 'uninstall_hook',
    'post_load': 'post_load',
    'installable': True,
    'application': True,
    'auto_install': False,

}

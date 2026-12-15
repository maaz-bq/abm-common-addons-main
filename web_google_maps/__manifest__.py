# -*- coding: utf-8 -*-
{
    'name': 'Web Google Maps',
    'version': '1.0.1',
    'category': 'Extra Tools',
    'summary': 'Web Google Maps Integration for Odoo v13',
    'description': """
        Web Google Map and google places autocomplete address form
        ==========================================================
        This module brings two features:
        1. Allows user to view all partners addresses on google maps.
        2. Enabled google places autocomplete address form into partner
        form view, provide autocomplete feature when typing address of partner
    """,
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'depends': ['base_setup', 'base_geolocalize',],
    'data': [
        'data/google_maps_libraries.xml',
        'views/google_places_template.xml',
        'views/res_partner.xml',
        'views/res_config_settings.xml'
    ],
    'images': ['static/description/images/thumbnails.png'],
    'qweb': ['static/src/xml/widget_places.xml'],
    'installable': True,
    'application': True,
    'auto_install': False,
    'uninstall_hook': 'uninstall_hook',
}

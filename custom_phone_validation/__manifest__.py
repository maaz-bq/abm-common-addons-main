# -*- coding: utf-8 -*-
{
    'name': 'Custom Phone Validation',
    'version': '1.0.0',
    'summary': 'Validate and format phone numbers for Odoo v13',
    'sequence': '20',
    'category': 'Hidden',
    'author': 'Ogroni Informatix Limited',
    'company': 'Ogroni Informatix Limited',
    'maintainer': 'Ogroni Informatix Limited',
    'website': 'https://ogroni.net/',
    'description': """
        Phone Numbers Validation
        ========================
        
        This module adds the feature of validation and formatting phone numbers
        according to a destination country.
        
        It also adds phone blacklist management through a specific model storing
        blacklisted phone numbers.
        
        It adds two mixins :
        
          * phone.validation.mixin: parsing / formatting helpers on records, to be
            used for example in number fields onchange;
          * mail.thread.phone: handle sanitation and blacklist of records numbers;
        """,
    'depends': ['phone_validation'],
    'data': [
    ],
    'auto_install': True,
}

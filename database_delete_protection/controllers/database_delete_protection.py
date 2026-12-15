from lxml import html
import odoo
from odoo import http
from odoo.tools.misc import file_open
# from odoo.addons.base.models.ir_qweb import render as qweb_render
from odoo.addons.web.controllers import main

import jinja2
import os

path = os.path.realpath(os.path.join(os.path.dirname(__file__), '..', 'static/src/public'))
loader = jinja2.FileSystemLoader(path)

env = jinja2.Environment(loader=loader, autoescape=True)

DBNAME_PATTERN = '^[a-zA-Z0-9][a-zA-Z0-9_.-]+$'
db_monodb = http.db_monodb


class Database(main.Database):
    def _render_template(self, **d):
        d.setdefault('manage',True)
        d['insecure'] = odoo.tools.config.verify_admin_password('admin')
        d['list_db'] = odoo.tools.config['list_db']
        d['langs'] = odoo.service.db.exp_list_lang()
        d['countries'] = odoo.service.db.exp_list_countries()
        d['pattern'] = DBNAME_PATTERN
        # databases list
        d['databases'] = []

        db_to_restrict_delete = odoo.tools.config.get('db_delete_restrict', False)

        if db_to_restrict_delete:
            databases_restrict_delete = db_to_restrict_delete.replace(" ", "")
            d['delete_restrict'] = databases_restrict_delete.split(',')

        try:
            d['databases'] = http.db_list()
            d['incompatible_databases'] = odoo.service.db.list_db_incompatible(d['databases'])
        except odoo.exceptions.AccessDenied:
            monodb = db_monodb()
            if monodb:
                d['databases'] = [monodb]
            
        return env.get_template("database_manager.qweb.html").render(d)

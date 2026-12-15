# -*- coding: utf-8 -*-
from odoo import api, models
from odoo.osv import expression
from odoo.tools.safe_eval import safe_eval

# Day Book action (account.action_move_journal_line), customized in day_book_view.xml.
_JOURNAL_ENTRIES_ACTION_XMLID = 'account.action_move_journal_line'
_OWN_GROUP_XMLID = 'custom_account_day_book.group_account_invoice_own'


class IrActionsActWindow(models.Model):
    _inherit = 'ir.actions.act_window'

    @api.model
    def _day_book_own_journal_entries_action_id(self):
        action = self.env.ref(_JOURNAL_ENTRIES_ACTION_XMLID, raise_if_not_found=False)
        return action.id if action else False

    def read(self, fields=None, load='_classic_read'):
        result = super(IrActionsActWindow, self).read(fields=fields, load=load)
        if not self.env.user.has_group(_OWN_GROUP_XMLID):
            return result
        action_id = self._day_book_own_journal_entries_action_id()
        if not action_id:
            return result
        # Concrete uid so the client domain needs no further eval of `uid`.
        own_domain = [('create_uid', '=', self.env.uid)]
        eval_ctx = {
            'uid': self.env.uid,
            'user': self.env.user,
        }
        for vals in result:
            if vals.get('id') != action_id:
                continue
            if fields and 'domain' not in fields:
                continue
            raw = vals.get('domain') or '[]'
            try:
                current = (
                    list(safe_eval(raw, eval_ctx))
                    if isinstance(raw, str) else list(raw or [])
                )
            except Exception:
                current = []
            vals['domain'] = str(expression.AND([current, own_domain]))
        return result

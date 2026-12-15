# -*- coding: utf-8 -*-
from odoo import SUPERUSER_ID, api, models, _
from odoo.exceptions import AccessError
from odoo.osv import expression


def _flagship_blocks_analytic(user):
    return (
        user.has_group('bq_flagship.group_flagship_user')
        and not user.has_group('analytic.group_analytic_accounting')
    )


def _flagship_shop_analytic_account_ids(env):
    shops = env.user.flagship_shop_ids
    return shops.mapped('analytic_account_id').ids


def _flagship_shop_analytic_group_ids(env):
    shops = env.user.flagship_shop_ids
    group_ids = shops.mapped('analytic_group_id').ids
    group_ids += shops.mapped('analytic_account_id.group_id').ids
    return list(set(group_ids))


def _flagship_raise_analytic_access():
    raise AccessError(_('Flagship users cannot access analytic data.'))


class AccountAnalyticAccount(models.Model):
    _inherit = 'account.analytic.account'

    @api.model
    def check_access_rights(self, operation, raise_exception=True):
        if self.env.uid != SUPERUSER_ID and _flagship_blocks_analytic(self.env.user):
            if operation == 'read':
                return super(AccountAnalyticAccount, self).check_access_rights(
                    operation, raise_exception=raise_exception,
                )
            if raise_exception:
                _flagship_raise_analytic_access()
            return False
        return super(AccountAnalyticAccount, self).check_access_rights(
            operation, raise_exception=raise_exception,
        )

    @api.model
    def search(self, args, offset=0, limit=None, order=None, count=False):
        if _flagship_blocks_analytic(self.env.user):
            allowed = _flagship_shop_analytic_account_ids(self.env) or [0]
            args = expression.AND([args or [], [('id', 'in', allowed)]])
        return super(AccountAnalyticAccount, self).search(
            args, offset=offset, limit=limit, order=order, count=count,
        )

    def read(self, fields=None, load='_classic_read'):
        if _flagship_blocks_analytic(self.env.user):
            allowed = set(_flagship_shop_analytic_account_ids(self.env))
            if set(self.ids) - allowed:
                _flagship_raise_analytic_access()
        return super(AccountAnalyticAccount, self).read(fields=fields, load=load)


class AccountAnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    @api.model
    def check_access_rights(self, operation, raise_exception=True):
        if self.env.uid != SUPERUSER_ID and _flagship_blocks_analytic(self.env.user):
            if raise_exception:
                _flagship_raise_analytic_access()
            return False
        return super(AccountAnalyticLine, self).check_access_rights(
            operation, raise_exception=raise_exception,
        )


class AccountAnalyticGroup(models.Model):
    _inherit = 'account.analytic.group'

    @api.model
    def check_access_rights(self, operation, raise_exception=True):
        if self.env.uid != SUPERUSER_ID and _flagship_blocks_analytic(self.env.user):
            if operation == 'read':
                return super(AccountAnalyticGroup, self).check_access_rights(
                    operation, raise_exception=raise_exception,
                )
            if raise_exception:
                _flagship_raise_analytic_access()
            return False
        return super(AccountAnalyticGroup, self).check_access_rights(
            operation, raise_exception=raise_exception,
        )

    @api.model
    def search(self, args, offset=0, limit=None, order=None, count=False):
        if _flagship_blocks_analytic(self.env.user):
            allowed = _flagship_shop_analytic_group_ids(self.env) or [0]
            args = expression.AND([args or [], [('id', 'in', allowed)]])
        return super(AccountAnalyticGroup, self).search(
            args, offset=offset, limit=limit, order=order, count=count,
        )

    def read(self, fields=None, load='_classic_read'):
        if _flagship_blocks_analytic(self.env.user):
            allowed = set(_flagship_shop_analytic_group_ids(self.env))
            if set(self.ids) - allowed:
                _flagship_raise_analytic_access()
        return super(AccountAnalyticGroup, self).read(fields=fields, load=load)


class AccountAnalyticTag(models.Model):
    _inherit = 'account.analytic.tag'

    @api.model
    def check_access_rights(self, operation, raise_exception=True):
        if self.env.uid != SUPERUSER_ID and _flagship_blocks_analytic(self.env.user):
            if raise_exception:
                _flagship_raise_analytic_access()
            return False
        return super(AccountAnalyticTag, self).check_access_rights(
            operation, raise_exception=raise_exception,
        )
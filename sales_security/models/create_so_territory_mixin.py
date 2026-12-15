from odoo.exceptions import AccessError


class CreateSoTerritoryMixin(object):
    """Plain Python mixin for Create SO territory helpers (not an Odoo model)."""

    def _user_is_create_so_officer(self):
        return (
            not self.env.su
            and self.env.user.has_group('sales_security.group_create_so')
        )

    def _territory_so_user_partner_domain(self):
        """Domain for partners visible to the current Create SO officer."""
        uid = self.env.user.id
        return [
            '|',
            ('sale_territory_id.so_employee_id.user_id', '=', uid),
            (
                'commercial_partner_id.sale_territory_id.so_employee_id.user_id',
                '=',
                uid,
            ),
        ]

    def _partner_in_create_so_territory(self, partner):
        if not partner:
            return False
        commercial = partner.commercial_partner_id
        territory = commercial.sale_territory_id
        so_user = territory.so_employee_id.user_id if territory else False
        return bool(so_user and so_user == self.env.user)

    def _check_create_so_partner_access(self, partners):
        if not self._user_is_create_so_officer():
            return
        for partner in partners:
            if not self._partner_in_create_so_territory(partner):
                raise AccessError(
                    'You can only work with customers in sales territories '
                    'where you are the assigned Sales Officer.'
                )

    def _check_create_so_territory_assignment(self, territory):
        if not self._user_is_create_so_officer():
            return
        if not territory:
            raise AccessError(
                'A sales territory is required for customers you manage.'
            )
        so_user = territory.so_employee_id.user_id
        if not so_user:
            raise AccessError(
                'The selected sales territory has no assigned Sales Officer.'
            )
        if so_user != self.env.user:
            raise AccessError(
                'You can only assign customers to your own sales territories.'
            )

# -*- coding: utf-8 -*-
import logging
import secrets
import string

from odoo import _, api, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.bquick_s2s_peer.models.s2s_http import user_error_text

from . import sync_reasons as reasons

_logger = logging.getLogger(__name__)

MAX_EMPLOYEES = 500

# Fields echoed on failed rows so HRMS can build the XLSX template.
_ECHO_KEYS = (
    'name',
    'id_card_no',
    'mobile_phone',
    'work_email',
    'device_user_id',
    'employee_type_id',
    'initial_employment_date',
    'work_location_name',
    'location_code',
)


class ZiEmployeeSyncReceiver(models.AbstractModel):
    _name = 'zi.employee.sync.receive'
    _description = 'ZI employee sync receive'

    @api.model
    def apply(self, employees):
        """Create missing employees. Update Job Location and Address when set.

        A new Employee ID also gets an Internal User (login = Employee ID) on
        the same home partner. Existing Employee IDs are not created again and
        do not get a user backfill. If the payload includes a Location Code
        that matches one Location No, that Job Location is written. If the
        payload includes a private address, that Address is written. Empty
        values on HRMS do not clear what is already on the ERP.

        Rows that cannot be created are not written at all. They are returned
        in ``failed`` with a human-readable reason. The payload is not logged.
        ``company_id`` from the caller is ignored.
        """
        if employees is None:
            employees = []
        if not isinstance(employees, list):
            raise UserError(_('Employee sync payload must be a list.'))
        if len(employees) > MAX_EMPLOYEES:
            raise UserError(_('Send at most %s employees per call.') % MAX_EMPLOYEES)

        rows = []
        cards = []
        codes = []
        for item in employees:
            if not isinstance(item, dict):
                continue
            rows.append(self._normalize_row(item))
            card = rows[-1]['id_card_no']
            if card:
                cards.append(card)
            code = rows[-1]['location_code']
            if code:
                codes.append(code)

        existing = {}
        Employee = self._sync_employees()
        if cards:
            found = Employee.with_context(active_test=False).search([
                ('id_card_no', 'in', cards),
            ])
            for employee in found:
                card = (employee.id_card_no or '').strip()
                if not card:
                    continue
                existing[card] = existing.get(card, Employee) | employee
        locations, ambiguous = self._locations_by_code(codes)
        company_id = self._company_id()
        created = 0
        updated = 0
        skipped = 0
        unmatched = 0
        failed = []
        seen = set()
        Partner = self._sync_partners()
        taken_emails = self._taken_emails()
        taken_mobiles = self._taken_mobiles()
        taken_partner_mobiles = self._taken_partner_mobiles()
        taken_logins = self._taken_logins()

        for row in rows:
            card = row['id_card_no']
            name = row['name']
            problems = []
            if not name:
                problems.append(reasons.REASON_NAME_REQUIRED)
            if not card:
                problems.append(reasons.REASON_ID_REQUIRED)
            if card and card in seen:
                skipped += 1
                continue
            if card:
                seen.add(card)
            if card and card in existing:
                outcome = self._update_existing(
                    existing[card], row, locations, ambiguous, company_id,
                )
                unmatched += outcome['unmatched']
                if outcome.get('failed'):
                    failed.append(outcome['failed'])
                if outcome['updated']:
                    updated += 1
                elif not outcome.get('failed'):
                    skipped += 1
                continue

            location_id = False
            code = row['location_code']
            if not code:
                problems.append(reasons.REASON_LOCATION_REQUIRED)
            else:
                location_id = locations.get(code)
                if not location_id or code in ambiguous:
                    unmatched += 1
                    problems.append(reasons.REASON_LOCATION_UNMATCHED)

            contact = row['mobile_phone']
            email = row['work_email']
            problems.extend(self._precheck_problems(
                contact, email, taken_mobiles, taken_partner_mobiles, taken_emails,
            ))
            if card and card in taken_logins:
                problems.append(reasons.REASON_LOGIN_DUPLICATE)

            if problems:
                failed.append(self._failed(row, self._format_problems(problems)))
                continue
            if not name or not card or not location_id:
                # Defensive: should already be in problems.
                continue

            mobile = contact
            partner_mobile = mobile if mobile not in taken_partner_mobiles else False
            active = row.get('active', True) is not False
            try:
                with self.env.cr.savepoint():
                    partner_vals = {
                        'name': name,
                        'company_id': company_id,
                        'type': 'contact',
                    }
                    if mobile:
                        partner_vals['mobile'] = mobile
                    if email:
                        partner_vals['email'] = email
                    partner_vals.update(self._partner_vals_from_address(
                        row.get('address') or {}, prefer_email=not email,
                    ))
                    partner = Partner.create(partner_vals)
                    user = self._create_related_user(
                        name=name,
                        login=card,
                        partner=partner,
                        company_id=company_id,
                        active=active,
                    )
                    vals = {
                        'name': name,
                        'id_card_no': card,
                        'company_id': company_id,
                        'address_home_id': partner.id,
                        'user_id': user.id,
                    }
                    if mobile and 'mobile_phone' in Employee._fields:
                        vals['mobile_phone'] = mobile
                    # Do not set contact_no (Mobile Personal) — optional on ERP.
                    if email:
                        vals['work_email'] = email
                    if 'work_location_id' in Employee._fields:
                        vals['work_location_id'] = location_id
                    if not active:
                        vals['active'] = False
                    self._apply_optional_vals(vals, row)
                    Employee.create(vals)
            except Exception as exc:
                _logger.warning(
                    'ZI employee sync failed a row (%s)',
                    exc.__class__.__name__,
                )
                failed.append(self._failed(row, self._format_problems(
                    self._reason_from_exception(exc),
                )))
                continue

            taken_logins.add(card)
            if email:
                taken_emails.add(email.lower())
            if mobile:
                taken_mobiles.add(mobile)
                taken_partner_mobiles.add(partner_mobile or mobile)
            created += 1

        return {
            'created': created,
            'updated': updated,
            'skipped': skipped,
            'unmatched_location': unmatched,
            'failed': failed,
        }

    @api.model
    def _update_existing(self, employees, row, locations, ambiguous, company_id):
        """Write Job Location and Address only when the payload has them.

        Does not create a second employee and does not clear blank HRMS values.
        """
        code = row.get('location_code') or ''
        location_id = False
        location_problem = None
        unmatched = 0
        if code:
            location_id = locations.get(code)
            if not location_id or code in ambiguous:
                unmatched = 1
                location_problem = reasons.REASON_LOCATION_UNMATCHED
                location_id = False

        address_vals = self._partner_vals_from_address(row.get('address') or {})
        changed = False
        Partner = self._sync_partners()
        try:
            with self.env.cr.savepoint():
                for employee in employees:
                    employee_vals = {}
                    if location_id and employee.work_location_id.id != location_id:
                        if 'work_location_id' in employee._fields:
                            employee_vals['work_location_id'] = location_id
                    if address_vals:
                        partner = employee.address_home_id
                        if partner and not self._partner_address_locked(partner):
                            partner_changes = self._partner_changes(partner, address_vals)
                            if partner_changes:
                                partner.with_context(
                                    mail_notrack=True,
                                    tracking_disable=True,
                                ).write(partner_changes)
                                changed = True
                        elif not partner or self._partner_changes(partner, address_vals):
                            create_vals = {
                                'name': employee.name or row.get('name') or row.get('id_card_no'),
                                'company_id': company_id,
                                'type': 'contact',
                            }
                            create_vals.update(address_vals)
                            partner = Partner.create(create_vals)
                            employee_vals['address_home_id'] = partner.id
                    if employee_vals:
                        employee.with_context(
                            mail_notrack=True,
                            tracking_disable=True,
                        ).write(employee_vals)
                        changed = True
        except Exception as exc:
            _logger.warning(
                'ZI employee sync failed an update (%s)',
                exc.__class__.__name__,
            )
            return {
                'updated': False,
                'unmatched': unmatched,
                'failed': self._failed(row, self._format_problems(
                    self._reason_from_exception(exc),
                )),
            }

        failed_row = None
        if location_problem:
            failed_row = self._failed(row, self._format_problems([location_problem]))
        return {
            'updated': changed,
            'unmatched': unmatched,
            'failed': failed_row,
        }

    @api.model
    def _sync_employees(self):
        """Employee writes must not read Provident Fund lines.

        Job Location changes are tracked, and that tracking reads
        ``hr.employee.pf``. The sync user is not a Payroll Administrator.
        """
        return self.env['hr.employee'].with_context(
            mail_notrack=True,
            tracking_disable=True,
        )

    @api.model
    def _sync_partners(self):
        return self.env['res.partner'].with_context(
            mail_notrack=True,
            tracking_disable=True,
        )

    @api.model
    def _taken_logins(self):
        """Logins already used by users (including archived)."""
        rows = self.env['res.users'].sudo().with_context(active_test=False).search_read(
            [('login', '!=', False)],
            ['login'],
        )
        taken = set()
        for row in rows:
            login = (row.get('login') or '').strip()
            if login:
                taken.add(login)
        return taken

    @api.model
    def _create_related_user(self, name, login, partner, company_id, active=True):
        """Create Internal User on the employee home partner (no second partner).

        Password is random and must pass the company password policy
        (``password_security`` when installed). HR sets a known password later.
        """
        group_user = self.env.ref('base.group_user')
        password = self._password_for_company(company_id)
        Users = self.env['res.users'].sudo().with_context(
            no_reset_password=True,
            mail_create_nolog=True,
            mail_notrack=True,
            tracking_disable=True,
        )
        return Users.create({
            'name': name,
            'login': login,
            'partner_id': partner.id,
            'company_id': company_id,
            'company_ids': [(6, 0, [company_id])],
            'groups_id': [(6, 0, [group_user.id])],
            'password': password,
            'active': active,
        })

    @api.model
    def _password_for_company(self, company_id):
        """Build a password that satisfies the company (and Odoo) policy."""
        company = self.env['res.company'].browse(company_id)
        length = max(int(getattr(company, 'password_length', 0) or 0), 0)
        try:
            minlength = int(self.env['ir.config_parameter'].sudo().get_param(
                'auth_password_policy.minlength', '0',
            ) or 0)
        except Exception:
            minlength = 0
        length = max(length, minlength, 12)

        lower_n = max(int(getattr(company, 'password_lower', 0) or 0), 0)
        upper_n = max(int(getattr(company, 'password_upper', 0) or 0), 0)
        numeric_n = max(int(getattr(company, 'password_numeric', 0) or 0), 0)
        special_n = max(int(getattr(company, 'password_special', 0) or 0), 0)
        # Always include one of each class so create works even when policy
        # counts are zero but Odoo/auth still expects a usable password.
        lower_n = max(lower_n, 1)
        upper_n = max(upper_n, 1)
        numeric_n = max(numeric_n, 1)
        special_n = max(special_n, 1)

        specials = '!@#$%^&*()-_=+[]{}'
        alphabet = string.ascii_letters + string.digits + specials
        # Extra length helps password_security zxcvbn estimate scores.
        target_len = max(length, 20)

        Users = self.env['res.users']
        for _attempt in range(25):
            chars = (
                [secrets.choice(string.ascii_lowercase) for _ in range(lower_n)]
                + [secrets.choice(string.ascii_uppercase) for _ in range(upper_n)]
                + [secrets.choice(string.digits) for _ in range(numeric_n)]
                + [secrets.choice(specials) for _ in range(special_n)]
            )
            while len(chars) < target_len:
                chars.append(secrets.choice(alphabet))
            for index in range(len(chars) - 1, 0, -1):
                swap = secrets.randbelow(index + 1)
                chars[index], chars[swap] = chars[swap], chars[index]
            password = ''.join(chars)
            checker = Users.new({
                'name': 'sync',
                'login': '__zi_sync_pw_check__',
                'company_id': company_id,
            })
            try:
                if hasattr(checker, '_check_password'):
                    checker._check_password(password)
                elif hasattr(checker, '_check_password_policy'):
                    checker._check_password_policy([password])
                return password
            except Exception:
                continue
        raise UserError(_(
            'Could not generate a password that meets the company policy.'
        ))

    @api.model
    def _partner_address_locked(self, partner):
        """Approved partners cannot be edited on the company ERP."""
        field = partner._fields.get('state')
        if not field or field.type != 'selection':
            return False
        selection = field.selection
        if callable(selection):
            selection = selection(partner)
        keys = set(item[0] for item in (selection or []) if item)
        if 'approved' not in keys:
            return False
        return partner.state == 'approved'

    @api.model
    def _partner_vals_from_address(self, address, prefer_email=True):
        """Partner fields from an HRMS private address. Empty keys are omitted."""
        if not isinstance(address, dict):
            return {}
        vals = {}
        for source, target in (
            ('street', 'street'),
            ('street2', 'street2'),
            ('city', 'city'),
            ('zip', 'zip'),
            ('phone', 'phone'),
        ):
            value = (address.get(source) or '').strip() if address.get(source) else ''
            if value:
                vals[target] = value
        email = (address.get('email') or '').strip() if address.get('email') else ''
        if prefer_email and self._usable_email(email):
            vals['email'] = email
        country_id = self._country_id(address.get('country_code'))
        if country_id:
            vals['country_id'] = country_id
        state_id = self._state_id(address.get('state_name'), country_id)
        if state_id:
            vals['state_id'] = state_id
        return vals

    @api.model
    def _partner_changes(self, partner, vals):
        changes = {}
        for key, value in vals.items():
            current = partner[key]
            if key in ('country_id', 'state_id'):
                current_val = current.id if current else False
            else:
                current_val = current or ''
            if current_val != value:
                changes[key] = value
        return changes

    @api.model
    def _country_id(self, code):
        code = (code or '').strip() if code else ''
        if not code:
            return False
        country = self.env['res.country'].search([('code', '=', code)], limit=1)
        return country.id

    @api.model
    def _state_id(self, name, country_id):
        name = (name or '').strip() if name else ''
        if not name:
            return False
        domain = [('name', '=', name)]
        if country_id:
            domain.append(('country_id', '=', country_id))
        state = self.env['res.country.state'].search(domain, limit=1)
        return state.id

    @api.model
    def _normalize_mobile(self, value):
        """A 10-digit number that starts with 1 gets a leading 0.

        1712345678 becomes 01712345678. Blank and every other value stay as-is.
        """
        mobile = ''.join(str(value or '').split())
        if len(mobile) == 10 and mobile.startswith('1') and mobile.isdigit():
            return '0' + mobile
        return mobile

    @api.model
    def _normalize_row(self, item):
        def text(key):
            return (item.get(key) or '').strip() if item.get(key) is not None else ''

        date_val = item.get('initial_employment_date')
        if date_val and not isinstance(date_val, str):
            date_val = str(date_val)
        else:
            date_val = (date_val or '').strip()
        mobile = self._normalize_mobile(text('mobile_phone') or text('contact_no'))
        if not self._usable_mobile(mobile):
            mobile = ''
        email = text('work_email')
        if not self._usable_email(email):
            email = ''
        return {
            'name': text('name'),
            'id_card_no': text('id_card_no'),
            # HRMS sends contact_no as mobile_phone. Older payloads used contact_no.
            # A number or address that cannot be stored is left blank so the
            # employee is still created. The row fails only when create fails.
            'mobile_phone': mobile,
            'work_email': email,
            'device_user_id': text('device_user_id'),
            'employee_type_id': text('employee_type_id'),
            'initial_employment_date': date_val,
            'work_location_name': text('work_location_name'),
            'location_code': text('location_code'),
            'active': item.get('active', True) is not False,
            'address': self._normalize_address(item.get('address')),
        }

    @api.model
    def _normalize_address(self, raw):
        if not isinstance(raw, dict):
            return {}
        address = {}
        for key in (
            'street', 'street2', 'city', 'zip', 'state_name', 'country_code',
            'phone', 'email',
        ):
            value = raw.get(key)
            if value is None:
                continue
            text = str(value).strip()
            if text:
                address[key] = text
        return address

    @api.model
    def _failed(self, row, reason):
        out = {key: row.get(key) or '' for key in _ECHO_KEYS}
        out['reason'] = reason
        return out

    @api.model
    def _format_problems(self, problems):
        """Number every Reason, including a row that has only one."""
        items = []
        for problem in problems or []:
            text = ' '.join(str(problem or '').split())
            if text:
                items.append(text)
        if not items:
            return ''
        return '\n'.join(
            '%s. %s' % (index, problem)
            for index, problem in enumerate(items, start=1)
        )

    @api.model
    def _precheck_problems(self, contact, email, taken_mobiles, taken_partner_mobiles, taken_emails):
        problems = []
        if contact and not self._usable_mobile(contact):
            problems.append(reasons.REASON_MOBILE_FORMAT)
        elif contact and (
            contact in taken_mobiles or contact in taken_partner_mobiles
        ):
            problems.append(reasons.REASON_MOBILE_DUPLICATE)
        if email:
            if not self._usable_email(email):
                problems.append(reasons.REASON_EMAIL_FORMAT)
            elif email.lower() in taken_emails:
                problems.append(reasons.REASON_EMAIL_DUPLICATE)
        return problems

    @api.model
    def _apply_optional_vals(self, vals, row):
        Employee = self.env['hr.employee']
        device = row.get('device_user_id') or ''
        if device and 'device_user_id' in Employee._fields:
            vals['device_user_id'] = device
        join_date = row.get('initial_employment_date') or ''
        if join_date and 'initial_employment_date' in Employee._fields:
            vals['initial_employment_date'] = join_date
        type_name = row.get('employee_type_id') or ''
        if type_name and 'employee_type_id' in Employee._fields:
            emp_type = self.env['hr.employee.type'].search([('name', '=', type_name)], limit=1)
            if emp_type:
                vals['employee_type_id'] = emp_type.id

    @api.model
    def _reason_from_exception(self, exc):
        """The company ERP's own message, not a generic checklist.

        Newlines are separate reasons. One message stays one reason.
        """
        name = getattr(exc, 'name', None)
        if isinstance(name, str) and name.strip():
            raw = name
        else:
            args = getattr(exc, 'args', None) or ()
            if args and isinstance(args[0], str) and args[0].strip():
                raw = args[0]
            else:
                raw = user_error_text(exc) or ''
        pieces = []
        for line in raw.replace('\r', '\n').split('\n'):
            text = ' '.join(line.split())
            if text:
                pieces.append(text)
        if pieces:
            return pieces
        return [exc.__class__.__name__]

    @api.model
    def _usable_mobile(self, value):
        """Work Mobile must start with 01 and be 11 digits."""
        mobile = (value or '').strip()
        if mobile.startswith('01') and len(mobile) == 11 and mobile.isdigit():
            return mobile
        return False

    @api.model
    def _usable_email(self, value):
        email = (value or '').strip()
        if '@' in email and '.' in email.split('@')[-1]:
            return email
        return False

    @api.model
    def _taken_emails(self):
        if 'work_email' not in self.env['hr.employee']._fields:
            return set()
        rows = self.env['hr.employee'].with_context(active_test=False).search_read(
            [('work_email', '!=', False)],
            ['work_email'],
        )
        taken = set()
        for row in rows:
            email = (row.get('work_email') or '').strip().lower()
            if email:
                taken.add(email)
        return taken

    @api.model
    def _taken_mobiles(self):
        """Numbers already used as Work Mobile (personal mobile is not synced)."""
        Employee = self.env['hr.employee']
        taken = set()
        if 'mobile_phone' not in Employee._fields:
            return taken
        rows = Employee.with_context(active_test=False).search_read(
            [('mobile_phone', '!=', False)],
            ['mobile_phone'],
        )
        for row in rows:
            mobile = (row.get('mobile_phone') or '').strip()
            if mobile:
                taken.add(mobile)
        return taken

    @api.model
    def _company_id(self):
        companies = self.env['res.company'].search([], limit=2)
        if len(companies) == 1:
            return companies.id
        return self.env.company.id

    @api.model
    def _locations_by_code(self, codes):
        if not codes:
            return {}, set()
        rows = self.env['stock.location'].search([
            ('store_no', 'in', list(set(codes))),
        ])
        found = {}
        ambiguous = set()
        for location in rows:
            code = (location.store_no or '').strip()
            if not code:
                continue
            if code in found or code in ambiguous:
                ambiguous.add(code)
                found.pop(code, None)
            else:
                found[code] = location.id
        return found, ambiguous

    @api.model
    def _taken_partner_mobiles(self):
        if 'mobile' not in self.env['res.partner']._fields:
            return set()
        rows = self.env['res.partner'].with_context(active_test=False).search_read(
            [('mobile', '!=', False)],
            ['mobile'],
        )
        taken = set()
        for row in rows:
            mobile = (row.get('mobile') or '').strip()
            if mobile:
                taken.add(mobile)
        return taken

    @api.model
    def grant_technical_user(self):
        """Let the bridge user create employees and their home address."""
        user = self.env.ref('bquick_s2s_peer.user_s2s_peer', raise_if_not_found=False)
        if not user:
            return
        xmlids = (
            'hr.group_hr_user',
            'base.group_partner_manager',
            'stock.group_stock_user',
        )
        groups = self.env['res.groups']
        for xmlid in xmlids:
            group = self.env.ref(xmlid, raise_if_not_found=False)
            if group:
                groups |= group
        missing = groups - user.groups_id
        if missing:
            user.write({'groups_id': [(4, group.id) for group in missing]})

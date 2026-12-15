# -*- coding: utf-8 -*-
import logging
from datetime import datetime

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_is_zero, float_round

_logger = logging.getLogger(__name__)

LAYOUT_ACCRUAL = 'accrual'
LINE_MODE_ACCRUAL_CONSOLIDATED = 'accrual_consolidated'
DEFAULT_JOURNAL = 'JRV'
REVENUE_STAMP = '11221000-004'
COMPANY_LINE_EMPLOYEE_SEQUENCE = 999999999


def normalize_account_code(value):
    code = (value or '').strip()
    if not code:
        return ''
    return code.replace('.', '-')


class ZiSalaryJournalReceive(models.AbstractModel):
    _name = 'zi.salary.journal.receive'
    _description = 'ZI salary journal receive'

    @api.model
    def _sort_payload_employees(self, employees):
        """Preserve HRMS employee_sequence in voucher line order."""
        if not isinstance(employees, list):
            return []
        def sort_key(item):
            if not isinstance(item, dict):
                return (COMPANY_LINE_EMPLOYEE_SEQUENCE, '')
            try:
                seq = int(item.get('employee_sequence', 0) or 0)
            except (TypeError, ValueError):
                seq = 0
            return (seq, item.get('id_card_no') or '')
        return sorted(employees, key=sort_key)

    @api.model
    def apply(self, payload):
        """Create one draft voucher for one slice, or return already_exists."""
        if not isinstance(payload, dict):
            raise UserError(_('Salary journal payload must be a JSON object.'))
        line_mode = (payload.get('line_mode') or '').strip().lower()
        debits = payload.get('debits')
        if line_mode == LINE_MODE_ACCRUAL_CONSOLIDATED:
            if isinstance(debits, list) and debits:
                return self._apply_consolidated_accrual(payload)
            raise UserError(_(
                'Consolidated accrual requires a non-empty debits list.'
            ))
        layout = (payload.get('layout') or LAYOUT_ACCRUAL).strip().lower()
        if not line_mode:
            line_mode = {
                'accrual': 'accrual',
                'tds': 'employee_both',
                'pf_employee': 'employee_both',
                'pf_company': 'pf_company',
                'loan': 'employee_both',
                'advance': 'employee_both',
                'bnet': 'bnet',
                'cnet': 'cnet',
            }.get(layout, '')
        if line_mode not in (
            'accrual', 'employee_both', 'pf_company', 'bnet', 'cnet',
        ):
            raise UserError(_('Unsupported salary journal layout: %s') % layout)

        key = (payload.get('idempotency_key') or '').strip()
        if not key:
            raise UserError(_('idempotency_key is required.'))
        if len(key) > 300:
            raise UserError(_('idempotency_key is too long.'))

        existing = self.env['account.move'].search([('ref', '=', key)], limit=1)
        if existing:
            return {
                'outcome': 'already_exists',
                'move_name': self._assign_draft_number(existing),
                'move_id': existing.id,
            }

        employees = self._sort_payload_employees(payload.get('employees'))
        if not employees:
            raise UserError(_('employees must be a non-empty list.'))

        debit_code = normalize_account_code(payload.get('debit_account_code'))
        credit_code = normalize_account_code(payload.get('credit_account_code'))
        if not debit_code:
            raise UserError(_('debit_account_code is required.'))
        if line_mode != 'cnet' and not credit_code:
            raise UserError(_('credit_account_code is required.'))

        debit_account = self._resolve_account(debit_code)
        credit_account = self._resolve_account(credit_code) if credit_code else False
        journal = self._resolve_journal(payload.get('journal_code') or DEFAULT_JOURNAL)
        company = self.env.company
        company_partner = company.partner_id
        if not company_partner:
            raise UserError(_(
                'The company on WBL has no contact. '
                'Ask the person who looks after WBL to set the company contact, then send again.'
            ))

        date_val = self._parse_date(payload.get('date'))
        narration = (payload.get('narration') or '').strip() or key
        set_expense_location = bool(payload.get('set_expense_location'))
        expense_location_id = False
        if set_expense_location:
            loc_code = (payload.get('expense_location_code') or '').strip()
            if not loc_code:
                raise UserError(_(
                    'expense_location_code is required when set_expense_location is true.'
                ))
            expense_location_id = self._resolve_location(loc_code)

        resolved = []
        problems = []
        for item in employees:
            if not isinstance(item, dict):
                problems.append('Invalid employee row (not an object).')
                continue
            card = (item.get('id_card_no') or '').strip()
            amount = item.get('amount')
            label = (item.get('label') or '').strip() or narration
            if not card:
                problems.append('Employee ID is required on every line.')
                continue
            try:
                amount = float(amount)
            except (TypeError, ValueError):
                problems.append('Invalid amount for Employee ID %s.' % card)
                continue
            if float_is_zero(amount, precision_digits=2):
                continue
            employee, missing = self._lookup_employee(card)
            if missing:
                problems.append((card, missing))
                continue
            resolved.append({
                'employee': employee,
                'amount': float_round(amount, precision_digits=2),
                'label': label,
                'cash_account_code': normalize_account_code(
                    item.get('cash_account_code') or ''
                ),
            })

        if problems:
            raise UserError(self._format_problems(problems))
        if not resolved:
            raise UserError(_('No employees with a non-zero amount in this slice.'))

        total = float_round(
            sum(row['amount'] for row in resolved),
            precision_digits=2,
        )
        MoveLine = self.env['account.move.line']
        has_line_location = 'location_id' in MoveLine._fields

        line_vals = []

        def line_base(**extra):
            vals = {
                'journal_id': journal.id,
                'date': date_val,
            }
            vals.update(extra)
            return vals

        reverse = bool(payload.get('reverse'))
        if line_mode == 'employee_both':
            for row in resolved:
                partner = row['employee'].address_home_id.id
                # Reverse: same accounts/partners, amounts on the other side.
                left_debit = 0.0 if reverse else row['amount']
                left_credit = row['amount'] if reverse else 0.0
                right_debit = row['amount'] if reverse else 0.0
                right_credit = 0.0 if reverse else row['amount']
                line_vals.append(line_base(
                    name=row['label'],
                    account_id=debit_account.id,
                    partner_id=partner,
                    debit=left_debit,
                    credit=left_credit,
                ))
                line_vals.append(line_base(
                    name=row['label'],
                    account_id=credit_account.id,
                    partner_id=partner,
                    debit=right_debit,
                    credit=right_credit,
                ))
        elif line_mode == 'pf_company':
            company_debit = 0.0 if reverse else total
            company_credit = total if reverse else 0.0
            line_vals.append(line_base(
                name=narration,
                account_id=debit_account.id,
                partner_id=company_partner.id,
                debit=company_debit,
                credit=company_credit,
            ))
            for row in resolved:
                emp_debit = row['amount'] if reverse else 0.0
                emp_credit = 0.0 if reverse else row['amount']
                line_vals.append(line_base(
                    name=row['label'],
                    account_id=credit_account.id,
                    partner_id=row['employee'].address_home_id.id,
                    debit=emp_debit,
                    credit=emp_credit,
                ))
        elif line_mode == 'bnet':
            for row in resolved:
                credit_loc = False
                if has_line_location and row['employee'].work_location_id:
                    credit_loc = row['employee'].work_location_id.id
                emp_line = line_base(
                    name=row['label'],
                    account_id=debit_account.id,
                    partner_id=row['employee'].address_home_id.id,
                    debit=row['amount'],
                    credit=0.0,
                )
                if credit_loc:
                    emp_line['location_id'] = credit_loc
                line_vals.append(emp_line)
            line_vals.append(line_base(
                name=narration,
                account_id=credit_account.id,
                partner_id=company_partner.id,
                debit=0.0,
                credit=total,
            ))
        elif line_mode == 'cnet':
            cash_code = normalize_account_code(
                payload.get('cash_account_code') or credit_code
            )
            stamp_code = normalize_account_code(
                payload.get('stamp_account_code') or REVENUE_STAMP
            )
            try:
                stamp_total = float(payload.get('stamp_total') or 0.0)
            except (TypeError, ValueError):
                stamp_total = 0.0
            stamp_total = float_round(stamp_total, precision_digits=2)
            per_employee_cash = any(row['cash_account_code'] for row in resolved)
            if per_employee_cash and not float_is_zero(stamp_total, precision_digits=2):
                raise UserError(_(
                    'A cash voucher that pays from several cash accounts cannot '
                    'carry a revenue stamp line. Send the stamp on its own voucher.'
                ))
            cash_accounts = {}

            def cash_account_for(row):
                code = row['cash_account_code'] or cash_code
                if not code:
                    raise UserError(_('cash_account_code is required for Cash net.'))
                if code not in cash_accounts:
                    cash_accounts[code] = self._resolve_account(code)
                return code, cash_accounts[code]

            if payload.get('cash_by_employee'):
                for row in resolved:
                    partner = row['employee'].address_home_id.id
                    line_vals.append(line_base(
                        name=row['label'],
                        account_id=debit_account.id,
                        partner_id=partner,
                        debit=row['amount'],
                        credit=0.0,
                    ))
                    line_vals.append(line_base(
                        name=row['label'],
                        account_id=cash_account_for(row)[1].id,
                        partner_id=partner,
                        debit=0.0,
                        credit=row['amount'],
                    ))
            else:
                for row in resolved:
                    line_vals.append(line_base(
                        name=row['label'],
                        account_id=debit_account.id,
                        partner_id=row['employee'].address_home_id.id,
                        debit=row['amount'],
                        credit=0.0,
                    ))
            if not payload.get('cash_by_employee') and per_employee_cash:
                cash_credits = {}
                for row in resolved:
                    code, account = cash_account_for(row)
                    if code not in cash_credits:
                        cash_credits[code] = [account, 0.0]
                    cash_credits[code][1] += row['amount']
                for account, amount in cash_credits.values():
                    line_vals.append(line_base(
                        name=narration,
                        account_id=account.id,
                        partner_id=company_partner.id,
                        debit=0.0,
                        credit=float_round(amount, precision_digits=2),
                    ))
            elif not payload.get('cash_by_employee'):
                cash_credit = total
                if payload.get('stamp_in_amounts'):
                    cash_credit = float_round(total - stamp_total, precision_digits=2)
                line_vals.append(line_base(
                    name=narration,
                    account_id=self._resolve_account(cash_code).id,
                    partner_id=company_partner.id,
                    debit=0.0,
                    credit=cash_credit,
                ))
            if not float_is_zero(stamp_total, precision_digits=2):
                stamp_account = self._resolve_account(stamp_code)
                line_vals.append(line_base(
                    name='Revenue stamp',
                    account_id=stamp_account.id,
                    partner_id=company_partner.id,
                    debit=0.0,
                    credit=stamp_total,
                ))
        else:
            # accrual
            debit_line = line_base(
                name=narration,
                account_id=debit_account.id,
                partner_id=company_partner.id,
                debit=total,
                credit=0.0,
            )
            if expense_location_id and has_line_location:
                debit_line['location_id'] = expense_location_id
            line_vals.append(debit_line)
            for row in resolved:
                credit_line = line_base(
                    name=row['label'],
                    account_id=credit_account.id,
                    partner_id=row['employee'].address_home_id.id,
                    debit=0.0,
                    credit=row['amount'],
                )
                if has_line_location and row['employee'].work_location_id:
                    credit_line['location_id'] = row['employee'].work_location_id.id
                line_vals.append(credit_line)

        move = self.env['account.move'].create(
            self._salary_move_vals(company, journal, date_val, narration, key, line_vals),
        )
        return {
            'outcome': 'created',
            'move_name': self._assign_draft_number(move),
            'move_id': move.id,
        }

    @api.model
    def _apply_consolidated_accrual(self, payload):
        """GDL-style accrual: N expense debits + employee credits on one move."""
        key = (payload.get('idempotency_key') or '').strip()
        if not key:
            raise UserError(_('idempotency_key is required.'))
        if len(key) > 300:
            raise UserError(_('idempotency_key is too long.'))

        existing = self.env['account.move'].search([('ref', '=', key)], limit=1)
        if existing:
            return {
                'outcome': 'already_exists',
                'move_name': self._assign_draft_number(existing),
                'move_id': existing.id,
            }

        debits = payload.get('debits') or []
        if not isinstance(debits, list) or not debits:
            raise UserError(_('debits must be a non-empty list for consolidated accrual.'))
        grouped = any(
            (isinstance(row, dict) and row.get('employees'))
            for row in debits
        )

        credit_code = normalize_account_code(payload.get('credit_account_code'))
        if not credit_code:
            raise UserError(_('credit_account_code is required.'))

        credit_account = self._resolve_account(credit_code)
        journal = self._resolve_journal(payload.get('journal_code') or DEFAULT_JOURNAL)
        company = self.env.company
        company_partner = company.partner_id
        if not company_partner:
            raise UserError(_(
                'The company on WBL has no contact. '
                'Ask the person who looks after WBL to set the company contact, then send again.'
            ))

        date_val = self._parse_date(payload.get('date'))
        narration = (payload.get('narration') or '').strip() or key

        def resolve_employee_rows(employee_rows):
            resolved_rows = []
            problems = []
            for item in self._sort_payload_employees(employee_rows):
                if not isinstance(item, dict):
                    problems.append('Invalid employee row (not an object).')
                    continue
                card = (item.get('id_card_no') or '').strip()
                amount = item.get('amount')
                label = (item.get('label') or '').strip() or narration
                if not card:
                    problems.append('Employee ID is required on every line.')
                    continue
                try:
                    amount = float(amount)
                except (TypeError, ValueError):
                    problems.append('Invalid amount for Employee ID %s.' % card)
                    continue
                if float_is_zero(amount, precision_digits=2):
                    continue
                employee, missing = self._lookup_employee(card)
                if missing:
                    problems.append((card, missing))
                    continue
                resolved_rows.append({
                    'employee': employee,
                    'amount': float_round(amount, precision_digits=2),
                    'label': label,
                })
            return resolved_rows, problems

        resolved_by_debit = []
        all_resolved = []
        if grouped:
            for debit in debits:
                rows, problems = resolve_employee_rows(debit.get('employees') or [])
                if problems:
                    raise UserError(self._format_problems(problems))
                resolved_by_debit.append((debit, rows))
                all_resolved.extend(rows)
        else:
            employees = self._sort_payload_employees(payload.get('employees'))
            if not employees:
                raise UserError(_('employees must be a non-empty list.'))
            all_resolved, problems = resolve_employee_rows(employees)
            if problems:
                raise UserError(self._format_problems(problems))

        if not all_resolved:
            raise UserError(_('No employees with a non-zero amount in this slice.'))

        debit_total = float_round(
            sum(float(row.get('amount') or 0.0) for row in debits),
            precision_digits=2,
        )
        credit_total = float_round(
            sum(row['amount'] for row in all_resolved),
            precision_digits=2,
        )
        if float_is_zero(debit_total, precision_digits=2):
            raise UserError(_('Consolidated accrual has no debit amounts.'))
        if not float_is_zero(debit_total - credit_total, precision_digits=2):
            raise UserError(_(
                'Consolidated accrual is not balanced (debits=%s, credits=%s).'
            ) % (debit_total, credit_total))

        MoveLine = self.env['account.move.line']
        has_line_location = 'location_id' in MoveLine._fields
        line_vals = []

        def line_base(**extra):
            vals = {
                'journal_id': journal.id,
                'date': date_val,
            }
            vals.update(extra)
            return vals

        if grouped:
            for debit, resolved in resolved_by_debit:
                debit_code = normalize_account_code(debit.get('debit_account_code'))
                if not debit_code:
                    raise UserError(_('Each debit row needs debit_account_code.'))
                amount = float_round(float(debit.get('amount') or 0.0), precision_digits=2)
                if float_is_zero(amount, precision_digits=2):
                    continue
                debit_account = self._resolve_account(debit_code)
                label = (debit.get('narration') or '').strip() or narration
                debit_line = line_base(
                    name=label,
                    account_id=debit_account.id,
                    partner_id=company_partner.id,
                    debit=amount,
                    credit=0.0,
                )
                if debit.get('set_expense_location') and has_line_location:
                    loc_code = (debit.get('expense_location_code') or '').strip()
                    if not loc_code:
                        raise UserError(_(
                            'expense_location_code is required on a debit row when '
                            'set_expense_location is true.'
                        ))
                    debit_line['location_id'] = self._resolve_location(loc_code)
                line_vals.append(debit_line)
                for row in resolved:
                    credit_line = line_base(
                        name=row['label'],
                        account_id=credit_account.id,
                        partner_id=row['employee'].address_home_id.id,
                        debit=0.0,
                        credit=row['amount'],
                    )
                    if has_line_location and row['employee'].work_location_id:
                        credit_line['location_id'] = row['employee'].work_location_id.id
                    line_vals.append(credit_line)
        else:
            for debit in debits:
                debit_code = normalize_account_code(debit.get('debit_account_code'))
                if not debit_code:
                    raise UserError(_('Each debit row needs debit_account_code.'))
                amount = float_round(float(debit.get('amount') or 0.0), precision_digits=2)
                if float_is_zero(amount, precision_digits=2):
                    continue
                debit_account = self._resolve_account(debit_code)
                label = (debit.get('narration') or '').strip() or narration
                debit_line = line_base(
                    name=label,
                    account_id=debit_account.id,
                    partner_id=company_partner.id,
                    debit=amount,
                    credit=0.0,
                )
                if debit.get('set_expense_location') and has_line_location:
                    loc_code = (debit.get('expense_location_code') or '').strip()
                    if not loc_code:
                        raise UserError(_(
                            'expense_location_code is required on a debit row when '
                            'set_expense_location is true.'
                        ))
                    debit_line['location_id'] = self._resolve_location(loc_code)
                line_vals.append(debit_line)

            for row in all_resolved:
                credit_line = line_base(
                    name=row['label'],
                    account_id=credit_account.id,
                    partner_id=row['employee'].address_home_id.id,
                    debit=0.0,
                    credit=row['amount'],
                )
                if has_line_location and row['employee'].work_location_id:
                    credit_line['location_id'] = row['employee'].work_location_id.id
                line_vals.append(credit_line)

        move = self.env['account.move'].create(
            self._salary_move_vals(company, journal, date_val, narration, key, line_vals),
        )
        return {
            'outcome': 'created',
            'move_name': self._assign_draft_number(move),
            'move_id': move.id,
        }

    @api.model
    def _salary_move_vals(self, company, journal, date_val, narration, key, line_vals):
        """Header partner = company contact (GDL, AEL, WBL, …)."""
        move_vals = {
            'ref': key,
            'journal_id': journal.id,
            'date': date_val,
            'narration': narration,
            'partner_id': company.partner_id.id,
            'line_ids': [(0, 0, vals) for vals in line_vals],
        }
        Move = self.env['account.move']
        if 'type' in Move._fields:
            move_vals['type'] = 'entry'
        if 'company_id' in Move._fields:
            move_vals['company_id'] = company.id
        return move_vals

    @api.model
    def _assign_draft_number(self, move):
        """Give a draft salary voucher its journal number without posting it.

        Odoo normally leaves ``name`` as ``/`` until post. Later posting
        keeps this number because it only draws a sequence when name is ``/``.
        """
        move.ensure_one()
        if move.name and move.name != '/':
            return move.name
        if move.state != 'draft':
            return move.name or move.ref
        sequence = False
        if hasattr(move, '_get_sequence'):
            sequence = move._get_sequence()
        if not sequence and move.journal_id:
            sequence = move.journal_id.sequence_id
        if not sequence:
            return move.ref or move.name
        number = sequence.sudo().with_context(ir_sequence_date=move.date).next_by_id()
        move.with_context(mail_notrack=True, tracking_disable=True).write({'name': number})
        return number

    @api.model
    def assign_draft_numbers(self):
        """Number salary drafts that were created before this behaviour."""
        moves = self.env['account.move'].search([
            ('state', '=', 'draft'),
            ('name', '=', '/'),
            ('ref', '!=', False),
        ])
        pending = moves.filtered(
            lambda move: any(
                token in (move.ref or '')
                for token in ('|run:', '|slip:', '|adhoc')
            )
        )
        ordered = pending.sorted(key=lambda move: (move.date, move.ref or '', move.id))
        for move in ordered:
            self._assign_draft_number(move)
        return True

    @api.model
    def _parse_date(self, value):
        if not value:
            return fields.Date.context_today(self)
        if hasattr(value, 'strftime'):
            return value
        text = str(value).strip()
        for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%d-%m-%Y'):
            try:
                return datetime.strptime(text[:10], fmt).date()
            except ValueError:
                continue
        raise UserError(_('Invalid date: %s') % value)

    @api.model
    def _resolve_account(self, code):
        Account = self.env['account.account']
        account = Account.search([('code', '=', code)], limit=1)
        if not account:
            dotted = code.replace('-', '.')
            account = Account.search([('code', 'in', [code, dotted])], limit=1)
        if not account:
            raise UserError(_(
                'Unknown account code on company ERP: %s. '
                'On HRMS open Payroll → Configuration → Salary Journal and '
                'choose a code that exists on WBL under Accounting → '
                'Configuration → Chart of Accounts.'
            ) % code)
        return account

    @api.model
    def _resolve_journal(self, code):
        code = (code or DEFAULT_JOURNAL).strip()
        journal = self.env['account.journal'].search([('code', '=', code)], limit=1)
        if not journal:
            raise UserError(_(
                'Unknown journal code on company ERP: %s. '
                'On WBL open Accounting → Configuration → Journals and confirm '
                'this journal exists, then send again.'
            ) % code)
        return journal

    @api.model
    def _resolve_location(self, store_no):
        Location = self.env['stock.location']
        locations = Location.search([('store_no', '=', store_no)])
        if not locations:
            raise UserError(_(
                'There is no location with Location No %s. '
                'On WBL open Inventory → Locations and set Location No %s '
                'on exactly one location, then send again.'
            ) % (store_no, store_no))
        if len(locations) != 1:
            raise UserError(_(
                'Location No %s is on %s locations. '
                'On WBL open Inventory → Locations and leave this Location No '
                'on exactly one location, then send again.'
            ) % (store_no, len(locations)))
        return locations.id

    @api.model
    def _lookup_employee(self, id_card_no):
        Employee = self.env['hr.employee'].with_context(active_test=False)
        employees = Employee.search([('id_card_no', '=', id_card_no)])
        active = employees.filtered(lambda emp: emp.active)
        pool = active or employees
        with_address = pool.filtered(lambda emp: self._usable_private_partner(emp))
        employee = with_address[:1] or pool[:1]
        if not employee:
            return Employee.browse(), ['employee']
        missing = []
        if not employee.company_id:
            missing.append('company_id')
        if not employee.work_location_id:
            missing.append('work_location_id')
        if not self._usable_private_partner(employee):
            missing.append('partner')
        return employee, missing

    @api.model
    def _usable_private_partner(self, employee):
        """Private address that can be the partner on a journal line.

        A missing address, a deleted contact, or the shared placeholder
        named N/a is not a partner. One such employee rejects the slice.
        """
        partner = employee.address_home_id
        if not partner or not partner.exists():
            return self.env['res.partner']
        name = (partner.name or '').strip().lower().replace(' ', '')
        if not name or name in ('n/a', 'na', 'n.a', 'n.a.'):
            return self.env['res.partner']
        return partner

    @api.model
    def _format_problems(self, problems):
        """One sentence a payroll user can act on from the WBL employee form."""
        labels = {
            'work_location_id': 'Job Location',
            'company_id': 'Company',
            'partner': 'Private Address',
        }
        groups = {}
        not_found = []
        notes = []
        for item in problems:
            if isinstance(item, tuple):
                card, missing = item
                if missing == ['employee']:
                    not_found.append(card)
                    continue
                names = tuple(labels.get(key, key) for key in missing)
                groups.setdefault(names, []).append(card)
            else:
                notes.append(item)
        parts = [
            'Open each employee on WBL and fill the missing data, then send again.',
        ]
        if not_found:
            parts.append(
                'Not found on WBL (Employee ID): %s.' % ', '.join(not_found)
            )
        for names, cards in groups.items():
            parts.append('Missing %s on WBL (Employee ID): %s.' % (
                ' and '.join(names), ', '.join(cards),
            ))
        parts.extend(notes[:10])
        return ' '.join(parts)

    @api.model
    def grant_technical_user(self):
        """Let the S2S technical user create draft salary JRVs."""
        user = self.env.ref('bquick_s2s_peer.user_s2s_peer', raise_if_not_found=False)
        if not user:
            return
        xmlids = (
            'account.group_account_invoice',
            'account.group_account_user',
            'hr.group_hr_user',
            'stock.group_stock_user',
            'base.group_partner_manager',
        )
        groups = self.env['res.groups']
        for xmlid in xmlids:
            group = self.env.ref(xmlid, raise_if_not_found=False)
            if group:
                groups |= group
        missing = groups - user.groups_id
        if missing:
            user.write({'groups_id': [(4, group.id) for group in missing]})

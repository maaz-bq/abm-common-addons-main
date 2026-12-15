# -*- coding: utf-8 -*-
import base64
import binascii
import re
from urllib.parse import quote

from odoo import fields, http
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.zi_team_bridge.controllers.v4_api import TeamV4ApiMixin, json_err, json_ok

_DATA_URL = re.compile(r'^data:([^;]+);base64,(.*)$', re.DOTALL)
_MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
_MAX_DOCUMENTS = 10
_COLLECTION_METHODS = ('cheque', 'bank_transfer', 'cash')
_DOCUMENT_FIELDS = (
    ('cheque_images', 'cheque_image_ids'),
    ('deposit_slip_images', 'deposit_slip_ids'),
    ('transfer_receipt_images', 'transfer_receipt_ids'),
    ('other_documents', 'other_document_ids'),
)

_PAGE_LIMIT_DEFAULT = 20
_PAGE_LIMIT_MAX = 100
_BLOCKED_KEYS = (
    'credit_account',
    'payment_method_id',
    'payment_line_ids',
    'payment_type',
    'partner_type',
)
_GROUP_SO = 'custom_customer_payment_approval.group_payment_approval_sales_officer'
_GROUP_SUPPORT = 'custom_customer_payment_approval.group_payment_approval_support'


def _as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class TeamV4PaymentController(http.Controller, TeamV4ApiMixin):
    """Customer receipts: create a draft, then submit.

    Collection method is cheque, bank transfer, or cash. Omitted means
    cash to company. Supporting documents are the four file lists on the
    payment form. Credit account and the journal payment method follow
    the payment form onchange. Invoice lines are stored by that same
    partner onchange so accounts still see them. The mobile payload does
    not include the lines.
    """

    def _collection_ready(self, env):
        if 'account.payment' not in env:
            return json_err(501, 'Not available on this ERP: account.payment')
        if 'requires_approval' not in env['account.payment']._fields:
            return json_err(
                501,
                'Not available on this ERP: custom_customer_payment_approval',
            )
        user = env.user
        if not (user.has_group(_GROUP_SO) or user.has_group(_GROUP_SUPPORT)):
            return json_err(
                403,
                'Only a Sales Officer can create and submit customer receipts.',
            )
        return None

    def _blocked_key(self, kw):
        for key in _BLOCKED_KEYS:
            if key in kw and kw.get(key) not in (None, False, ''):
                return json_err(
                    400,
                    '%s is set by Odoo and cannot be sent from the app.' % key,
                    [key],
                )
        method = kw.get('collection_payment_method')
        if method not in (None, False, '') + _COLLECTION_METHODS:
            return json_err(
                400,
                'collection_payment_method must be cheque, bank_transfer, or cash.',
                ['collection_payment_method'],
            )
        cash_type = kw.get('cash_submission_type')
        if method in ('cheque', 'bank_transfer') and cash_type not in (None, False, ''):
            return json_err(
                400,
                'cash_submission_type applies only when collection method is cash.',
                ['cash_submission_type'],
            )
        if cash_type not in (None, False, '', 'cash_to_company'):
            return json_err(
                400,
                'Cash collections from this app are cash to company.',
                ['cash_submission_type'],
            )
        return None

    def _own_domain(self, env):
        return [
            ('requires_approval', '=', True),
            ('create_uid', '=', env.user.id),
            ('payment_type', '=', 'inbound'),
            ('partner_type', '=', 'customer'),
        ]

    def _partner_balance(self, partner):
        if 'due_amount' in partner._fields:
            balance = partner.due_amount or 0.0
        else:
            balance = (partner.credit or 0.0) - (partner.debit or 0.0)
        if balance < 0:
            label = 'Customer Advance'
        elif balance > 0:
            label = 'Receivable'
        else:
            label = ''
        return balance, label

    def _advance_account(self, partner):
        account = getattr(partner, 'customer_advance_account_id', False)
        return account or None

    def _read_partner(self, env, partner_id):
        partner = env['res.partner'].browse(partner_id)
        try:
            partner.check_access_rights('read')
            partner.check_access_rule('read')
            partner.mapped('name')
        except AccessError:
            return None, json_err(
                403,
                'You can only work with customers in sales territories '
                'where you are the assigned Sales Officer.',
            )
        if not partner.exists():
            return None, json_err(400, 'Customer not found.', ['partner_id'])
        if 'customer_rank' in partner._fields and partner.customer_rank <= 0:
            return None, json_err(400, 'Customer not found.', ['partner_id'])
        return partner, None

    def _journal_payload(self, env, journal):
        methods = journal.inbound_payment_method_ids
        method = methods[:1]
        currency = journal.currency_id or env.user.company_id.currency_id
        return {
            'id': journal.id,
            'name': journal.name,
            'type': journal.type,
            'currency_id': currency.id if currency else False,
            'currency_name': currency.name if currency else '',
            'payment_method_id': method.id if method else False,
            'payment_method_name': method.name if method else '',
            'hide_payment_method': bool(
                len(methods) == 1 and methods[0].code == 'manual'
            ),
        }

    def _serialize(self, payment):
        partner = payment.partner_id
        # A Sales Officer cannot read journals or payment methods.
        journal = payment.journal_id.sudo()
        method = payment.payment_method_id.sudo()
        account = payment.credit_account.sudo()
        history = []
        if 'approval_ids' in payment._fields:
            for line in payment.approval_ids:
                history.append({
                    'id': line.id,
                    'date': fields.Datetime.to_string(line.date) if line.date else '',
                    'user_id': line.user_id.id,
                    'user_name': line.user_id.name or '',
                    'action': line.action,
                    'from_state': line.from_state or '',
                    'to_state': line.to_state or '',
                    'return_target': line.return_target or '',
                    'remarks': line.remarks or '',
                })
        return {
            'id': payment.id,
            'name': payment.name or '',
            'partner_id': partner.id,
            'partner_name': partner.name or '',
            'amount': payment.amount,
            'payment_date': (
                fields.Date.to_string(payment.payment_date)
                if payment.payment_date else ''
            ),
            'journal_id': journal.id,
            'journal_name': journal.name or '',
            'payment_method_id': method.id if method else False,
            'payment_method_name': method.name if method else '',
            'credit_account_id': account.id if account else False,
            'credit_account_name': account.display_name if account else '',
            'communication': payment.communication or '',
            'remarks': payment.remarks if 'remarks' in payment._fields else '',
            'approval_state': (
                payment.approval_state if 'approval_state' in payment._fields else ''
            ),
            'state': payment.state,
            'collection_payment_method': payment.collection_payment_method or '',
            'cash_submission_type': payment.cash_submission_type or '',
            'cheque_images': self._serialize_documents(payment, 'cheque_image_ids'),
            'deposit_slip_images': self._serialize_documents(payment, 'deposit_slip_ids'),
            'transfer_receipt_images': self._serialize_documents(payment, 'transfer_receipt_ids'),
            'other_documents': self._serialize_documents(payment, 'other_document_ids'),
            'retailer_name': getattr(payment, 'retailer_name', '') or '',
            'retailer_mobile': getattr(payment, 'retailer_mobile', '') or '',
            'retailer_address': getattr(payment, 'retailer_address', '') or '',
            'balance_at_submission': getattr(payment, 'balance_at_submission', 0.0) or 0.0,
            'can_submit': bool(getattr(payment, 'can_submit', False)),
            'approval_history': history,
        }

    def _find_own(self, env, payment_id):
        payment = env['account.payment'].search(
            [('id', '=', payment_id)] + self._own_domain(env),
            limit=1,
        )
        if not payment:
            return None, json_err(404, 'Customer receipt not found.')
        return payment, None

    def _store_invoice_lines(self, payment):
        """Keep the form's partner onchange. Do not return the lines."""
        if not hasattr(payment, 'onchange_partner_id'):
            return
        if payment.payment_line_ids:
            return
        virtual = payment.new({
            'partner_id': payment.partner_id.id,
            'partner_type': 'customer',
            'payment_type': 'inbound',
            'amount': payment.amount,
        })
        virtual.onchange_partner_id()
        commands = []
        for line in virtual.payment_line_ids:
            if not line.move_id:
                continue
            commands.append((0, 0, {
                'move_id': line.move_id.id,
                'total_amount': line.total_amount,
                'due_amount': line.due_amount,
                'paid_amount': line.paid_amount,
                'amount': line.amount,
                'discount': line.discount,
            }))
        if commands:
            payment.write({'payment_line_ids': commands})

    def do_journals(self, env):
        journals = env['account.journal'].sudo().search([
            ('type', 'in', ('bank', 'cash')),
            ('company_id', '=', env.user.company_id.id),
        ], order='name')
        return json_ok([
            self._journal_payload(env, journal) for journal in journals
        ])

    def do_customer_defaults(self, env, kw):
        blocked = self._blocked_key(kw)
        if blocked:
            return blocked
        partner_id = _as_int(kw.get('partner_id'))
        if not partner_id:
            return json_err(400, 'partner_id is required.', ['partner_id'])
        partner, err = self._read_partner(env, partner_id)
        if err:
            return err
        account = self._advance_account(partner)
        balance, label = self._partner_balance(partner)
        return json_ok({
            'partner_id': partner.id,
            'partner_name': partner.name or '',
            'credit_account_id': account.id if account else False,
            'credit_account_name': account.display_name if account else '',
            'balance': balance,
            'balance_label': label,
        })

    def _document_url(self, attachment):
        if not attachment.access_token:
            attachment.sudo().generate_access_token()
        token = attachment.sudo().access_token or ''
        base = (
            attachment.env['ir.config_parameter'].sudo().get_param('web.base.url') or ''
        ).rstrip('/')
        name = quote(attachment.name or 'file', safe='')
        path = '/web/content/%s/%s?access_token=%s&download=true' % (
            attachment.id, name, quote(token, safe=''),
        )
        return (base + path) if base else path

    def _serialize_documents(self, payment, field_name):
        if field_name not in payment._fields:
            return []
        rows = []
        for attachment in payment[field_name].sorted(key=lambda item: item.id):
            rows.append({
                'id': attachment.id,
                'name': attachment.name or '',
                'mimetype': attachment.mimetype or '',
                'url': self._document_url(attachment),
            })
        return rows

    def _parse_document_file(self, item, label):
        if not isinstance(item, dict):
            return None, json_err(400, 'Each %s file must include name and datas.' % label, [label])
        name = (item.get('name') or '').strip()
        raw = item.get('datas')
        if raw in (None, False, ''):
            raw = item.get('file')
        if raw in (None, False, ''):
            raw = item.get('data')
        if not name:
            return None, json_err(400, '%s file name is required.' % label, [label])
        if not isinstance(raw, str) or not raw.strip():
            return None, json_err(400, '%s file datas is required.' % label, [label])
        mimetype = (item.get('mimetype') or '').strip()
        raw = raw.strip()
        match = _DATA_URL.match(raw)
        if match:
            if not mimetype:
                mimetype = match.group(1).strip()
            raw = match.group(2)
        raw = ''.join(raw.split())
        try:
            blob = base64.b64decode(raw)
        except (binascii.Error, ValueError):
            return None, json_err(400, '%s file datas is not valid base64.' % label, [label])
        if not blob:
            return None, json_err(400, '%s file is empty.' % label, [label])
        if len(blob) > _MAX_DOCUMENT_BYTES:
            return None, json_err(400, '%s file is larger than 10 MB.' % label, [label])
        vals = {
            'name': name,
            'datas': base64.b64encode(blob).decode('ascii'),
        }
        if mimetype:
            vals['mimetype'] = mimetype
        return vals, None

    def _parse_documents(self, kw):
        parsed = {}
        for label, field_name in _DOCUMENT_FIELDS:
            raw = kw.get(label)
            if raw is None:
                raw = kw.get(field_name)
            if raw in (None, False, ''):
                continue
            if isinstance(raw, dict):
                raw = [raw]
            if not isinstance(raw, (list, tuple)):
                return None, json_err(400, '%s must be a list of files.' % label, [label])
            if len(raw) > _MAX_DOCUMENTS:
                return None, json_err(
                    400,
                    'At most %s files for %s.' % (_MAX_DOCUMENTS, label),
                    [label],
                )
            files = []
            for item in raw:
                vals, err = self._parse_document_file(item, label)
                if err:
                    return None, err
                files.append(vals)
            if files:
                parsed[field_name] = files
        return parsed, None

    def _store_documents(self, payment, documents):
        Attachment = payment.env['ir.attachment']
        commands = {}
        for field_name, files in documents.items():
            if field_name not in payment._fields:
                continue
            created = Attachment.browse()
            for vals in files:
                create_vals = {
                    'name': vals['name'],
                    'datas': vals['datas'],
                    'res_model': 'account.payment',
                    'res_id': payment.id,
                    'company_id': payment.company_id.id if payment.company_id else False,
                }
                if vals.get('mimetype'):
                    create_vals['mimetype'] = vals['mimetype']
                created |= Attachment.create(create_vals)
            created.sudo().generate_access_token()
            commands[field_name] = [(4, attachment.id) for attachment in created]
        if commands:
            payment.write(commands)

    def do_create(self, env, kw):
        blocked = self._blocked_key(kw)
        if blocked:
            return blocked
        partner_id = _as_int(kw.get('partner_id'))
        journal_id = _as_int(kw.get('journal_id'))
        amount = _as_float(kw.get('amount'))
        if not partner_id:
            return json_err(400, 'partner_id is required.', ['partner_id'])
        if not journal_id:
            return json_err(400, 'journal_id is required.', ['journal_id'])
        if amount is None or amount <= 0:
            return json_err(
                400, 'Payment amount must be greater than zero.', ['amount'],
            )
        partner, err = self._read_partner(env, partner_id)
        if err:
            return err
        journal = env['account.journal'].sudo().search([
            ('id', '=', journal_id),
            ('type', 'in', ('bank', 'cash')),
            ('company_id', '=', env.user.company_id.id),
        ], limit=1)
        if not journal:
            return json_err(
                400,
                'Please select a payment journal before submitting.',
                ['journal_id'],
            )
        method = journal.inbound_payment_method_ids[:1]
        if not method:
            return json_err(
                400,
                'The selected journal has no inbound payment method.',
                ['journal_id'],
            )
        account = self._advance_account(partner)
        if not account:
            return json_err(
                400,
                'Please set the credit account for this customer.',
                ['credit_account'],
            )
        documents, err = self._parse_documents(kw)
        if err:
            return err
        collection_method = kw.get('collection_payment_method') or 'cash'
        payment_date = kw.get('payment_date') or fields.Date.context_today(
            env['account.payment'],
        )
        vals = {
            'payment_type': 'inbound',
            'partner_type': 'customer',
            'partner_id': partner.id,
            'amount': amount,
            'payment_date': payment_date,
            'journal_id': journal.id,
            'payment_method_id': method.id,
            'credit_account': account.id,
            'communication': kw.get('communication') or False,
            'collection_payment_method': collection_method,
        }
        if collection_method == 'cash':
            vals['cash_submission_type'] = 'cash_to_company'
        if 'remarks' in env['account.payment']._fields:
            vals['remarks'] = kw.get('remarks') or False
        if 'retailer_name' in env['account.payment']._fields:
            vals['retailer_name'] = kw.get('retailer_name') or False
            vals['retailer_mobile'] = kw.get('retailer_mobile') or False
            vals['retailer_address'] = kw.get('retailer_address') or False
        try:
            # AEL and GDL company payment create posts immediately unless
            # active_id is set (the invoice-register path). A draft receipt
            # must not post. The id is not an invoice; line fill runs after
            # that context is cleared.
            payment = env['account.payment'].with_context(active_id=-1).create(vals)
            payment = payment.with_context(active_id=False)
            self._store_invoice_lines(payment)
            if documents:
                self._store_documents(payment, documents)
        except AccessError as exc:
            env.cr.rollback()
            return json_err(403, self._exc_message(exc))
        except (UserError, ValidationError) as exc:
            env.cr.rollback()
            return json_err(400, self._exc_message(exc))
        except Exception as exc:
            env.cr.rollback()
            return json_err(500, 'Internal Server Error', [self._exc_message(exc)])
        return json_ok(self._serialize(payment))

    def do_submit(self, env, kw):
        payment_id = _as_int(kw.get('payment_id'))
        if not payment_id:
            return json_err(400, 'payment_id is required.', ['payment_id'])
        payment, err = self._find_own(env, payment_id)
        if err:
            return err
        if payment.approval_state != 'draft':
            return json_err(409, 'You cannot submit this payment.')
        try:
            payment.action_submit_for_approval()
        except AccessError as exc:
            return json_err(403, self._exc_message(exc))
        except (UserError, ValidationError) as exc:
            return json_err(400, self._exc_message(exc))
        except Exception as exc:
            return json_err(500, 'Internal Server Error', [self._exc_message(exc)])
        payment.invalidate_cache()
        return json_ok(self._serialize(payment))

    def _page_params(self, kw):
        limit = kw.get('limit')
        if limit is None or limit is False or limit == '':
            limit = _PAGE_LIMIT_DEFAULT
        else:
            limit = _as_int(limit)
            if limit is None or limit < 1 or limit > _PAGE_LIMIT_MAX:
                return None, None, json_err(
                    400,
                    'limit must be from 1 to %s.' % _PAGE_LIMIT_MAX,
                    ['limit'],
                )
        offset = kw.get('offset')
        if offset is None or offset is False or offset == '':
            offset = 0
        else:
            offset = _as_int(offset)
            if offset is None or offset < 0:
                return None, None, json_err(
                    400,
                    'offset must be zero or greater.',
                    ['offset'],
                )
        return limit, offset, None

    def do_list(self, env, kw):
        limit, offset, err = self._page_params(kw or {})
        if err:
            return err
        payment_model = env['account.payment']
        domain = self._own_domain(env)
        total = payment_model.search_count(domain)
        payments = payment_model.search(
            domain,
            order='payment_date desc, id desc',
            limit=limit,
            offset=offset,
        )
        return json_ok({
            'total': total,
            'limit': limit,
            'offset': offset,
            'payments': [self._serialize(payment) for payment in payments],
        })

    def do_read(self, env, payment_id):
        payment, err = self._find_own(env, payment_id)
        if err:
            return err
        return json_ok(self._serialize(payment))

    def _guard(self, env):
        return self._collection_ready(env)

    @http.route(
        '/api/v4/payment/journal', type='json', auth='none',
        methods=['POST'], csrf=False,
    )
    def payment_journal(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/payment/journal')
        if err:
            return err
        missing = self._guard(env)
        if missing:
            return missing
        return self.do_journals(env)

    @http.route(
        '/api/v4/payment/customer_defaults', type='json', auth='none',
        methods=['POST'], csrf=False,
    )
    def payment_customer_defaults(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/payment/customer_defaults')
        if err:
            return err
        missing = self._guard(env)
        if missing:
            return missing
        return self.do_customer_defaults(env, kw)

    @http.route(
        '/api/v4/payment/create', type='json', auth='none',
        methods=['POST'], csrf=False,
    )
    def payment_create(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/payment/create')
        if err:
            return err
        missing = self._guard(env)
        if missing:
            return missing
        return self.do_create(env, kw)

    @http.route(
        '/api/v4/payment/submit', type='json', auth='none',
        methods=['POST'], csrf=False,
    )
    def payment_submit(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/payment/submit')
        if err:
            return err
        missing = self._guard(env)
        if missing:
            return missing
        return self.do_submit(env, kw)

    @http.route(
        '/api/v4/payment', type='json', auth='none',
        methods=['POST'], csrf=False,
    )
    def payment_list(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/payment')
        if err:
            return err
        missing = self._guard(env)
        if missing:
            return missing
        return self.do_list(env, kw)

    @http.route(
        '/api/v4/payment/<int:payment_id>', type='json', auth='none',
        methods=['POST'], csrf=False,
    )
    def payment_read(self, payment_id, **kw):
        env, claims, err = self._auth(kw, '/api/v4/payment/%s' % payment_id)
        if err:
            return err
        missing = self._guard(env)
        if missing:
            return missing
        return self.do_read(env, payment_id)

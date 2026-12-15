# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import re

from odoo import api, fields, models, _
from odoo.tools import email_split


ALERT_CATEGORIES = [
    ('PRE_SEND_HOLD', 'Pre-send hold'),
    ('TARGET_BLOCKED', 'Target blocked'),
    ('API_VALIDATION', 'API validation'),
    ('MISSING_REFERENCE_UNRESOLVED', 'Missing reference'),
    ('AUTH_OR_CLOCK', 'Auth / clock'),
    ('TRANSIENT_EXHAUSTED', 'Transient exhausted'),
    ('UNKNOWN_OUTCOME', 'Unknown outcome'),
    ('API_STORED_DATA_AMBIGUOUS', 'Ambiguous stored key'),
    ('API_SAVE_FAILED', 'API save failed'),
    ('BACKFILL_SUMMARY', 'Backfill summary'),
]

SEVERITY = [
    ('CRITICAL', 'Critical'),
    ('ERROR', 'Error'),
    ('WARNING', 'Warning'),
    ('INFO', 'Info'),
]

CATEGORY_DEFAULT_SEVERITY = {
    'PRE_SEND_HOLD': 'WARNING',
    'TARGET_BLOCKED': 'CRITICAL',
    'API_VALIDATION': 'ERROR',
    'MISSING_REFERENCE_UNRESOLVED': 'ERROR',
    'AUTH_OR_CLOCK': 'CRITICAL',
    'TRANSIENT_EXHAUSTED': 'ERROR',
    'UNKNOWN_OUTCOME': 'ERROR',
    'API_STORED_DATA_AMBIGUOUS': 'CRITICAL',
    'API_SAVE_FAILED': 'ERROR',
    'BACKFILL_SUMMARY': 'INFO',
}


class VatAlertRule(models.Model):
    _name = 'vat.alert.rule'
    _description = 'VAT Sync Alert Rule'
    _order = 'category, id'

    name = fields.Char(required=True)
    category = fields.Selection(ALERT_CATEGORIES, required=True, index=True)
    severity = fields.Selection(SEVERITY, required=True, default='ERROR')
    partner_ids = fields.Many2many('res.partner', string='Recipient Contacts')
    email_addresses = fields.Char(
        string='Extra Emails',
        help='Comma-separated email addresses.',
    )
    mode = fields.Selection(
        [('immediate', 'Immediate'), ('digest', 'Digest')],
        default='immediate',
        required=True,
    )
    active = fields.Boolean(default=True)

    @api.model
    def create(self, vals):
        if vals.get('category') and not vals.get('severity'):
            vals['severity'] = CATEGORY_DEFAULT_SEVERITY.get(vals['category'], 'ERROR')
        return super(VatAlertRule, self).create(vals)

    def _recipient_emails(self):
        self.ensure_one()
        emails = set()
        for partner in self.partner_ids:
            addr = partner.email or (partner.commercial_partner_id.email if partner.commercial_partner_id else '')
            if addr:
                emails.add(addr.strip())
        if self.email_addresses:
            for part in re.split(r'[,;\s]+', self.email_addresses.strip()):
                if part and '@' in part:
                    emails.add(part.strip())
        return sorted(emails)

    @api.model
    def emails_for_category(self, category):
        rules = self.search([('category', '=', category), ('active', '=', True), ('mode', '=', 'immediate')])
        emails = set()
        for rule in rules:
            emails.update(rule._recipient_emails())
        if not emails:
            raw = self.env['ir.config_parameter'].sudo().get_param('vat.alert.fallback_emails') or ''
            for addr in email_split(raw):
                emails.add(addr)
        return sorted(emails)


class VatAlertLog(models.Model):
    _name = 'vat.alert.log'
    _description = 'VAT Alert Log'
    _order = 'id desc'

    category = fields.Char(required=True, index=True)
    severity = fields.Char()
    subject = fields.Char(required=True)
    body = fields.Text()
    email_to = fields.Char(string='Sent To')
    drain_run_id = fields.Many2one('vat.sync.drain.run', ondelete='set null')
    gate_id = fields.Many2one('vat.sync.gate', ondelete='set null')
    mail_id = fields.Many2one('mail.mail', string='Mail', ondelete='set null')
    sent_at = fields.Datetime(default=fields.Datetime.now, readonly=True)


class VatAlertMailer(models.AbstractModel):
    _name = 'vat.alert.mailer'
    _description = 'VAT Alert Mailer'

    @api.model
    def send_category_alert(
        self, category, subject, body, drain_run=None, gate=None,
        csv_name=None, csv_content_b64=None, failure_lines=None,
    ):
        """Send one mail to all recipients for category; attach CSV when provided."""
        emails = self.env['vat.alert.rule'].emails_for_category(category)
        if not emails:
            return False
        attachment_ids = []
        if csv_name and csv_content_b64:
            attachment = self.env['ir.attachment'].sudo().create({
                'name': csv_name,
                'type': 'binary',
                'datas': csv_content_b64,
                'mimetype': 'text/csv',
                'res_model': drain_run._name if drain_run else 'vat.alert.log',
                'res_id': drain_run.id if drain_run else 0,
            })
            attachment_ids.append(attachment.id)
        mail = self.env['mail.mail'].sudo().create({
            'subject': subject,
            'body_html': '<pre>%s</pre>' % (body or '').replace('<', '&lt;'),
            'email_to': ','.join(emails),
            'attachment_ids': [(6, 0, attachment_ids)],
            'auto_delete': False,
        })
        mail.send()
        rule = self.env['vat.alert.rule'].search([
            ('category', '=', category), ('active', '=', True),
        ], limit=1)
        self.env['vat.alert.log'].sudo().create({
            'category': category,
            'severity': rule.severity if rule else CATEGORY_DEFAULT_SEVERITY.get(category, 'ERROR'),
            'subject': subject,
            'body': body,
            'email_to': ','.join(emails),
            'drain_run_id': drain_run.id if drain_run else False,
            'gate_id': gate.id if gate else False,
            'mail_id': mail.id,
        })
        if failure_lines:
            failure_lines.write({
                'sent_to_email': 'yes',
                'email_recipients': ','.join(emails),
            })
        return True

    @api.model
    def notify_drain_outcome(self, drain_run, gate=None):
        """Email after blocked gate or held rows at end of drain."""
        drain_run.ensure_one()
        if drain_run.state == 'blocked' and gate:
            category = gate.reason_code or 'TARGET_BLOCKED'
            if category not in dict(ALERT_CATEGORIES):
                category = 'TARGET_BLOCKED'
            subject = '[VAT][%s][%s] %s blocked' % (
                CATEGORY_DEFAULT_SEVERITY.get(category, 'ERROR'),
                category,
                drain_run.target,
            )
            body = _(
                'Target: %(target)s\nGate: BLOCKED\nReason: %(reason)s\n'
                'API request: %(req)s\nDrain run: %(run)s\n'
                'Sent OK: %(ok)s  Held: %(held)s  Skipped: %(skip)s\n\n'
                'Open Sync Drain Runs in Odoo for failure lines and CSV.'
            ) % {
                'target': drain_run.target,
                'reason': gate.last_error_detail or gate.reason_code,
                'req': gate.api_request_id or '',
                'run': drain_run.name,
                'ok': drain_run.sent_ok_count,
                'held': drain_run.held_count,
                'skip': drain_run.skipped_unchanged,
            }
            lines = drain_run.failure_line_ids
            return self.send_category_alert(
                category, subject, body,
                drain_run=drain_run, gate=gate,
                csv_name=drain_run.failure_csv_name,
                csv_content_b64=drain_run.failure_csv,
                failure_lines=lines,
            )
        if drain_run.held_count and drain_run.failure_line_ids:
            category = 'PRE_SEND_HOLD'
            subject = '[VAT][WARNING][PRE_SEND_HOLD] %s — %s held' % (
                drain_run.target, drain_run.held_count,
            )
            body = _(
                'Drain run %(run)s finished with %(held)s held record(s).\n'
                'See failure CSV attachment.'
            ) % {'run': drain_run.name, 'held': drain_run.held_count}
            return self.send_category_alert(
                category, subject, body,
                drain_run=drain_run, gate=gate,
                csv_name=drain_run.failure_csv_name,
                csv_content_b64=drain_run.failure_csv,
                failure_lines=drain_run.failure_line_ids,
            )
        return False

# SSL SMS Gateway

Odoo 13 module integrating **SSL Wireless Push SMS Connectivity API v3.0.0**.

## Configuration

1. Install the module.
2. Go to **Settings → Technical → SSL SMS Gateway**.
3. Create a record with:
   - **Base URL**: e.g. `https://api.sslwireless.com` (no trailing slash)
   - **API Token**: token provided by SSL Wireless
   - **Sender ID (SID)**: brand/masking name from SSL (max 20 chars)
4. Use **Test Connection** to send a test SMS to your user mobile.

## Usage from code

Same pattern as existing SMS gateway usage:

```python
self.env['sms.api'].sudo().custom_send_ssl_sms_api(mobile, msg_text)
```

- **mobile**: recipient number (string or single-element list); normalized to Bangladesh format `880XXXXXXXXXX`.
- **msg_text**: SMS body (max 1000 chars; Unicode supported).

On success the method returns `'success:' + reference_id`. On failure it raises `UserError` with a clear message, so callers can use try/except and e.g. `message_post(body="Failed to send SMS...")`.

## Integration with custom_multi_invoice_payment

To use this gateway for payment SMS instead of the existing Route Mobile/Boom Cast gateway:

1. Add `ssl_sms_gateway` to the `depends` list of `custom_multi_invoice_payment` (and remove `sms_gateway_custom` if you only want SSL).
2. In `account_payment.py` call `self.env['sms.api'].sudo().custom_send_ssl_sms_api(mobile, msg_text)`.

## API reference

- Single SMS: `POST {base_url}/api/v3/send-sms` with JSON: `api_token`, `sid`, `msisdn`, `sms`, `csms_id`.
- Config supplies `api_token`, `sid`, `base_url`; caller supplies mobile and message; `csms_id` is generated per request.

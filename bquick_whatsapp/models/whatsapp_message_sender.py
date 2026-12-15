from odoo import models, fields
import requests
import logging

_logger = logging.getLogger(__name__)

class WhatsAppMessageSender(models.Model):
    _name = 'whatsapp.message.sender'
    _description = 'WhatsApp Message Sender'
    
  
    
    
    def send_whatsapp_pdf_and_text(self, recipient_number, text_message, pdf_binary=None, filename=None):
        """Send text + optional PDF via WhatsApp using raw binary."""

        company = self.env.company
        access_token = company.token
        phone_number_id = company.phone_number_id

        headers = {
            "Authorization": f"Bearer {access_token}"
        }

        try:
            media_id = None

            if pdf_binary:
                # Upload the PDF to WhatsApp
                upload_url = f"https://graph.facebook.com/v18.0/{phone_number_id}/media"
                files = {
                    "file": (filename or "document.pdf", pdf_binary, "application/pdf"),
                    "messaging_product": (None, "whatsapp")
                }
                response = requests.post(upload_url, headers=headers, files=files)
                response.raise_for_status()
                media_id = response.json().get("id")

                if not media_id:
                    _logger.error("Media upload failed: No media ID returned.")
                    return False

            # Send text message
            text_payload = {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": recipient_number,
                "type": "text",
                "text": {"body": text_message}
            }
            message_url = f"https://graph.facebook.com/v22.0/{phone_number_id}/messages"
            text_response = requests.post(message_url, headers=headers, json=text_payload)
            text_response.raise_for_status()

            # Send PDF document only if available
            if media_id:
                doc_payload = {
                    "messaging_product": "whatsapp",
                    "recipient_type": "individual",
                    "to": recipient_number,
                    "type": "document",
                    "document": {
                        "id": media_id,
                        "filename": filename or "Inventory Minimum Stock Report - Weekly.pdf"
                    }
                }
                doc_response = requests.post(message_url, headers=headers, json=doc_payload)
                doc_response.raise_for_status()

            _logger.info(f"Message sent to {recipient_number} (PDF: {'Yes' if media_id else 'No'})")
            return True

        except Exception as e:
            _logger.error(f"WhatsApp send error: {e}")
            return False


    def send_multiple_whatsapp_messages(self, messages):
        """
        Send multiple messages.
        Each item in `messages` should be a dict with:
        - number
        - text_message
        - filename
        - pdf_binary (bytes)
        """
        for msg in messages:
            number = msg.get("number")
            text = msg.get("text_message")
            filename = msg.get("filename")
            pdf_binary = msg.get("pdf_binary")

            if number and text and filename and pdf_binary:
                success = self.send_whatsapp_pdf_and_text(number, text, pdf_binary, filename)
                if not success:
                    _logger.warning(f"Failed to send to {number}")
            elif number and text:
                # def send_whatsasspp_pdf_and_text(self, recipient_number, text_message, pdf_binary=None, filename=None):
                success = self.send_whatsapp_pdf_and_text(number, text)
                if not success:
                    _logger.warning(f"Failed to send to {number}")
            else:
                _logger.warning(f"Incomplete data: {msg}")

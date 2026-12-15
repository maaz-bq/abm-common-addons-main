from odoo import api, models


class CalendarEvent(models.Model):
    """ Model for Calendar Event """
    _inherit = 'calendar.event'

    @api.model
    def create(self, vals):
        result = super(CalendarEvent, self).create(vals)
        if result.res_model == 'hr.appraisal':
            appraisal = self.env['hr.appraisal'].browse(result.res_id)
            if appraisal.exists():
                appraisal.write({
                    'meeting_id': result.id,
                    'date_final_interview': result.start_date if result.allday else result.start_datetime
                })
        return result

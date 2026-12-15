# -*- coding: utf-8 -*-
from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    ir_cron_scheduler_sync_attendance = env.ref('custom_zk_attendance_base.ir_cron_scheduler_sync_attendance', raise_if_not_found=False)
    if ir_cron_scheduler_sync_attendance:
        ir_cron_scheduler_sync_attendance.write({
            'code': 'model.cron_sync_attendance()'
            })

# -*- coding: utf-8 -*-
#############################################################################
#
#    Odoo Bangladesh
#
#    Copyright (C) 2021-TODAY Odoo Bangladesh(<https://www.binaryquest.com>)
#    Author: Odoo Bangladesh(<https://www.binaryquest.com>)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#    You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
#    (LGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
#############################################################################
from odoo import api, fields, models, _
import datetime
from odoo.service import db
import errno
import ftplib
import json
import logging
import odoo
import os
import paramiko
import requests
import tempfile
from odoo.exceptions import UserError, ValidationError
import boto3
from botocore.exceptions import ClientError
import re


_logger = logging.getLogger(__name__)


class AutoDatabaseBackup(models.Model):
    """ Model for auto database backup"""
    _name = 'db.backup.configure'
    _description = 'Automatic Database Backup'

    name = fields.Char(string='Name', required=True,
                       help='Name of the backup configuration')
    db_name = fields.Char(string='Database Name', required=True,
                          help='Name of the database that needs to take backup')
    
    # backup configuration
    backup_format = fields.Selection([
        ('zip', 'Zip'),
        ('dump', 'Dump')
    ], string='Backup Format', default='zip', required=True,
        help='Backup Format')
    backup_destination = fields.Selection([
        ('local', 'Local Storage'),
        ('google_drive', 'Google Drive'),
        ('ftp', 'FTP'),
        ('sftp', 'SFTP'),
        ('s3', 'S3')
    ], string='Backup Destination', help='The location for the backup.')
    backup_path = fields.Char(string='Backup Path',
                              help='Local storage directory path')
    backup_period = fields.Selection([
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly')
    ], string='Backup Period', help='The period for the backup.', required=True)
    next_backup_date = fields.Date(string='Next Backup Date', required=True)
    auto_remove = fields.Boolean(string='Remove Old Backups',
                                 help='Remove Old Backups')
    max_backups = fields.Integer(string='Remove After',
                                    help='Automatically delete stored backups '
                                         'after this specified number of backups')
    backup_filename = fields.Char(string='Backup Filename',
                                  help='For Storing generated backup filename')
    generated_exception = fields.Char(string='Exception',
                                      help='Exception Encountered while Backup '
                                           'generation')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('active', 'Active')
    ], string='State', default='draft')

    # SFTP Integration
    sftp_host = fields.Char(string='SFTP Host', help='SFTP Host Name')
    sftp_port = fields.Char(string='SFTP Port', default=22, help='SFTP Port')
    sftp_user = fields.Char(string='SFTP User', help='SFTP User name')
    sftp_password = fields.Char(string='SFTP Password', help='SFTP Password')
    sftp_path = fields.Char(string='SFTP Path', help='SFTP Path')

    # FTP Integration
    ftp_host = fields.Char(string='FTP Host', help='FTP host name')
    ftp_port = fields.Char(string='FTP Port', default=21,
                           help='FTP port number')
    ftp_user = fields.Char(string='FTP User', help='FTP user name')
    ftp_password = fields.Char(string='FTP Password', help='FTP password')
    ftp_path = fields.Char(string='FTP Path', help='FTP Path')

    # Drive Integration
    save_to_drive = fields.Boolean(help='Checking whether the backup need '
                                        'to store in drive')
    google_drive_folder = fields.Char(string='Drive Folder ID')

    # Email Notification
    notify_user = fields.Boolean(string='Notify User',
                                 help='Send an email notification to user when '
                                      'the backup operation is successful or '
                                      'failed')
    user_id = fields.Many2one('res.users', string='User')
    notification_email = fields.Char(string='Notification Email', help='Enter your email address', validate='email')
    notification_level = fields.Selection([
        ('all', 'All'),
        ('error', 'Error'),
        ('success', 'Success')
    ], string='Notification Level', help='Successes and Fails only sends their respective emails.', default='all')

    # S3 Integration
    aws_access_key_id = fields.Char('Access Key ID for AWS',
                                    )
    aws_service_name = fields.Char('Service Name for AWS',
                                   )

    aws_secret_access_key = fields.Char('Secret Access Key for AWS',
                                        )
    aws_endpoint_url = fields.Char('Endpoint URL for AWS',
                                   )
    aws_path = fields.Char('Directory in AWS',
                           help='The location to the folder where the dumps should be written to. For example '
                                '/odoo/backups/.\nFiles will then be written to /odoo/backups/ on your remote server.')
    aws_bucket = fields.Char('Bucket Name for Aws',
                             )

    def _schedule_auto_backup(self):
        """
        Function for generating and storing backup
        Database backup for all the active records in backup configuration
        model will be created
        """
        records = self.search([('state', '=', 'active')])

        if not len(records):
            _logger.info('No backup is currently active.')

        mail_template_success = \
            self.env.ref('bquick_database_backup.'
                         'mail_template_data_db_backup_successful')
        mail_template_failed = \
            self.env.ref('bquick_database_backup.'
                         'mail_template_data_db_backup_failed')
        for rec in records:
            # check and update next backup schedule
            today_date = fields.datetime.now().strftime("%Y-%m-%d")

            if rec.next_backup_date.strftime("%Y-%m-%d") != today_date:
                _logger.info('No backup is scheduled for today.')
                continue

            rec.next_backup_date = self.get_next_backup_schedule(rec)

            backup_time = fields.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            rec.backup_filename = "%s_%s.%s" % (rec.db_name, backup_time, rec.backup_format)

            # Local backup
            if rec.backup_destination == 'local':
                self.backup_to_local(rec, mail_template_success, mail_template_failed)
            # FTP backup
            elif rec.backup_destination == 'ftp':
                self.backup_to_ftp(rec, mail_template_success, mail_template_failed)
            # SFTP backup
            elif rec.backup_destination == 'sftp':
                self.backup_to_sftp(rec, mail_template_success, mail_template_failed)
            # Google Drive backup
            elif rec.backup_destination == 'google_drive':
                temp = tempfile.NamedTemporaryFile(suffix='.%s' %
                                                          rec.backup_format)
                with open(temp.name, "wb+") as tmp:
                    odoo.service.db.dump_db(rec.db_name, tmp, rec.backup_format)
                try:
                    access_token = self.env['google.drive.config'].sudo(). \
                        get_access_token()
                    headers = {"Authorization": "Bearer %s" % access_token}
                    para = {
                        "name": rec.backup_filename,
                        "parents": [rec.google_drive_folder],
                    }
                    files = {
                        'data': ('metadata', json.dumps(para),
                                 'application/json; charset=UTF-8'),
                        'file': open(temp.name, "rb")
                    }
                    requests.post(
                        "https://www.googleapis.com/upload/drive/v3/"
                        "files?uploadType=multipart",
                        headers=headers,
                        files=files
                    )
                    if rec.auto_remove:
                        query = "parents = '%s'" % rec.google_drive_folder
                        files_req = requests.get(
                            "https://www.googleapis.com/drive/v3/files?q=%s" %
                            query,
                            headers=headers)
                        files = files_req.json()['files']
                        for file in files:
                            file_date_req = requests.get(
                                "https://www.googleapis.com/drive/v3/files/%s?"
                                "fields=createdTime" %
                                file['id'], headers=headers)
                            create_time = file_date_req.json()['createdTime'][
                                          :19].replace('T', ' ')
                            diff_days = (
                                        datetime.datetime.now() - datetime.
                                        datetime.strptime(create_time,
                                                          '%Y-%m-%d %H:%M:%S'))\
                                .days
                            if diff_days >= rec.days_to_remove:
                                requests.delete(
                                    "https://www.googleapis.com/drive/"
                                    "v3/files/%s" %
                                    file['id'], headers=headers)
                    if rec.notify_user and rec.notification_level in ('all', 'success'):
                        mail_template_success.send_mail(rec.id, force_send=True)
                        self._send_email(notification_email=rec.notification_email, status='Success', message='Backup to Google Drive')
                except Exception as e:
                    rec.generated_exception = e
                    _logger.info('Google Drive Exception: %s', e)
                    if rec.notify_user and rec.notification_level in ('all', 'error'):
                        mail_template_failed.send_mail(rec.id, force_send=True)
                        self._send_email(notification_email=rec.notification_email, status='Error', message=e)
            # S3 Backup
            elif rec.backup_destination == 's3':
                self.backup_to_s3(rec, mail_template_success, mail_template_failed)

    # helper methods
    @api.constrains('notification_email')
    def _check_email_format(self):
        for record in self:
            if record.notification_email and not re.match(r"[^@]+@[^@]+\.[^@]+", record.notification_email):
                raise models.ValidationError("Invalid email address format")
    
    def test_connection(self):
        """
        Test the sftp and ftp connection using entered credentials
        """
        if self.backup_destination == 'sftp':
            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            try:
                client.connect(hostname=self.sftp_host,
                               username=self.sftp_user,
                               password=self.sftp_password,
                               port=self.sftp_port)
                sftp = client.open_sftp()
                sftp.close()
            except Exception as e:
                raise UserError(_("SFTP Exception: %s", e))
            finally:
                client.close()
        elif self.backup_destination == 'ftp':
            try:
                ftp_server = ftplib.FTP()
                ftp_server.connect(self.ftp_host, int(self.ftp_port))
                ftp_server.login(self.ftp_user, self.ftp_password)
                ftp_server.quit()
            except Exception as e:
                raise UserError(_("FTP Exception: %s", e))
        title = _("Connection Test Succeeded!")
        message = _("Everything seems properly set up!")
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': title,
                'message': message,
                'sticky': False,
            }
        }

    def get_next_backup_schedule(self, rec):
        next_backup_date = rec.next_backup_date

        if rec.backup_period == 'monthly':
            next_backup_date = self.add_one_month(fields.datetime.now()).strftime("%Y-%m-%d")
        elif rec.backup_period == 'weekly':
            next_backup_date = (fields.datetime.now() + datetime.timedelta(days=7)).strftime("%Y-%m-%d")
        elif rec.backup_period == 'daily':
            next_backup_date = (fields.datetime.now() + datetime.timedelta(days=1)).strftime("%Y-%m-%d")

        return next_backup_date

    def add_one_month(self, dt):
        # Get the next month
        year = dt.year + (dt.month // 12)
        month = dt.month % 12 + 1

        # Get the last day of the next month
        next_month_last_day = (datetime.datetime(year, month % 12 + 1, 1) - datetime.timedelta(days=1)).day

        # Calculate the day to set, considering the last day of the next month
        day = min(dt.day, next_month_last_day)

        return datetime.datetime(year, month, day, dt.hour, dt.minute, dt.second, dt.microsecond)

    def backup_to_local(self, rec, mail_template_success, mail_template_failed):
        _logger.info('Local Backup: Starting Local Backup.')

        try:
            if not os.path.isdir(rec.backup_path):
                _logger.info('Local Backup: Backup path does not exist. Creating backup folder.')

                os.makedirs(rec.backup_path)
            backup_file = os.path.join(rec.backup_path, rec.backup_filename)
            f = open(backup_file, "wb")
            odoo.service.db.dump_db(rec.db_name, f, rec.backup_format)
            f.close()

            _logger.info('Local Backup: Backup completed.')
            # remove older backups
            if rec.auto_remove:
                _logger.info('Local Backup: Auto Remove enabled.')
                # gets only backup files excluding folders
                backups = [os.path.join(rec.backup_path, backup) for backup in os.listdir(rec.backup_path) if os.path.isfile(os.path.join(rec.backup_path, backup))]

                if len(backups) > rec.max_backups:
                    _logger.info('Local Backup: Removing oldest backup.')

                    oldest_backup = min(backups, key=os.path.getmtime)
                    os.remove(oldest_backup)


            if rec.notify_user and rec.notification_level in ('all', 'success'):
                _logger.info('Local Backup: Sending Email Notification for "ALL" and "Success".')

                mail_template_success.send_mail(rec.id, force_send=True)
                self._send_email(notification_email=rec.notification_email, status='Success', message='Backup to Local')
        except Exception as e:
            rec.generated_exception = e
            _logger.info('Local Exception: %s', e)
            if rec.notify_user and rec.notification_level in ('all', 'error'):
                _logger.info('Local Backup: Sending Email Notification for "ALL" and "Error".')

                mail_template_failed.send_mail(rec.id, force_send=True)
                self._send_email(notification_email=rec.notification_email, status='Error', message=e)

    def backup_to_ftp(self, rec, mail_template_success, mail_template_failed):
        try:
            ftp_server = ftplib.FTP()
            ftp_server.connect(rec.ftp_host, int(rec.ftp_port))
            ftp_server.login(rec.ftp_user, rec.ftp_password)
            ftp_server.encoding = "utf-8"
            temp = tempfile.NamedTemporaryFile(suffix='.%s' % rec.backup_format)
            try:
                ftp_server.cwd(rec.ftp_path)
            except ftplib.error_perm:
                ftp_server.mkd(rec.ftp_path)
                ftp_server.cwd(rec.ftp_path)
            
            with open(temp.name, "wb+") as tmp:
                odoo.service.db.dump_db(rec.db_name, tmp, rec.backup_format)
            
            ftp_server.storbinary('STOR %s' % rec.backup_filename, open(temp.name, "rb"))
            
            if rec.auto_remove:
                files = ftp_server.nlst()
                files_with_create_date = []
                for file in files:
                    create_date = datetime.datetime.strptime(ftp_server.sendcmd('MDTM ' + file)[4:], "%Y%m%d%H%M%S")
                    files_with_create_date.append((file, create_date))

                if len(files_with_create_date) > rec.max_backups:
                    oldest_backup = min(files_with_create_date, key=lambda x: x[1])
                    ftp_server.delete(oldest_backup[0])
                    
            ftp_server.quit()

            if rec.notify_user and rec.notification_level in ('all', 'success'):
                mail_template_success.send_mail(rec.id, force_send=True)
                self._send_email(notification_email=rec.notification_email, status='Success', message='Backup to FTP')
        except Exception as e:
            rec.generated_exception = e
            _logger.info('FTP Exception: %s', e)
            if rec.notify_user and rec.notification_level in ('all', 'error'):
                mail_template_failed.send_mail(rec.id, force_send=True)
                self._send_email(notification_email=rec.notification_email, status='Error', message=e)

    def backup_to_sftp(self, rec, mail_template_success, mail_template_failed):
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            client.connect(hostname=rec.sftp_host,
                            username=rec.sftp_user,
                            password=rec.sftp_password,
                            port=rec.sftp_port)
            sftp = client.open_sftp()
            temp = tempfile.NamedTemporaryFile(suffix='.%s' % rec.backup_format)
            with open(temp.name, "wb+") as tmp:
                odoo.service.db.dump_db(rec.db_name, tmp, rec.backup_format)
            try:
                sftp.chdir(rec.sftp_path)
            except IOError as e:
                if e.errno == errno.ENOENT:
                    sftp.mkdir(rec.sftp_path)
                    sftp.chdir(rec.sftp_path)
            sftp.put(temp.name, rec.backup_filename)
            if rec.auto_remove:
                backups_with_mtime = [(file, sftp.stat(os.path.join(rec.sftp_path, file)).st_mtime) for file in sftp.listdir(rec.sftp_path)]

                if len(backups_with_mtime) > rec.max_backups:
                    oldest_backup = min(backups_with_mtime, key=lambda x: x[1])
                    backup_to_delete = os.path.join(rec.sftp_path, oldest_backup[0])
                    sftp.remove(backup_to_delete)
                    
            sftp.close()

            if rec.notify_user and rec.notification_level in ('all', 'success'):
                mail_template_success.send_mail(rec.id, force_send=True)
                self._send_email(notification_email=rec.notification_email, status='Success', message='Backup to SFTP')
        except Exception as e:
            rec.generated_exception = e
            _logger.info('SFTP Exception: %s', e)
            if rec.notify_user and rec.notification_level in ('all', 'error'):
                mail_template_failed.send_mail(rec.id, force_send=True)
                self._send_email(notification_email=rec.notification_email, status='Error', message=e)
        finally:
            client.close()

    def backup_to_s3(self, rec, mail_template_success, mail_template_failed):
        _logger.info('S3 Backup: Starting S3 Backup.')

        temp = tempfile.NamedTemporaryFile(suffix='.%s' %
                                                    rec.backup_format)
        with open(temp.name, "wb+") as tmp:
            odoo.service.db.dump_db(rec.db_name, tmp, rec.backup_format)

        _logger.info('S3 Backup: Connecting to S3 bucket.')

        session = boto3.Session()
        client = session.client(
            service_name=rec.aws_service_name,
            aws_access_key_id=rec.aws_access_key_id,
            aws_secret_access_key=rec.aws_secret_access_key,
            endpoint_url=rec.aws_endpoint_url,
            use_ssl=True)
        if rec.aws_path[-1] != '/':
            rec.aws_path = rec.aws_path + '/'
        
        try:
            _logger.info('S3 Backup: Uploading file to S3.')

            rec._upload_file(file_name=temp.name, bucket=rec.aws_bucket, client=client, object_name=str(rec.aws_path + rec.backup_filename))

            if rec.auto_remove:
                _logger.info('S3 Backup: Auto Backup Delete enbaled.')

                rec._delete_file(bucket=rec.aws_bucket, path=rec.aws_path, client=client, max_backups=rec.max_backups)
            
            if rec.notify_user and rec.notification_level in ('all', 'success'):
                _logger.info('S3 Backup: Sending Email Notification for "ALL" and "Success".')
                
                mail_template_success.send_mail(rec.id, force_send=True)
                self._send_email(notification_email=rec.notification_email, status='Success', message='Backup to S3')
        except Exception as e:
            rec.generated_exception = e
            _logger.info('S3 Exception: %s', e)
            if rec.notify_user and rec.notification_level in ('all', 'error'):
                _logger.info('S3 Backup: Sending Email Notification for "ALL" and "Error".')

                mail_template_failed.send_mail(rec.id, force_send=True)
                self._send_email(notification_email=rec.notification_email, status='Error', message=e)

    def test_s3_connection(self):
        self.ensure_one()
        message_title = ""
        error = ""
        has_failed = False

        for connection in self:
            session = boto3.Session()
            client = session.client(
                service_name=self.aws_service_name,
                aws_access_key_id=self.aws_access_key_id,
                aws_secret_access_key=self.aws_secret_access_key,
                endpoint_url=self.aws_endpoint_url,
                use_ssl=True)
            try:
                response = client.list_objects_v2(Bucket=self.aws_bucket)
                message_title = _("Connection to S3 is successful.")

            except Exception as e:
                has_failed = True
                message_title = _("Connection to S3 failed!")
                error = str(e)
            if has_failed:
                raise Warning(message_title + '\n\n' + "%s" % str(error))
            else:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('S3 Connection Status'),
                        'message': message_title,
                        'sticky': False,
                    }
                }

    def _take_dump(self, db_name, stream, model, backup_format='zip'):
        """Dump database `db` into file-like object `stream` if stream is None
        return a file object with the dump """

        cron_user_id = self.env.ref('auto_backup.backup_scheduler').user_id.id
        if self._name != 'db.backup' or cron_user_id != self.env.user.id:
            _logger.error('Unauthorized database operation. Backups should only be available from the cron job.')
            raise AccessDenied()

        _logger.info('DUMP DB: %s format %s', db_name, backup_format)

        cmd = ['pg_dump', '--no-owner']
        cmd.append(db_name)

        if backup_format == 'zip':
            with odoo.tools.osutil.tempdir() as dump_dir:
                filestore = odoo.tools.config.filestore(db_name)
                if os.path.exists(filestore):
                    shutil.copytree(filestore, os.path.join(dump_dir, 'filestore'))
                with open(os.path.join(dump_dir, 'manifest.json'), 'w') as fh:
                    db = odoo.sql_db.db_connect(db_name)
                    with db.cursor() as cr:
                        json.dump(self._dump_db_manifest(cr), fh, indent=4)
                cmd.insert(-1, '--file=' + os.path.join(dump_dir, 'dump.sql'))
                odoo.tools.exec_pg_command(*cmd)
                if stream:
                    odoo.tools.osutil.zip_dir(dump_dir, stream, include_dir=False,
                                              fnct_sort=lambda file_name: file_name != 'dump.sql')
                else:
                    t = tempfile.TemporaryFile()
                    odoo.tools.osutil.zip_dir(dump_dir, t, include_dir=False,
                                              fnct_sort=lambda file_name: file_name != 'dump.sql')
                    t.seek(0)
                    return t
        else:
            cmd.insert(-1, '--format=c')
            stdin, stdout = odoo.tools.exec_pg_command_pipe(*cmd)
            if stream:
                shutil.copyfileobj(stdout, stream)
            else:
                return stdout

    def _upload_file(self, file_name, bucket, client, object_name=None):
        if object_name is None:
            object_name = os.path.basename(file_name)

        try:
            response = client.upload_file(file_name, bucket, object_name)
        except ClientError as e:
            logging.error(e)
            return False
        return True

    def _delete_file(self, bucket, path, client, max_backups):
        response = client.list_objects_v2(Bucket=bucket, Prefix=path)

        if 'Contents' in response:
            backups = list(filter(lambda backup: not backup['Key'].endswith('/'), response['Contents']))
            
            if not backups or len(backups) < max_backups:
                return

            oldest_backup = sorted(backups, key=lambda x: x['LastModified'])[0]

            client.delete_object(Bucket=bucket, Key=oldest_backup['Key'])
            print(f"Deleted {oldest_backup['Key']}")

    def _send_email(self, notification_email, status, message):
        try:
            outgoing_mail_server = self.env['ir.mail_server'].search([], order='sequence asc', limit=1)

            recipient = notification_email
            subject = f"[Backup Notification]: {status} - {message}"
            body = "Here is information about your odoo database backup:\n\n" \
                    f"Status: {status} \n" \
                    f"Message: {message} \n" \
                    "\n" \
                    "\n" \
                    "Note: You can run the backup manually by executing in the Scheduled Actions Odoo " \
                    "or wait for the next execution period. \n" \
                    "Ensure you have set the right Database Name, Odoo Admin Password, " \
                    "GCP Credentials (.json) in Settings > Backup > Backup to GCP Configuration " \
                    "\n" \
                    "\n" \
                    f"Thank You."

            catch_all_domain = self.env["ir.config_parameter"].sudo().get_param("mail.catchall.domain")
            response_mail = "auto_backup@%s" % catch_all_domain \
                if catch_all_domain else self.env.user.partner_id.email
            email = outgoing_mail_server.build_email(response_mail, [recipient], subject, body)
            outgoing_mail_server.send_email(email)
        except Exception as e:
            print(f"Email Exception: Failed sending email, Error: {e}")

odoo.define('custom_zk_attendance_device.UserAttendance', function (require) {
"use strict";

var core = require('web.core');
var ListController = require('web.ListController');
    var UserAttendance = ListController.include({
       renderButtons: function($node) {
       this._super.apply(this, arguments);
           if (this.$buttons) {
             this.$buttons.find('.oe_action_btn_import_attendance_data').click(this.proxy('action_import_attendance_data'));
           }
        },

    action_import_attendance_data: function (e) {
        var self = this;
        var active_id = this.model.get(this.handle).getContext()['active_ids'];
        var model_name = this.model.get(this.handle).getContext()['active_model'];
            this._rpc({
                    model: 'user.attendance',
                    method: 'js_python_method',
                    args: ["", model_name, active_id],
                }).then(function (result) {
                    self.do_action({
                        name: ("Import Attendance Data"),
                        type: 'ir.actions.act_window',
                        res_model: 'import.attendance.data.wizard',
                        view_mode: 'form',
                        views: [[false, 'form']],
                        target: 'new'
                    });
                });
   },
});
});

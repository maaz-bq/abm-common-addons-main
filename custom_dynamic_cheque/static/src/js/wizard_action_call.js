odoo.define('custom_dynamic_cheque.action_button', function (require) {
"use strict";

var core = require('web.core');
var ListController = require('web.ListController');
ListController.include({
   renderButtons: function($node) {
   this._super.apply(this, arguments);
       if (this.$buttons) {
         this.$buttons.find('.o_list_tender_cheque_button_create').click(this.proxy('action_defs'));
       }
    },

    action_defs: function (e) {
        var self = this;
        var active_id = this.model.get(this.handle).getContext()['active_ids'];
        var model_name = this.model.get(this.handle).getContext()['active_model'];
            this._rpc({
                    model: 'cheque.book.account.details',
                    method: 'js_python_method',
                    args: ["", model_name, active_id],
                }).then(function (result) {
                    self.do_action({
                        name: ("Generate Cheque Number"),
                        type: 'ir.actions.act_window',
                        res_model: 'generate.cheque.wizard',
                        view_mode: 'form',
                        views: [[false, 'form']],
                        target: 'new'
                    });
                });
   },
});
});
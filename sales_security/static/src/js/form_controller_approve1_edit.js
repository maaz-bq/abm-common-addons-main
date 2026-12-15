odoo.define('sales_security.form_controller_approve1_edit', function (require) {
"use strict";

var FormController = require('web.FormController');
var session = require('web.session');

FormController.include({
    _updateButtons: function () {
        this._super.apply(this, arguments);
        if (!this.$buttons || this.modelName !== 'sale.order') {
            return;
        }
        var state = this.model.get(this.handle, { raw: true });
        var data = state && state.data;
        var isApprove1 = data && data.state === 'approve1';
        var hasClearance = session.user_has_sale_order_accounting_clearance;
        if (isApprove1 && !hasClearance) {
            this.$buttons.find('.o_form_button_edit').addClass('o_hidden');
        } else {
            this.$buttons.find('.o_form_button_edit').removeClass('o_hidden');
        }
    },
});

});

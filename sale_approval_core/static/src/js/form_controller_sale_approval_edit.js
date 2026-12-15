odoo.define('sale_approval_core.form_controller_sale_approval_edit', function (require) {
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
        if (!data) {
            return;
        }
        var orderState = data.state;
        var canEdit = data.current_user_can_edit;
        var hasClearance = session.user_has_sale_order_accounting_clearance;
        var hideEdit = false;

        if (orderState === 'approve1' && !hasClearance) {
            hideEdit = true;
        } else if (orderState !== 'draft' && canEdit === false) {
            hideEdit = true;
        }

        if (hideEdit) {
            this.$buttons.find('.o_form_button_edit').addClass('o_hidden');
        } else if (orderState === 'draft' || canEdit || (orderState === 'approve1' && hasClearance)) {
            this.$buttons.find('.o_form_button_edit').removeClass('o_hidden');
        }
    },
});

});

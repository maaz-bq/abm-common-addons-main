odoo.define('route_management.form_controller_schedule_edit', function (require) {
"use strict";

/**
 * Running route schedules stay editable so sales officers can record customer
 * visits on the Customer Visits tab. Header and schedule line fields remain
 * read-only via view attrs.
 */
var FormController = require('web.FormController');

FormController.include({
    renderButtons: function () {
        return this._super.apply(this, arguments);
    },

    _updateButtons: function () {
        this._super.apply(this, arguments);
    },
});

});

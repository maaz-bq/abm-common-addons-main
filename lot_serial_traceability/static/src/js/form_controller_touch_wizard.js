// Odoo 13: Assembly wizard forms always active (no Edit/Create/Save/Discard), fields editable when open.
odoo.define('lot_serial_traceability.form_controller_touch_wizard', function (require) {
    "use strict";

    var FormController = require('web.FormController');

    var ASSEMBLY_WIZARD_MODELS = [
        'slmo.assembly.touch.wizard',
        'slmo.assembly.create.wizard',
    ];

    FormController.include({
        _updateButtons: function () {
            this._super.apply(this, arguments);
            if (!this.$buttons || ASSEMBLY_WIZARD_MODELS.indexOf(this.modelName) === -1) {
                return;
            }
            this.$buttons.find('.o_form_button_edit').addClass('o_hidden');
            this.$buttons.find('.o_form_button_create').addClass('o_hidden');
            this.$buttons.find('.o_form_button_save').addClass('o_hidden');
            this.$buttons.find('.o_form_button_cancel').addClass('o_hidden');
            if (this.mode === 'readonly') {
                this._setMode('edit');
            }
        },
    });
});

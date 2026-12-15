// Odoo 13: Enter in serial input triggers Add button (assembly touch wizard).
odoo.define('lot_serial_traceability.assembly_serial_input', function (require) {
    "use strict";

    var fieldRegistry = require('web.field_registry');
    var FieldChar = require('web.basic_fields').FieldChar;

    var AssemblySerialInput = FieldChar.extend({
        events: _.extend({}, FieldChar.prototype.events, {
            'keydown input': '_onKeydown',
        }),

        _onKeydown: function (e) {
            if (e.which === 13) {
                e.preventDefault();
                this._commitValue();
                var $btn = this.$el.closest('form').find('button[data-name="action_add_serial"]');
                if ($btn.length) {
                    $btn.first().click();
                }
            }
        },

        _commitValue: function () {
            var input = this.$el.find('input');
            if (input.length) {
                var val = input.val();
                if (this.value !== val) {
                    this._setValue(val);
                }
            }
        },
    });

    fieldRegistry.add('assembly_serial_input', AssemblySerialInput);

    return AssemblySerialInput;
});

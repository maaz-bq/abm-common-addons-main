odoo.define('lot_serial_traceability.mc_fg_serial_scan', function (require) {
    "use strict";

    var AbstractField = require('web.AbstractField');
    var basicFields = require('web.basic_fields');
    var FormController = require('web.FormController');
    var FormRenderer = require('web.FormRenderer');
    var fieldRegistry = require('web.field_registry');
    var core = require('web.core');

    var _t = core._t;

    function _rpcErrorMessage(reason) {
        var error = reason && reason.message;
        if (error && error.data) {
            if (error.data.arguments && error.data.arguments.length) {
                return error.data.arguments[0];
            }
            if (error.data.message) {
                return error.data.message;
            }
        }
        return _t('Could not assign the serial to this Material Conversion.');
    }

    function _showMcNotification(controller, params) {
        controller.displayNotification(params);
    }

    function _handleAddSerialResult(controller, result) {
        if (result && result.tag === 'display_notification') {
            _showMcNotification(controller, result.params);
            return controller.reload().then(function () {
                controller._updateMcFgSerialScanUI();
            });
        }
        if (result && result.warning) {
            _showMcNotification(controller, {
                title: result.warning.title,
                message: result.warning.message,
                type: 'success',
            });
            return controller.reload().then(function () {
                controller._updateMcFgSerialScanUI();
            });
        }
        if (result && result.type === 'ir.actions.act_window') {
            return controller.do_action(result);
        }
        return controller.reload().then(function () {
            controller._updateMcFgSerialScanUI();
        });
    }

    function _isMcFgSerialForm(controller) {
        if (controller.$('.o_mc_fg_serial_scan_panel').length) {
            return true;
        }
        var record = controller.model.get(controller.handle);
        return record.model === 'single.line.mo2.head' &&
            _.some(controller.activeBarcode, function (ab) {
                return ab.commands && ab.commands.barcode === '_mcFgSerialBarcodeScan';
            });
    }

    function _getMcFormController(widget) {
        while (widget) {
            if (widget.modelName === 'single.line.mo2.head' && widget.mode !== undefined &&
                    widget._mcFgSerialBindScanButtons) {
                return widget;
            }
            widget = widget.getParent && widget.getParent();
        }
        return null;
    }

    FormRenderer.include({
        _renderView: function () {
            var self = this;
            return this._super.apply(this, arguments).then(function () {
                var controller = _getMcFormController(self.getParent());
                if (controller) {
                    controller._mcFgSerialBindScanButtons();
                    controller._updateMcFgSerialScanUI();
                }
            });
        },
    });

    FormController.include({
        custom_events: _.extend({}, FormController.prototype.custom_events, {
            mc_fg_serial_scan: '_onMcFgSerialScanEvent',
            mc_fg_serial_check_scan_mode: '_onMcFgSerialCheckScanMode',
        }),

        start: function () {
            var self = this;
            this._mcFgSerialScanMode = false;
            return this._super.apply(this, arguments).then(function () {
                self._mcFgSerialBindScanButtons();
                self._updateMcFgSerialScanUI();
            });
        },

        update: function () {
            var self = this;
            return this._super.apply(this, arguments).then(function () {
                self._mcFgSerialBindScanButtons();
                self._updateMcFgSerialScanUI();
            });
        },

        _setMode: function (mode, recordID) {
            var self = this;
            return this._super.apply(this, arguments).then(function () {
                if (self.modelName === 'single.line.mo2.head') {
                    self._mcFgSerialBindScanButtons();
                    self._updateMcFgSerialScanUI();
                }
            });
        },

        destroy: function () {
            this._mcFgSerialScanMode = false;
            if (this.$el) {
                this.$el.off('.mc_fg_serial_scan');
            }
            return this._super.apply(this, arguments);
        },

        _mcFgSerialBindScanButtons: function () {
            if (!this.$el || !this.$el.length) {
                return;
            }
            if (!this._boundMcFgSerialScanToggle) {
                this._boundMcFgSerialScanToggle = this._onMcFgSerialScanToggle.bind(this);
            }
            this.$el.off('click.mc_fg_serial_scan', this._boundMcFgSerialScanToggle);
            this.$el.on(
                'click.mc_fg_serial_scan',
                '.o_mc_fg_serial_start_scan, .o_mc_fg_serial_stop_scan',
                this._boundMcFgSerialScanToggle
            );
        },

        _mcFgSerialScanModeActive: function () {
            return !!this._mcFgSerialScanMode;
        },

        _onMcFgSerialCheckScanMode: function (event) {
            event.data.callback(this._mcFgSerialScanModeActive());
        },

        _notifyMcScanModeRequired: function () {
            _showMcNotification(this, {
                title: _t('Scan mode is off'),
                message: _t('Click Start Scanning before adding serials.'),
                type: 'warning',
            });
        },

        _onMcFgSerialScanToggle: function (event) {
            event.preventDefault();
            event.stopPropagation();
            var $target = $(event.currentTarget);
            if ($target.hasClass('o_mc_fg_serial_start_scan')) {
                this._mcFgSerialStartScanMode();
            } else if ($target.hasClass('o_mc_fg_serial_stop_scan')) {
                this._mcFgSerialStopScanMode();
            }
        },

        _mcFgSerialStartScanMode: function () {
            if (!this.$('.o_mc_fg_serial_scan_panel').length) {
                return;
            }
            var record = this.model.get(this.handle);
            if (!record.res_id) {
                this.do_warn(
                    _t('Save first'),
                    _t('Confirm the Material Conversion before scanning serials.')
                );
                return;
            }
            this._mcFgSerialScanMode = true;
            this._updateMcFgSerialScanUI();
            var $input = this.$('.o_mc_fg_serial_scan_input input');
            if ($input.length) {
                $input.focus();
            }
        },

        _mcFgSerialStopScanMode: function () {
            this._mcFgSerialScanMode = false;
            this._updateMcFgSerialScanUI();
        },

        _updateMcFgSerialScanUI: function () {
            if (!this.$el || !this.$el.length || !this.$('.o_mc_fg_serial_scan_panel').length) {
                return;
            }
            var active = this._mcFgSerialScanModeActive();
            this.$('.o_mc_fg_serial_scan_idle').toggleClass('o_hidden', active);
            this.$('.o_mc_fg_serial_scan_active').toggleClass('o_hidden', !active);
            this.$('.o_mc_fg_serial_scan_input input').prop('readonly', !active);
            this.$('.o_mc_fg_serial_scan_input input').attr(
                'placeholder',
                active ?
                    _t('Scan or type serial barcode, then press Enter') :
                    _t('Click Start Scanning to enable serial input')
            );
        },

        _barcodeScanned: function (barcode, target) {
            if (_isMcFgSerialForm(this)) {
                if (!this._mcFgSerialScanModeActive()) {
                    return Promise.resolve();
                }
                var self = this;
                return this.barcodeMutex.exec(function () {
                    return self._mcFgSerialBarcodeScan(barcode);
                });
            }
            return this._super.apply(this, arguments);
        },

        _onMcFgSerialScanEvent: function (event) {
            event.stopPropagation();
            if (!this._mcFgSerialScanModeActive()) {
                this._notifyMcScanModeRequired();
                return Promise.resolve();
            }
            var barcode = event.data.barcode;
            if (!barcode) {
                return Promise.resolve();
            }
            return this._mcFgSerialBarcodeScan(barcode);
        },

        _mcFgSerialBarcodeScan: function (barcode) {
            var self = this;
            var record = this.model.get(this.handle);
            if (record.model !== 'single.line.mo2.head') {
                return Promise.resolve();
            }
            if (!this._mcFgSerialScanModeActive()) {
                this._notifyMcScanModeRequired();
                return Promise.resolve();
            }
            if (!record.res_id) {
                this.do_warn(
                    _t('Save first'),
                    _t('Confirm the Material Conversion before scanning serials.')
                );
                return Promise.reject();
            }
            barcode = (barcode || '').replace(/[\n\r\t]+/g, '').trim();
            if (!barcode) {
                return Promise.resolve();
            }
            return this._rpc({
                model: 'single.line.mo2.head',
                method: 'action_add_fg_serial_barcode',
                args: [[record.res_id], barcode],
            }).then(function (result) {
                return _handleAddSerialResult(self, result);
            }).guardedCatch(function (reason) {
                if (reason.event) {
                    reason.event.preventDefault();
                }
                _showMcNotification(self, {
                    title: _t('Cannot add serial'),
                    message: _rpcErrorMessage(reason),
                    type: 'warning',
                });
            });
        },
    });

    var McFgSerialScanInput = basicFields.FieldChar.extend({
        className: 'o_mc_fg_serial_scan_input',

        events: _.extend({}, basicFields.FieldChar.prototype.events, {
            keydown: '_onScanInputKeydown',
        }),

        init: function () {
            this._super.apply(this, arguments);
            this.trigger_up('activeBarcode', {
                name: '_barcode_scanned',
                commands: {
                    barcode: '_mcFgSerialBarcodeScan',
                },
            });
        },

        _renderEdit: function () {
            var def = this._super.apply(this, arguments);
            if (this.$input) {
                this.$input.attr({
                    placeholder: _t('Click Start Scanning to enable serial input'),
                    autocomplete: 'off',
                });
            }
            return def;
        },

        _renderReadonly: function () {
            return this._renderEdit();
        },

        _onScanInputKeydown: function (event) {
            if (event.which !== 13) {
                return;
            }
            event.preventDefault();
            event.stopPropagation();
            var scanModeActive = false;
            this.trigger_up('mc_fg_serial_check_scan_mode', {
                callback: function (active) {
                    scanModeActive = active;
                },
            });
            if (!scanModeActive) {
                this.do_warn(_t('Scan mode is off'), _t('Click Start Scanning before adding serials.'));
                return;
            }
            var barcode = (this.$input.val() || '').trim();
            if (!barcode) {
                return;
            }
            this.$input.val('');
            this.trigger_up('mc_fg_serial_scan', {barcode: barcode});
        },
    });

    var McFgSerialBarcodeListener = AbstractField.extend({
        init: function () {
            this._super.apply(this, arguments);
            this.trigger_up('activeBarcode', {
                name: '_barcode_scanned',
                commands: {
                    barcode: '_mcFgSerialBarcodeScan',
                },
            });
        },
    });

    fieldRegistry.add('mc_fg_serial_scan_input', McFgSerialScanInput);
    fieldRegistry.add('mc_fg_serial_barcode_handler', McFgSerialBarcodeListener);

    return {
        McFgSerialScanInput: McFgSerialScanInput,
        McFgSerialBarcodeListener: McFgSerialBarcodeListener,
    };
});

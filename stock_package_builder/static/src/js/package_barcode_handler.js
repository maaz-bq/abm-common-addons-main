odoo.define('stock_package_builder.barcode_handler', function (require) {
    "use strict";

    var AbstractField = require('web.AbstractField');
    var basicFields = require('web.basic_fields');
    var FormController = require('web.FormController');
    var ListRenderer = require('web.ListRenderer');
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
        return _t('Could not add the serial to this package.');
    }

    function _showBuilderNotification(controller, params) {
        controller.displayNotification(params);
    }

    function _handleAddSerialResult(controller, result) {
        if (result && result.tag === 'display_notification') {
            _showBuilderNotification(controller, result.params);
            return controller.reload().then(function () {
                controller._updatePackageBuilderScanUI();
            });
        }
        if (result && result.warning) {
            _showBuilderNotification(controller, {
                title: result.warning.title,
                message: result.warning.message,
                type: 'success',
            });
            return controller.reload().then(function () {
                controller._updatePackageBuilderScanUI();
            });
        }
        if (result && result.type === 'ir.actions.act_window') {
            return controller.do_action(result);
        }
        return controller.reload().then(function () {
            controller._updatePackageBuilderScanUI();
        });
    }

    function _isPackageBuilderForm(controller) {
        if (controller.$('.o_package_builder_scan_panel').length) {
            return true;
        }
        var record = controller.model.get(controller.handle);
        return record.model === 'stock.quant.package' &&
            _.some(controller.activeBarcode, function (ab) {
                return ab.commands && ab.commands.barcode === '_packageBuilderBarcodeScan';
            });
    }

    function _getPackageFormController(widget) {
        while (widget) {
            if (widget.modelName === 'stock.quant.package' && widget.mode !== undefined &&
                    widget.saveRecord) {
                return widget;
            }
            widget = widget.getParent && widget.getParent();
        }
        return null;
    }

    ListRenderer.include({
        _renderButton: function (record, node) {
            var $button = this._super.apply(this, arguments);
            if (node.attrs.name === 'action_remove_from_package') {
                var formController = _getPackageFormController(this.getParent());
                if (formController && formController.mode === 'readonly') {
                    $button.addClass('o_hidden');
                }
            }
            return $button;
        },
    });

    FormController.include({
        custom_events: _.extend({}, FormController.prototype.custom_events, {
            package_builder_scan: '_onPackageBuilderScanEvent',
            package_builder_check_scan_mode: '_onPackageBuilderCheckScanMode',
        }),

        /**
         * Package content changes (remove serial) require Edit mode, like
         * build_location_id and other header fields.
         */
        _onButtonClicked: function (ev) {
            var attrs = ev.data.attrs;
            if (attrs.name === 'action_remove_from_package' && this.mode === 'readonly') {
                this.do_warn(
                    _t('Readonly'),
                    _t('Click Edit on the package before removing serials from it.')
                );
                return;
            }
            return this._super.apply(this, arguments);
        },

        _setMode: function (mode, recordID) {
            var self = this;
            return this._super.apply(this, arguments).then(function () {
                if (self.modelName === 'stock.quant.package') {
                    self._updatePackageRemoveButtons();
                }
            });
        },

        _updatePackageRemoveButtons: function () {
            if (!this.$el || !this.$el.length) {
                return;
            }
            var hide = this.mode === 'readonly';
            this.$el.find('button[name="action_remove_from_package"]')
                .toggleClass('o_hidden', hide);
        },

        start: function () {
            var self = this;
            this._packageBuilderScanMode = false;
            return this._super.apply(this, arguments).then(function () {
                self._packageBuilderBindScanButtons();
                self._updatePackageBuilderScanUI();
                if (self.modelName === 'stock.quant.package') {
                    self._updatePackageRemoveButtons();
                }
            });
        },

        update: function () {
            var self = this;
            return this._super.apply(this, arguments).then(function () {
                self._packageBuilderBindScanButtons();
                self._updatePackageBuilderScanUI();
                if (self.modelName === 'stock.quant.package') {
                    self._updatePackageRemoveButtons();
                }
            });
        },

        destroy: function () {
            this._packageBuilderScanMode = false;
            if (this.$el) {
                this.$el.off('.package_builder_scan');
            }
            return this._super.apply(this, arguments);
        },

        _packageBuilderBindScanButtons: function () {
            if (!this.$el || !this.$el.length) {
                return;
            }
            this.$el.off('click.package_builder_scan');
            this.$el.on(
                'click.package_builder_scan',
                '.o_package_builder_start_scan, .o_package_builder_stop_scan',
                this._onPackageBuilderScanToggle.bind(this)
            );
        },

        _packageBuilderScanModeActive: function () {
            return !!this._packageBuilderScanMode;
        },

        _onPackageBuilderCheckScanMode: function (event) {
            event.data.callback(this._packageBuilderScanModeActive());
        },

        _notifyScanModeRequired: function () {
            _showBuilderNotification(this, {
                title: _t('Scan mode is off'),
                message: _t('Click Start Scanning before adding serials.'),
                type: 'warning',
            });
        },

        _onPackageBuilderScanToggle: function (event) {
            event.preventDefault();
            event.stopPropagation();
            var $target = $(event.currentTarget);
            if ($target.hasClass('o_package_builder_start_scan')) {
                this._packageBuilderStartScanMode();
            } else if ($target.hasClass('o_package_builder_stop_scan')) {
                this._packageBuilderStopScanMode();
            }
        },

        _packageBuilderStartScanMode: function () {
            if (!this.$('.o_package_builder_scan_panel').length) {
                return;
            }
            var record = this.model.get(this.handle);
            if (!record.res_id) {
                this.do_warn(
                    _t('Save the package first'),
                    _t('Set the reference and packing location, then save, before scanning.')
                );
                return;
            }
            this._packageBuilderScanMode = true;
            this._updatePackageBuilderScanUI();
            var $input = this.$('.o_package_builder_scan_input input');
            if ($input.length) {
                $input.focus();
            }
        },

        _packageBuilderStopScanMode: function () {
            this._packageBuilderScanMode = false;
            this._updatePackageBuilderScanUI();
        },

        _updatePackageBuilderScanUI: function () {
            if (!this.$el || !this.$el.length || !this.$('.o_package_builder_scan_panel').length) {
                return;
            }
            var active = this._packageBuilderScanModeActive();
            this.$('.o_package_builder_scan_idle').toggleClass('o_hidden', active);
            this.$('.o_package_builder_scan_active').toggleClass('o_hidden', !active);
            this.$('.o_package_builder_scan_input input').prop('readonly', !active);
            this.$('.o_package_builder_scan_input input').attr(
                'placeholder',
                active ?
                    _t('Scan or type serial barcode, then press Enter') :
                    _t('Click Start Scanning to enable serial input')
            );
        },

        _barcodeScanned: function (barcode, target) {
            if (_isPackageBuilderForm(this)) {
                if (!this._packageBuilderScanModeActive()) {
                    return Promise.resolve();
                }
                var self = this;
                return this.barcodeMutex.exec(function () {
                    return self._packageBuilderBarcodeScan(barcode);
                });
            }
            return this._super.apply(this, arguments);
        },

        _onPackageBuilderScanEvent: function (event) {
            event.stopPropagation();
            if (!this._packageBuilderScanModeActive()) {
                this._notifyScanModeRequired();
                return Promise.resolve();
            }
            var barcode = event.data.barcode;
            if (!barcode) {
                return Promise.resolve();
            }
            return this._packageBuilderBarcodeScan(barcode);
        },

        _packageBuilderBarcodeScan: function (barcode) {
            var self = this;
            var record = this.model.get(this.handle);
            if (record.model !== 'stock.quant.package') {
                return Promise.resolve();
            }
            if (!this._packageBuilderScanModeActive()) {
                this._notifyScanModeRequired();
                return Promise.resolve();
            }
            if (!record.res_id) {
                this.do_warn(
                    _t('Save the package first'),
                    _t('Set the reference and packing location, then save, before scanning.')
                );
                return Promise.reject();
            }
            barcode = (barcode || '').replace(/[\n\r\t]+/g, '').trim();
            if (!barcode) {
                return Promise.resolve();
            }
            return this._rpc({
                model: 'stock.quant.package',
                method: 'action_add_serial_barcode',
                args: [[record.res_id], barcode],
            }).then(function (result) {
                return _handleAddSerialResult(self, result);
            }).guardedCatch(function (reason) {
                if (reason.event) {
                    reason.event.preventDefault();
                }
                _showBuilderNotification(self, {
                    title: _t('Cannot add serial'),
                    message: _rpcErrorMessage(reason),
                    type: 'warning',
                });
            });
        },
    });

    var PackageBuilderScanInput = basicFields.FieldChar.extend({
        className: 'o_package_builder_scan_input',

        events: _.extend({}, basicFields.FieldChar.prototype.events, {
            keydown: '_onScanInputKeydown',
        }),

        init: function () {
            this._super.apply(this, arguments);
            this.trigger_up('activeBarcode', {
                name: '_barcode_scanned',
                commands: {
                    barcode: '_packageBuilderBarcodeScan',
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
            this.trigger_up('package_builder_check_scan_mode', {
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
            this.trigger_up('package_builder_scan', {barcode: barcode});
        },
    });

    var PackageBuilderBarcodeListener = AbstractField.extend({
        init: function () {
            this._super.apply(this, arguments);
            this.trigger_up('activeBarcode', {
                name: '_barcode_scanned',
                commands: {
                    barcode: '_packageBuilderBarcodeScan',
                },
            });
        },
    });

    fieldRegistry.add('package_builder_scan_input', PackageBuilderScanInput);
    fieldRegistry.add('package_builder_barcode_handler', PackageBuilderBarcodeListener);

    return {
        PackageBuilderScanInput: PackageBuilderScanInput,
        PackageBuilderBarcodeListener: PackageBuilderBarcodeListener,
    };
});

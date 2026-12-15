odoo.define('stock_barcode_manual_serial.picking_client_action', function (require) {
'use strict';

var core = require('web.core');
var PickingClientAction = require('stock_barcode.picking_client_action');

require('stock_barcode_manual_serial.LinesWidget');

var _t = core._t;

// Must match MANUAL_SERIAL_SCAN_OPERATION_CODES in stock_picking_type.py
var MANUAL_SERIAL_SCAN_PICKING_CODES = ['internal', 'outgoing', 'incoming'];
// Internal & delivery: skip source-location scan, scan serials from stock.
var MANUAL_SERIAL_SOURCE_PRESET_CODES = ['internal', 'outgoing'];

PickingClientAction.include({
    custom_events: _.extend({}, PickingClientAction.prototype.custom_events, {
        clear_scan_line: '_onClearScanLine',
    }),

    /**
     * Manual scan mode on supported operation types uses move_line_nosuggest_ids
     * so operators scan each serial into an empty grid.
     */
    _getBarcodeMoveLineField: function () {
        if (this.currentState && this.currentState.barcode_move_line_field) {
            return this.currentState.barcode_move_line_field;
        }
        if (this._isManualSerialBarcode()) {
            return 'move_line_nosuggest_ids';
        }
        return 'move_line_ids';
    },

    _getWriteableFields: function () {
        var fields = this._super.apply(this, arguments);
        if (this._isManualSerialBarcode()) {
            fields = fields.concat(['package_id']);
        }
        return fields;
    },

    _usesManualPackageScan: function () {
        return this._usesManualSerialSourcePreset();
    },

    _setManualBarcodePackageScan: function (pkg, serialCount) {
        this.manualBarcodePackageScan = {
            id: pkg.id,
            display_name: pkg.display_name,
            serial_count: serialCount,
        };
        if (this.currentState) {
            this.currentState.manual_barcode_package_id = [pkg.id, pkg.display_name];
            this.currentState.manual_barcode_package_serial_count = serialCount;
        }
    },

    _clearManualBarcodePackageScan: function () {
        this.manualBarcodePackageScan = false;
        if (this.currentState) {
            this.currentState.manual_barcode_package_id = false;
            this.currentState.manual_barcode_package_serial_count = 0;
        }
    },

    _getManualBarcodePackageScanExpectation: function () {
        if (this.manualBarcodePackageScan) {
            return this.manualBarcodePackageScan;
        }
        if (this.currentState && this.currentState.manual_barcode_package_id) {
            return {
                id: this.currentState.manual_barcode_package_id[0],
                display_name: this.currentState.manual_barcode_package_id[1],
                serial_count: this.currentState.manual_barcode_package_serial_count,
            };
        }
        return null;
    },

    _countFilledSerialScanLines: function (state) {
        state = state || this.currentState;
        return _.filter(this._getLines(state), function (line) {
            if (!line.product_id || line.product_id.tracking !== 'serial') {
                return false;
            }
            return Boolean(line.lot_id || line.lot_name);
        }).length;
    },

    _checkPartialPackageScansForValidate: function () {
        if (!this._usesManualPackageScan()) {
            return null;
        }
        var expectation = this._getManualBarcodePackageScanExpectation();
        if (!expectation) {
            return null;
        }
        var filledCount = this._countFilledSerialScanLines(this.currentState);
        if (filledCount !== expectation.serial_count) {
            return _.str.sprintf(
                _t('Package "%s" was scanned with %s serial(s), but only %s are on '
                    + 'this transfer. Partial package picks are not allowed. Clear all '
                    + 'scans from this package and scan again (full package or individual '
                    + 'serials).'),
                expectation.display_name,
                expectation.serial_count,
                filledCount
            );
        }
        return null;
    },

    _validate: function () {
        var validationError = this._checkPartialPackageScansForValidate();
        if (validationError) {
            this.do_warn(_t('Warning'), validationError);
            return;
        }
        return this._super.apply(this, arguments);
    },

    _isManualSerialBarcode: function () {
        return Boolean(
            this.currentState &&
            (this.currentState.manual_serial_scan ||
                this.currentState.serial_assignment_mode === 'manual') &&
            MANUAL_SERIAL_SCAN_PICKING_CODES.indexOf(
                this.currentState.picking_type_code
            ) !== -1
        );
    },

    /**
     * Internal & delivery: preset source location and go straight to serial scan.
     * Receipt uses manual grid too but follows the standard receipt location flow.
     */
    _usesManualSerialSourcePreset: function () {
        return this._isManualSerialBarcode() &&
            MANUAL_SERIAL_SOURCE_PRESET_CODES.indexOf(
                this.currentState.picking_type_code
            ) !== -1;
    },

    _isManualReceiptBarcode: function () {
        return Boolean(
            this._isManualSerialBarcode() &&
            this.currentState.picking_type_code === 'incoming'
        );
    },

    /**
     * Receipt lines already carry the product; resolve it when no prior scan exists.
     */
    _getManualReceiptScanProduct: function () {
        var productIds = _.uniq(_.compact(_.map(
            this._getLines(this.currentState),
            function (line) {
                return line.product_id && line.product_id.id;
            }
        )));
        if (productIds.length !== 1) {
            return false;
        }
        var line = _.find(this._getLines(this.currentState), function (l) {
            return l.product_id && l.product_id.id === productIds[0];
        });
        return line && line.product_id ? line.product_id : false;
    },

    _getManualReceiptDuplicateSerialMessage: function (params) {
        if (!this._isManualReceiptBarcode()) {
            return null;
        }
        if (!params.lot_id && !params.lot_name) {
            return null;
        }
        // lot_id is only set when linking an existing lot at scan time (forbidden).
        // Validation assigns lot_id from a scanned lot_name — handled server-side.
        if (params.lot_id && !params.lot_name) {
            return _.str.sprintf(
                _t('Serial number "%s" already exists in the system. Scan a new serial label.'),
                params.lot_name || ''
            );
        }
        return null;
    },

    /**
     * Manual receipt: only accept new serial labels, never link existing lots.
     * Internal & delivery: if lot lookup fails, try package scan (same as
     * _step_product) so package and serial work in any order.
     *
     * @override
     */
    _step_lot: async function (barcode, linesActions) {
        if (this._isManualReceiptBarcode()) {
            var existingLots = await this._rpc({
                model: 'stock.production.lot',
                method: 'search_read',
                args: [[['name', '=', barcode]]],
                kwargs: {fields: ['id']},
            });
            if (existingLots.length) {
                return Promise.reject(_.str.sprintf(
                    _t('Serial number "%s" already exists in the system. Scan a new serial label.'),
                    barcode
                ));
            }
            var existingPackages = await this._rpc({
                model: 'stock.quant.package',
                method: 'search_read',
                domain: [['name', '=', barcode]],
                fields: ['display_name'],
                limit: 1,
            });
            if (existingPackages.length) {
                return Promise.reject(_.str.sprintf(
                    _t('Package "%s" already exists. Scan individual serial labels to receive goods.'),
                    existingPackages[0].display_name
                ));
            }
            var product = this._getManualReceiptScanProduct();
            if (!product || product.tracking === 'none') {
                return Promise.reject(_t(
                    'This receipt has no serial-tracked product to receive. '
                    + 'Add the product first, then scan serial labels.'
                ));
            }
            this.currentStep = 'lot';
            var self = this;
            if (product.tracking === 'serial' && this._lot_name_used(product, barcode)) {
                return Promise.reject(_t('The scanned serial number is already used.'));
            }
            var res;
            try {
                res = this._incrementLines({
                    product: product,
                    barcode: product.barcode,
                    lot_name: barcode,
                });
            } catch (errorMessage) {
                return Promise.reject(errorMessage);
            }
            if (res.isNewLine) {
                self.scannedLines.push(res.lineDescription.virtual_id);
                linesActions.push([
                    self.linesWidget.addProduct,
                    [res.lineDescription, self.actionParams.model],
                ]);
            } else {
                if (self.scannedLines.indexOf(res.lineDescription.id) === -1) {
                    self.scannedLines.push(
                        res.lineDescription.id || res.lineDescription.virtual_id
                    );
                }
                linesActions.push([
                    self.linesWidget.incrementProduct,
                    [res.id || res.virtualId, 1, self.actionParams.model],
                ]);
                linesActions.push([
                    self.linesWidget.setLotName,
                    [res.id || res.virtualId, barcode],
                ]);
            }
            return Promise.resolve({linesActions: linesActions});
        }
        if (this._usesManualSerialSourcePreset()) {
            var selfLot = this;
            var _superStepLot = this._super.bind(this);
            return this._step_package(barcode, linesActions).catch(function (packageError) {
                if (packageError) {
                    return Promise.reject(packageError);
                }
                return selfLot._ensureManualSerialAvailableAtSource(barcode).then(function () {
                    return _superStepLot(barcode, linesActions);
                });
            });
        }
        return this._super.apply(this, arguments);
    },

    /**
     * Reject serials that exist elsewhere but have no on-hand qty at source.
     * Product / unknown barcodes fall through to the standard lot step.
     */
    _ensureManualSerialAvailableAtSource: function (barcode) {
        var self = this;
        if (!this._usesManualSerialSourcePreset()) {
            return Promise.resolve();
        }
        if (this.locationsByBarcode && this.locationsByBarcode[barcode]) {
            return Promise.resolve();
        }
        var sourceLocationId = this._getManualPackageSourceLocationId();
        if (!sourceLocationId) {
            return Promise.resolve();
        }
        return this._isProduct(barcode).then(function (product) {
            if (product) {
                return;
            }
            return self._rpc({
                model: 'stock.production.lot',
                method: 'search_read',
                domain: [['name', '=', barcode]],
                fields: ['id', 'name'],
                limit: 1,
            }).then(function (lots) {
                if (!lots.length) {
                    return;
                }
                return self._rpc({
                    model: 'stock.quant',
                    method: 'search_count',
                    args: [[
                        ['lot_id', '=', lots[0].id],
                        ['location_id', 'child_of', sourceLocationId],
                        ['quantity', '>', 0],
                    ]],
                }).then(function (count) {
                    if (!count) {
                        return Promise.reject(_.str.sprintf(
                            _t('Serial "%s" is not available in this location.'),
                            barcode
                        ));
                    }
                });
            });
        });
    },

    /**
     * Manual receipt: preset vendor location and accept serial scans on the first barcode.
     *
     * @override
     */
    _step_source: function (barcode, linesActions) {
        var self = this;
        if (!this._isManualReceiptBarcode()) {
            return this._super.apply(this, arguments);
        }
        if (!this.scanned_location && this.currentState.location_id) {
            this.scanned_location = {
                id: this.currentState.location_id.id,
                display_name: this.currentState.location_id.display_name,
            };
            linesActions.push([this.linesWidget.highlightLocation, [true]]);
            if (this.actionParams.model === 'stock.picking') {
                linesActions.push([this.linesWidget.highlightDestinationLocation, [false]]);
            }
        }
        return this._step_lot(barcode, linesActions).then(function (res) {
            return Promise.resolve(res);
        }).catch(function (errorMessage) {
            if (errorMessage) {
                return Promise.reject(errorMessage);
            }
            return self._step_product(barcode, linesActions);
        });
    },

    /**
     * Manual receipt / internal / delivery: route non-product barcodes through
     * _step_lot only (package-first + serial). Avoids the standard
     * _step_product fallback that swallows lot errors and shows a misleading
     * "scan destination" message when scannedLines is non-empty.
     *
     * @override
     */
    _step_product: function (barcode, linesActions) {
        var self = this;
        if (this._isManualReceiptBarcode() || this._usesManualSerialSourcePreset()) {
            var _superStepProduct = this._super.bind(this);
            return this._isProduct(barcode).then(function (product) {
                if (product) {
                    return _superStepProduct(barcode, linesActions);
                }
                return self._step_lot(barcode, linesActions).then(function (res) {
                    return Promise.resolve({linesActions: res.linesActions});
                });
            });
        }
        return this._super.apply(this, arguments);
    },

    _getManualPackageSourceLocationId: function () {
        if (this.scanned_location) {
            return this.scanned_location.id;
        }
        if (this.currentState.location_id) {
            return this.currentState.location_id.id;
        }
        return false;
    },

    /**
     * @override
     */
    _getReadProductAndPackageKwargs: function (lotIds, fetchProduct) {
        var kwargs = this._super.apply(this, arguments);
        if (this._usesManualSerialSourcePreset()) {
            var sourceLocationId = this._getManualPackageSourceLocationId();
            if (sourceLocationId) {
                kwargs.location_id = sourceLocationId;
            }
        }
        return kwargs;
    },

    /**
     * Find package contents by quant lookup (not package.location_id, which can
     * be empty after the first scan while quants still reference the package).
     */
    _fetchManualPackageQuantsAtSource: function (barcode, sourceLocationId) {
        return this._rpc({
            model: 'stock.quant',
            method: 'search_read',
            domain: [
                ['package_id.name', '=', barcode],
                ['location_id', 'child_of', sourceLocationId],
                ['quantity', '>', 0],
            ],
            fields: ['product_id', 'lot_id', 'quantity', 'package_id'],
        });
    },

    /**
     * Internal & delivery, manual mode: scanning a physical package
     * (stock.quant.package) fills the empty serial slots with the serials it
     * contains, instead of letting the native "move entire packages" flow
     * create parallel move lines. Behaviour:
     *   - Partial packages are rejected (whole scan fails, nothing filled).
     *   - Filled lines keep result_package_id so the box ships intact.
     *   - Receipts keep native/serial-label behaviour (handled elsewhere).
     *
     * @override
     */
    _step_package: function (barcode, linesActions) {
        var self = this;
        if (!this._isManualSerialBarcode() ||
            MANUAL_SERIAL_SOURCE_PRESET_CODES.indexOf(
                this.currentState.picking_type_code
            ) === -1) {
            return this._super.apply(this, arguments);
        }
        if (!this.groups.group_tracking_lot) {
            return this._super.apply(this, arguments);
        }
        // A destination-location barcode is not a package scan.
        if (this.locationsByBarcode[barcode]) {
            return Promise.reject();
        }
        var sourceLocationId = this._getManualPackageSourceLocationId();
        if (!sourceLocationId) {
            return Promise.reject();
        }
        return this._fetchManualPackageQuantsAtSource(barcode, sourceLocationId).then(function (quants) {
            if (!quants.length) {
                return self._rpc({
                    model: 'stock.quant.package',
                    method: 'search_read',
                    domain: [['name', '=', barcode]],
                    fields: ['display_name'],
                    limit: 1,
                }).then(function (packages) {
                    if (packages.length) {
                        return Promise.reject(_.str.sprintf(
                            _t('Package "%s" has no available stock at the source location.'),
                            packages[0].display_name
                        ));
                    }
                    return Promise.reject();
                });
            }
            var pkg = {
                id: quants[0].package_id[0],
                display_name: quants[0].package_id[1],
            };
            var productIds = _.uniq(_.map(quants, function (q) {
                return q.product_id[0];
            }));
            return self._rpc({
                model: 'product.product',
                method: 'read',
                args: [productIds, ['barcode', 'display_name', 'uom_id', 'tracking']],
            }).then(function (productList) {
                var products = {};
                _.each(productList, function (p) {
                    products[p.id] = p;
                });
                return self._manualPackageScan(pkg, quants, products, linesActions);
            });
        });
    },

    /**
     * Return true if a serial (by lot id or name) is already present on a
     * filled line of the current transfer.
     */
    _manualSerialAlreadyOnTransfer: function (productId, lotId, lotName) {
        return _.some(this._getLines(this.currentState), function (line) {
            if (!line.product_id || line.product_id.id !== productId) {
                return false;
            }
            var byId = lotId && line.lot_id && line.lot_id[0] === lotId;
            var byName = lotName && line.lot_name && line.lot_name === lotName;
            return Boolean(byId || byName);
        });
    },

    /**
     * Validate a package scan up-front. Returns an error string (reject the
     * whole scan) or null when the package can be applied in full.
     */
    _manualPackageScanValidate: function (pkg, quants, products) {
        var self = this;
        var byProduct = {};
        var i;
        for (i = 0; i < quants.length; i++) {
            var q = quants[i];
            if (!q.quantity) {
                continue;
            }
            if (!q.lot_id) {
                return _.str.sprintf(
                    _t('Package "%s" contains items without a serial/lot. '
                        + 'Manual scan supports serial/lot packages only.'),
                    pkg.display_name
                );
            }
            var pid = q.product_id[0];
            (byProduct[pid] = byProduct[pid] || []).push(q);
        }
        if (_.isEmpty(byProduct)) {
            return _.str.sprintf(
                _t('Package "%s" is empty.'), pkg.display_name
            );
        }
        // Reject a package already (partly) scanned on this transfer.
        var alreadyScanned = _.some(self._getLines(self.currentState), function (line) {
            var samePackage = (
                (line.result_package_id && line.result_package_id[0] === pkg.id) ||
                (line.package_id && line.package_id[0] === pkg.id)
            );
            return samePackage && (line.lot_id || line.lot_name);
        });
        if (alreadyScanned) {
            return _.str.sprintf(
                _t('Package "%s" is already scanned.'), pkg.display_name
            );
        }
        for (var pidStr in byProduct) {
            if (!byProduct.hasOwnProperty(pidStr)) {
                continue;
            }
            var productId = parseInt(pidStr, 10);
            var product = products[productId];
            var productName = (product && product.display_name) || '';
            if (!self._isProductOnTransfer(productId)) {
                return _.str.sprintf(
                    _t('The package contains "%s", which is not on this transfer. '
                        + 'Only scan packages whose products are listed on the transfer.'),
                    productName
                );
            }
            var boxQuants = byProduct[pidStr];
            for (i = 0; i < boxQuants.length; i++) {
                var lot = boxQuants[i].lot_id;
                if (self._manualSerialAlreadyOnTransfer(productId, lot[0], lot[1])) {
                    return _.str.sprintf(
                        _t('Serial number "%s" from the package is already on this transfer.'),
                        lot[1]
                    );
                }
            }
            var demand = self._getProductScanDemand(productId);
            var filled = self._countFilledProductScanLines(productId);
            var boxCount = boxQuants.length;
            if (filled + boxCount > demand) {
                return _.str.sprintf(
                    _t('Package "%s" holds %s unit(s) of "%s" but only %s more can be '
                        + 'added to this transfer. Partial package scans are not allowed.'),
                    pkg.display_name,
                    boxCount,
                    productName,
                    Math.max(0, demand - filled)
                );
            }
        }
        return null;
    },

    /**
     * Fill the serial slots from a validated package scan. Each contained
     * serial is applied through the normal manual serial path so the empty
     * slots are reused (no duplicate lines), and the package reference is
     * preserved on every filled line.
     */
    _manualPackageScan: function (pkg, quants, products, linesActions) {
        var self = this;
        var validationError = this._manualPackageScanValidate(pkg, quants, products);
        if (validationError) {
            return Promise.reject(validationError);
        }
        var serialCount = _.filter(quants, function (quant) {
            return quant.quantity && quant.lot_id;
        }).length;
        this._setManualBarcodePackageScan(pkg, serialCount);
        var packageRef = [pkg.id, pkg.display_name];
        _.each(quants, function (quant) {
            if (!quant.quantity || !quant.lot_id) {
                return;
            }
            var product = _.clone(products[quant.product_id[0]]);
            product.qty = 1;
            var res = self._incrementLines({
                product: product,
                barcode: product.barcode,
                lot_id: quant.lot_id[0],
                lot_name: quant.lot_id[1],
            });
            // Preserve the package on the filled line so the box ships intact.
            res.lineDescription.package_id = packageRef;
            res.lineDescription.result_package_id = packageRef;
            if (res.isNewLine) {
                self.scannedLines.push(res.lineDescription.virtual_id);
                linesActions.push([
                    self.linesWidget.addProduct,
                    [res.lineDescription, self.actionParams.model],
                ]);
            } else {
                if (self.scannedLines.indexOf(res.lineDescription.id) === -1) {
                    self.scannedLines.push(
                        res.lineDescription.id || res.lineDescription.virtual_id
                    );
                }
                linesActions.push([
                    self.linesWidget.incrementProduct,
                    [res.id || res.virtualId, 1, self.actionParams.model],
                ]);
                linesActions.push([
                    self.linesWidget.setLotName,
                    [res.id || res.virtualId, quant.lot_id[1]],
                ]);
            }
        });
        this.lastScannedPackage = pkg.display_name;
        this.currentStep = 'lot';
        return Promise.resolve({linesActions: linesActions});
    },

    /**
     * Odoo's _makePages reads this.pages[0] before pages are built. If
     * scanned_location is preset (manual internal), that crashes. Temporarily
     * clear it for the first build, then restore it.
     */
    _makePages: function () {
        var pendingLocation = this.scanned_location;
        var existingPage = this.pages && this.pages[this.currentPageIndex];
        if (pendingLocation && !existingPage) {
            this.scanned_location = undefined;
        }
        var pages;
        try {
            pages = this._super.apply(this, arguments);
        } finally {
            if (pendingLocation && !existingPage) {
                this.scanned_location = pendingLocation;
            }
        }
        return pages;
    },

    start: function () {
        var self = this;
        return this._super.apply(this, arguments).then(function () {
            if ((self._isManualReceiptBarcode() || self._usesManualSerialSourcePreset()) &&
                self.currentState.location_id) {
                self.scanned_location = {
                    id: self.currentState.location_id.id,
                    display_name: self.currentState.location_id.display_name,
                };
                if (self._isManualReceiptBarcode()) {
                    self.currentStep = 'lot';
                } else {
                    self.currentStep = 'product';
                }
                if (self.linesWidget) {
                    if (!self._isManualReceiptBarcode()) {
                        self.linesWidget.$('.o_barcode_summary_location_src').toggleClass(
                            'o_barcode_summary_location_highlight', true);
                    }
                    if (self.linesWidget.requireLotNumber) {
                        self.linesWidget._toggleScanMessage('scan_lot');
                    } else {
                        self.linesWidget._toggleScanMessage('scan_products');
                    }
                }
                return;
            }
            if (self._isManualSerialBarcode() && self.linesWidget) {
                if (self.linesWidget.requireLotNumber) {
                    self.linesWidget._toggleScanMessage('scan_lot');
                } else {
                    self.linesWidget._toggleScanMessage('scan_products');
                }
            }
        });
    },

    _normalizeLineKey: function (idOrVirtualId) {
        if (typeof idOrVirtualId === 'string' && /^\d+$/.test(idOrVirtualId)) {
            return parseInt(idOrVirtualId, 10);
        }
        return idOrVirtualId;
    },

    _findBarcodeLine: function (idOrVirtualId) {
        var matchId = this._normalizeLineKey(idOrVirtualId);
        return _.find(this._getLines(this.currentState), function (line) {
            if (line.id && (line.id === matchId || line.id === idOrVirtualId)) {
                return true;
            }
            if (line.virtual_id !== undefined && (
                line.virtual_id === idOrVirtualId ||
                String(line.virtual_id) === String(idOrVirtualId)
            )) {
                return true;
            }
            return false;
        });
    },

    _countProductScanLines: function (productId, state) {
        return _.filter(this._getLines(state), function (line) {
            return line.product_id && line.product_id.id === productId;
        }).length;
    },

    _getProductScanDemand: function (productId) {
        var initialLines = _.filter(this._getLines(this.initialState), function (line) {
            return line.product_id && line.product_id.id === productId;
        });
        if (initialLines.length) {
            return initialLines.length;
        }
        return this._countProductScanLines(productId, this.currentState);
    },

    _countFilledProductScanLines: function (productId) {
        return _.filter(this._getLines(this.currentState), function (line) {
            if (!line.product_id || line.product_id.id !== productId) {
                return false;
            }
            if (line.product_id.tracking === 'serial') {
                return Boolean(line.lot_id || line.lot_name);
            }
            return Boolean(line.lot_id || line.lot_name || line.qty_done > 0);
        }).length;
    },

    _isProductOnTransfer: function (productId) {
        return _.some(this._getLines(this.initialState), function (line) {
            return line.product_id && line.product_id.id === productId;
        });
    },

    _getManualSerialWrongProductMessage: function (params) {
        if (!this._isManualSerialBarcode()) {
            return null;
        }
        var product = params.product;
        if (!product) {
            return null;
        }
        if (!params.lot_id && !params.lot_name) {
            return null;
        }
        if (this._isProductOnTransfer(product.id)) {
            return null;
        }
        return _.str.sprintf(
            _t('The scanned serial belongs to "%s", which is not on this transfer. '
                + 'Only scan serials for products listed on the transfer.'),
            product.display_name || ''
        );
    },

    _getManualSerialOverScanMessage: function (params) {
        if (!this._isManualSerialBarcode()) {
            return null;
        }
        var product = params.product;
        if (!product || product.tracking !== 'serial') {
            return null;
        }
        if (!params.lot_id && !params.lot_name) {
            return null;
        }
        var productId = product.id;
        var demand = this._getProductScanDemand(productId);
        var filled = this._countFilledProductScanLines(productId);
        if (filled < demand) {
            return null;
        }
        var candidate = this._findCandidateLineToIncrement(params);
        if (!candidate) {
            return _.str.sprintf(
                _t('Cannot scan more serial numbers for "%s". Required quantity is %s.'),
                product.display_name || '',
                demand
            );
        }
        if (candidate.qty_done > 0 && (candidate.lot_id || candidate.lot_name)) {
            return _.str.sprintf(
                _t('Cannot scan more serial numbers for "%s". Required quantity is %s.'),
                product.display_name || '',
                demand
            );
        }
        return null;
    },

    _getManualSerialInPackageMessage: function (params) {
        if (!this._usesManualSerialSourcePreset()) {
            return null;
        }
        if (!params.lot_id && !params.lot_name) {
            return null;
        }
        if (!params.package_id || !params.package_id[1]) {
            return null;
        }
        return _.str.sprintf(
            _t('Serial "%s" is inside package "%s". Unpack the package or scan the package barcode.'),
            params.lot_name || '',
            params.package_id[1]
        );
    },

    /**
     * @override
     */
    _incrementLines: function (params) {
        var wrongProductMessage = this._getManualSerialWrongProductMessage(params);
        if (wrongProductMessage) {
            throw wrongProductMessage;
        }
        var duplicateReceiptMessage = this._getManualReceiptDuplicateSerialMessage(params);
        if (duplicateReceiptMessage) {
            throw duplicateReceiptMessage;
        }
        var overScanMessage = this._getManualSerialOverScanMessage(params);
        if (overScanMessage) {
            throw overScanMessage;
        }
        var inPackageMessage = this._getManualSerialInPackageMessage(params);
        if (inPackageMessage) {
            throw inPackageMessage;
        }
        return this._super.apply(this, arguments);
    },

    /**
     * Persist each successful scan immediately in manual scan mode so
     * refresh and trash behave consistently with the database.
     *
     * @override
     */
    _reloadLineWidget: function (pageIndex) {
        if (this.linesWidget) {
            this.linesWidget.$el.find('.o_barcode_lines').stop(true, true);
        }
        return this._super(pageIndex);
    },

    _onBarcodeScanned: function (barcode) {
        var self = this;
        var autoSave = this._isManualSerialBarcode();
        return this._super(barcode).then(function (result) {
            if (!autoSave || !self._compareStates().length) {
                return result;
            }
            return self._save().then(function () {
                return self._reloadLineWidget(self.currentPageIndex);
            }).then(function () {
                if (self.linesWidget && self.linesWidget.requireLotNumber) {
                    self.linesWidget._toggleScanMessage('scan_lot');
                }
                return result;
            });
        });
    },

    _removeLineFromScannedLines: function (line) {
        var ids = [line.id, line.virtual_id];
        this.scannedLines = _.filter(this.scannedLines, function (scannedLineId) {
            return ids.indexOf(scannedLineId) === -1;
        });
    },

    _clearPackageScanLines: function (packageId) {
        if (!packageId) {
            return;
        }
        var self = this;
        _.each(this._getLines(this.currentState), function (line) {
            var resultId = line.result_package_id && line.result_package_id[0];
            var sourceId = line.package_id && line.package_id[0];
            if (resultId === packageId || sourceId === packageId) {
                line.qty_done = 0;
                line.lot_name = false;
                line.lot_id = false;
                line.package_id = false;
                line.result_package_id = false;
                self._removeLineFromScannedLines(line);
            }
        });
        this._clearManualBarcodePackageScan();
    },

    _clearLineLocally: function (idOrVirtualId) {
        var line = this._findBarcodeLine(idOrVirtualId);
        if (!line) {
            return false;
        }
        var wasFilled = Boolean(
            line.lot_id || line.lot_name || (line.qty_done && line.qty_done > 0)
        );
        var packageId = (line.result_package_id && line.result_package_id[0]) ||
            (line.package_id && line.package_id[0]);

        if (packageId && wasFilled) {
            this._clearPackageScanLines(packageId);
            return true;
        }

        var productId = line.product_id.id;
        var demand = this._getProductScanDemand(productId);
        var total = this._countProductScanLines(productId, this.currentState);
        var lines = this._getLines(this.currentState);
        var index = lines.indexOf(line);

        if (total > demand || (line.virtual_id && wasFilled && total > demand)) {
            lines.splice(index, 1);
        } else {
            line.qty_done = 0;
            line.lot_name = false;
            line.lot_id = false;
        }
        if (!this._countFilledSerialScanLines(this.currentState)) {
            this._clearManualBarcodePackageScan();
        }
        this._removeLineFromScannedLines(line);
        return true;
    },

    _normalizeBarcodeStateResponse: function (state) {
        if (!state) {
            return null;
        }
        if (Array.isArray(state)) {
            return state;
        }
        if (state.move_line_ids) {
            return [state];
        }
        return null;
    },

    _reloadBarcodeState: function (state) {
        var self = this;
        var recordId = this.currentState.id;
        var normalizedState = this._normalizeBarcodeStateResponse(state);
        var def = normalizedState
            ? Promise.resolve(normalizedState)
            : this._rpc({
                route: '/stock_barcode/get_set_barcode_view_state',
                params: {
                    record_id: recordId,
                    mode: 'read',
                    model_name: this.actionParams.model,
                },
            });
        return def.then(function (res) {
            if (!res || !res.length) {
                return Promise.resolve();
            }
            self.currentState = res[0];
            self.initialState = $.extend(true, {}, res[0]);
            if (!self.currentState.manual_barcode_package_id) {
                self._clearManualBarcodePackageScan();
            } else {
                self._setManualBarcodePackageScan(
                    {
                        id: self.currentState.manual_barcode_package_id[0],
                        display_name: self.currentState.manual_barcode_package_id[1],
                    },
                    self.currentState.manual_barcode_package_serial_count
                );
            }
            self.pages = self._makePages();
            return self._reloadLineWidget(self.currentPageIndex);
        }).then(function () {
            if (self.linesWidget && self.linesWidget.requireLotNumber) {
                self.linesWidget._toggleScanMessage('scan_lot');
            }
        });
    },

    _onClearScanLine: function (ev) {
        ev.stopPropagation();
        if (!this._isManualSerialBarcode()) {
            return;
        }
        var self = this;
        var lineId = this._normalizeLineKey(ev.data.id);
        var line = this._findBarcodeLine(lineId);
        if (!line) {
            return;
        }

        this.mutex.exec(function () {
            return self._save().then(function () {
                var savedLine = self._findBarcodeLine(lineId);
                if (!savedLine) {
                    return Promise.resolve();
                }
                if (!savedLine.id) {
                    if (!self._clearLineLocally(lineId)) {
                        return Promise.resolve();
                    }
                    self.pages = self._makePages();
                    return self._reloadLineWidget(self.currentPageIndex).then(function () {
                        if (self.linesWidget && self.linesWidget.requireLotNumber) {
                            self.linesWidget._toggleScanMessage('scan_lot');
                        }
                    });
                }
                return self._rpc({
                    route: '/stock_barcode_manual_serial/clear_scan_line',
                    params: {
                        picking_id: self.currentState.id,
                        line_id: savedLine.id,
                    },
                }).then(function (state) {
                    self.scannedLines = _.filter(self.scannedLines, function (scannedId) {
                        return scannedId !== savedLine.id
                            && scannedId !== savedLine.virtual_id
                            && String(scannedId) !== String(lineId);
                    });
                    return self._reloadBarcodeState(state);
                });
            });
        });
    },

    _applyChanges: function (changes) {
        var formattedCommands = [];
        var cmd;
        for (var i in changes) {
            var line = changes[i];
            if (line.id) {
                cmd = [1, line.id, {
                    'qty_done': line.qty_done,
                    'location_id': line.location_id.id,
                    'location_dest_id': line.location_dest_id.id,
                    'lot_id': line.lot_id && line.lot_id[0],
                    'lot_name': line.lot_name || false,
                    'product_uom_qty': 0,
                    'package_id': line.package_id ? line.package_id[0] : false,
                    'result_package_id': line.result_package_id ? line.result_package_id[0] : false,
                }];
                formattedCommands.push(cmd);
            } else {
                cmd = [0, 0, {
                    'picking_id': line.picking_id,
                    'product_id': line.product_id.id,
                    'product_uom_id': line.product_uom_id[0],
                    'qty_done': line.qty_done,
                    'location_id': line.location_id.id,
                    'location_dest_id': line.location_dest_id.id,
                    'lot_name': line.lot_name,
                    'lot_id': line.lot_id && line.lot_id[0],
                    'product_uom_qty': 0,
                    'state': 'assigned',
                    'package_id': line.package_id ? line.package_id[0] : false,
                    'result_package_id': line.result_package_id ? line.result_package_id[0] : false,
                    'owner_id': line.owner_id ? line.owner_id[0] : false,
                    'dummy_id': line.virtual_id,
                }];
                formattedCommands.push(cmd);
            }
        }
        if (formattedCommands.length > 0) {
            var params = {
                'mode': 'write',
                'model_name': this.actionParams.model,
                'record_id': this.currentState.id,
                'write_vals': formattedCommands,
                'write_field': this._getBarcodeMoveLineField(),
            };
            return this._rpc({
                'route': '/stock_barcode/get_set_barcode_view_state',
                'params': params,
            });
        }
        return Promise.reject();
    },
});

});

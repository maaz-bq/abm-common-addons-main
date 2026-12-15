odoo.define('custom_sale.InvoicePrintTreeView', function (require) {
"use strict";

    var ListView = require('web.ListView');
    var InvoicePrintTreeController = require('custom_sale.InvoicePrintTreeController');
    var viewRegistry = require('web.view_registry');


    var InvoicePrintTreeView = ListView.extend({
        config: _.extend({}, ListView.prototype.config, {
            Controller: InvoicePrintTreeController,
        }),
    });

    viewRegistry.add('invoice_print_view', InvoicePrintTreeView);

    return InvoicePrintTreeView;

});

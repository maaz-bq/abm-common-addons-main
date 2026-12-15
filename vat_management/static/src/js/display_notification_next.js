odoo.define('vat_management.display_notification_next', function (require) {
    "use strict";

    /**
     * Odoo 13 core display_notification ignores params.next.
     * ActionManager._executeClientAction expects function client actions to
     * *return the next action object* (it then calls doAction itself).
     * Returning parent.doAction(...) yields a Promise and breaks chaining.
     */
    var core = require('web.core');

    function displayNotification(parent, action) {
        var params = (action && action.params) || {};
        var next = params.next;
        parent.displayNotification(params);
        if (next) {
            return next;
        }
    }

    core.action_registry.add('display_notification', displayNotification);
});

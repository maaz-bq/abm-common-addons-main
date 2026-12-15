odoo.define('web_company_name.Menu', function (require) {
    'use strict';

    var session = require('web.session');
    var Menu = require('web.UserMenu');

    Menu.include({
        start: function (parent, options) {
            this._super.apply(this, arguments);

            var url = window.location.origin;

            var companyId = session.company_id;
            var companyName = session.user_companies.current_company[1];

            $.ajax({
                type: 'GET',
                data: {'company_id': companyId},
                url: `${url}/check_company_name`,
                success: function (result) {
                    var result = JSON.parse(result);
                    if (result.has_name == true) {
                        $('#company-name').text(companyName);
                    }
                },
                error: function (xhr, ajaxOptions, thrownError) {
                    console.log('Error encountered');
                },
            });
        },
    });
});

# -*- coding: utf-8 -*-
# Odoo discovers submodules of tests/ whose names start with test_.
from .sale import test_sale_order_confirm
from .sale import test_sale_full_delivery
from .sale import test_sale_partial_delivery
from .sale import test_sale_return
from .sale import test_sale_journal_entries
from .sale import test_sale_reserve_stock
from .sale import test_sale_service_lines
from .sale import test_sale_guards
# Odoo discovers only direct test_* submodules on this package (see get_test_modules).
from .sale_approval import test_security_contract
from .sale_approval import test_workflow_and_access
from .gm_credit_approval import test_workflow

# AUTOMATED (see tests/test_route_management.py) — 30 tests, all passing
# Run:
#   /odoo/env_gdltest/bin/python /odoo/odoo-13.0/odoo-bin \
#     -c /odoo/confs/odoo-13_ael.conf -d <database> \
#     --http-port=8099 --logfile=/tmp/route_mgmt_test.log \
#     -u route_management --test-enable --stop-after-init --log-level=test
#
# - Route create fills zone ancestors from territory
# - Admin / ASM can create; SO cannot
# - ASM allowed zones = assigned area + descendants (not sibling areas)
# - Zone onchange cascade clear / fill
# - Haversine distance ordering and missing-coords handling
# - Route points store dealer code / lat / long / distance
# - Duplicate customer on same route rejected
# - Sort by distance button
# - Add-customers wizard: append, sort, skip existing, no-geo last
# - SO <-> route M2M assignment + territory constraint
# - Schedule sequence name, line generation, no duplicates
# - Schedule date constraints; empty route when SO has multiple routes
#
# MANUAL ONLY (UI / browser / UX — not covered by unit tests)
# 1. Menus
#    Sales → Route Management → Routes / Route Schedules
#    Visible only with Route Management User/Manager group.
#
# 2. Zone cascade widgets in the form
#    Open a new Route as ASM: Country → Cluster → Division → Region →
#    Area → Territory. Confirm domains shrink at each step and sibling
#    zones do not appear. Drag-select behaviour of Many2one dropdowns.
#
# 3. Add Customers wizard UI
#    On a saved route → Add Customers. Use search filters and Group By
#    (Territory / Area / Region / Category). Multi-select like payslip
#    "Add: employee", then Add. Confirm previous points remain when
#    opening the wizard again.
#
# 4. Drag-and-drop sequence handle
#    On Route Points tree, drag the handle to reorder. Save and reopen
#    — order must persist. Sort by Distance restores distance order.
#
# 5. Employee form "Sales Assignments" → Routes
#    Visible only when current_designation == so. Tags widget domain
#    limits to that SO's territories.
#
# 6. Record rules in the UI
#    Log in as ASM user: see only routes in assigned zone tree.
#    Log in as SO linked on a route: can open that route.
#    Manager sees all.
#
# 7. Schedule line editing in the UI
#    After generate, change date / route / officer inline on the tree.
#    Confirm route domain filters by selected officer's routes.

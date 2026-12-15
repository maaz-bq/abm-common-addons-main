#!/usr/bin/env bash
# Dev-only: load flagship demo shops, users, stock, and serial barcode sample at HCUM.
# Usage: ./load_flagship_demo.sh /path/to/odoo.conf DATABASE_NAME [PYTHON_BIN] [ODOO_BIN]
set -euo pipefail

CONF="${1:?Usage: $0 ODOO_CONF DB_NAME [PYTHON_BIN] [ODOO_BIN]}"
DB="${2:?Usage: $0 ODOO_CONF DB_NAME [PYTHON_BIN] [ODOO_BIN]}"
PYTHON="${3:-/odoo/env_gdltest/bin/python}"
ODOO="${4:-/odoo/odoo-13.0/odoo-bin}"

"$PYTHON" "$ODOO" shell -c "$CONF" -d "$DB" --no-http <<'PY'
env['flagship.shop'].load_demo_scenarios()
info = env['flagship.shop'].ensure_cumilla_serial_barcode_demo()
env.cr.commit()
print('Flagship demo loaded:', info)
PY

echo "Done. Default demo password: FlagshipDemo2026! (see DEMO_SCENARIOS.md)"
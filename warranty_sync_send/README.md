# Warranty Sync Send

Sends warranty event batches to HRMS via `bquick_s2s_peer`.

- Peer instance code: **HRMS**
- Path: **POST /warranty/sync**
- Payload envelope: `{'events': [ ... ]}` (max 200 per call)

Install on each Odoo 13 ERP (WBL / AEL / GDL). Pair with **warranty_service** (13) and HRMS modules **warranty_service** + **warranty_sync_receive**.

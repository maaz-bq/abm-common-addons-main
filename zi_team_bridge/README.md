# ZI Team Bridge (Odoo 13)

Shared on AEL, WBL, and GDL.

## Auth (server-to-server)

1. Assign **ZI Team Bridge / Manager** to the people who may issue tokens
   (Settings → Users — this is **not** granted by Settings access alone).
2. Open **ZI Team Bridge → Configuration**.
3. Set instance code (`ael` / `wbl` / `gdl`) → **Save instance**.
4. **Regenerate token (download PDF)** — the new token appears **only in the PDF**.
   The screen shows status (configured / not), never the token value.
5. Share the PDF with the app backend team only.

Every Team v4 call:

```
Authorization: Bearer <access_token>
JSON body: { "user_id": <mapped ERP res.users id>, ... }
```

Bridge verifies the token, then `env.with_user(user_id)`. Regenerating invalidates the previous token immediately.

HRMS still provides login + `ael_user_id` / `wbl_user_id` / `gdl_user_id` mapping via `/api/v4/erp/backends`. There is **no** short-lived JWT mint for ERP.

API: `/odoo/docs/abm-hrms/04-team-v4-odoo-api.md`

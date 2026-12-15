# S2S Peer (`bquick_s2s_peer`)

Bearer peer calls between Odoo databases.

| Runtime | Path |
| --- | --- |
| Odoo 18 | `abm-hrms/bquick_s2s_peer` |
| Odoo 13 | `abm-common-addons/bquick_s2s_peer` |

```python
result = self.env['s2s.bridge'].call('WBL', '/zi/employee_sync', {'employees': []})
trust, payload, env = request.env['s2s.bridge'].accept(request.httprequest)
```

Configure under **Settings → S2S Peer**:

1. **Instances** — code, name, domain (outbound base URL), Active, This database (toggle; one active only)
2. **Outbound Peers** — instance (excludes this database) + Bearer token
3. **Inbound Peers** — instance (excludes this database) + technical user + allowed addresses; Regenerate token

Outbound and inbound edits ask for the current user’s password. Instances cannot be deleted. An instance cannot be archived while set on a company or used by an active outbound/inbound peer.

Operator guide: `/odoo/docs/abm-hrms/09-s2s-peer.md`.

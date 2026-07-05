# zenfokus.truenas_scale.update_apps

Queries TrueNAS SCALE for all currently installed **custom** apps and redeploys each one
(stop, pull latest images, restart) via `app.redeploy` — the same action as clicking
"Update" in the Apps UI.

Unlike `deploy_apps`, this role does not need to know anything about your local compose
file layout: it discovers apps directly from TrueNAS itself, so it can run standalone
(e.g. on a schedule) without access to the source repo.

## Required variables

| Variable                | Description                                                                |
|--------------------------|-----------------------------------------------------------------------------|
| `truenas_apps_api_key`  | TrueNAS API key (ideally scoped to `APPS_WRITE`). Keep it in Ansible Vault. |

## Optional variables (see `defaults/main.yml`)

- `truenas_apps_ui_port` (default `9443`)
- `truenas_apps_api_validate_certs` (default `false`)
- `truenas_apps_filter` — restrict a run to specific app names, e.g. `-e truenas_apps_filter=duplicati`

## Example

```yaml
# playbooks/truenas/update.yml
- name: Update Custom Apps on TrueNAS SCALE hosts
  hosts: truenas
  roles:
    - role: zenfokus.truenas_scale.update_apps
```

## Why not just use Watchtower?

Watchtower (or similar) can update the same containers without going through the TrueNAS
API, but TrueNAS's own "update available" state in the Apps UI won't know about it, since
it isn't the one that performed the update. Going through `app.redeploy` keeps the UI and
actual state in sync.

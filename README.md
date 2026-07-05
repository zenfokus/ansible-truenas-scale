# zenfokus.truenas_scale

Ansible collection to manage **TrueNAS SCALE Docker Apps** (the "Apps" feature) as code,
by talking directly to the TrueNAS middleware REST API instead of clicking through the web UI.

Apps created or updated through this collection show up completely normally in the
TrueNAS SCALE Apps UI (same as apps created via the GUI's "Custom App" flow).

## Requirements

- TrueNAS SCALE with the Apps (Docker) feature enabled.
- An API key. It is strongly recommended to create a dedicated local user scoped to the
  `APPS_WRITE` role (System Settings > Credentials > Privileges) rather than using a
  full admin/root key.
- PyYAML on whichever host runs the `app` module. Since it only talks to the TrueNAS REST
  API (no local file access needed), always use `delegate_to: localhost` - the control
  node already has PyYAML, since ansible-core itself depends on it.
- No other collections required (`galaxy.yml` has zero dependencies).

## Included content

### Modules

- `zenfokus.truenas_scale.app` — create, update, start, stop, delete or redeploy
  (pull latest images + restart) an App.

### Roles

- `zenfokus.truenas_scale.deploy_apps` — discover per-app compose directories on the control
  node, stage them onto TrueNAS storage, and register/update each via the `app` module. See
  `roles/deploy_apps/README.md`.
- `zenfokus.truenas_scale.update_apps` — discover installed custom apps directly from
  TrueNAS and redeploy each (pull latest images, restart). See `roles/update_apps/README.md`.

## Installation

```bash
ansible-galaxy collection install git+https://github.com/zenfokus/ansible-truenas-scale.git
```

Or add it to a `requirements.yml`:

```yaml
collections:
  - name: https://github.com/zenfokus/ansible-truenas-scale.git
    type: git
    version: main
```

## Example

```yaml
- name: Deploy a custom app from a compose file already staged on the NAS
  zenfokus.truenas_scale.app:
    api_url: "https://truenas.example.com:9443"
    api_key: "{{ truenas_api_key }}"
    name: duplicati
    custom_app: true
    compose: |
      include:
      - path: /mnt/pool/docker-compose/duplicati/compose.yml
      services: {}
```

See `ansible-doc zenfokus.truenas_scale.app` for the full option reference and more examples.

## Why the "include" wrapper pattern?

TrueNAS renders custom-app compose content into its own internal directory. If your compose
file uses relative bind mounts, `env_file:`, or a build `context:`, those relative paths will
not resolve correctly there. Pointing the app at a Compose `include:` file that already lives
on stable NAS storage (alongside its `.env`/config files) keeps those relative references
working, because Compose resolves them relative to the included file's own directory.

## License

MIT

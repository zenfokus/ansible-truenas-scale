# zenfokus.truenas_scale.deploy_apps

Discovers one subdirectory per app under `truenas_apps_source_dir` (each containing a
`compose.yml` plus any files it references, e.g. `.env`, `dynamic.yaml`), stages them onto
TrueNAS SCALE storage, and registers/updates each as a Custom App via the
`zenfokus.truenas_scale.app` module using a Compose `include:` wrapper.

## Required variables

Neither has a default — the role asserts both are set before doing anything.

| Variable                     | Description                                                                          |
|-------------------------------|---------------------------------------------------------------------------------------|
| `truenas_apps_source_dir`    | Local (control node) directory with one subdirectory per app. Repo-specific.          |
| `truenas_apps_storage_base`  | Directory on the TrueNAS host where compose projects are staged, e.g. `/mnt/<pool>/docker-compose`. Pool/dataset layout differs per install, so set this per host (e.g. in `host_vars`). |
| `truenas_apps_api_key`       | TrueNAS API key (ideally scoped to `APPS_WRITE`). Keep it in Ansible Vault.            |

## Optional variables (see `defaults/main.yml`)

- `truenas_apps_ui_port` (default `9443`)
- `truenas_apps_api_validate_certs` (default `false`)
- `truenas_apps_file_owner` / `truenas_apps_file_group` (default `apps`/`apps`)
- `truenas_apps_filter` — restrict a run to specific app names, e.g. `-e truenas_apps_filter=duplicati`

`*.j2` files are rendered with `ansible.builtin.template` (so Vault-backed secrets can be
injected); everything else is copied as-is.

## Example

```yaml
# playbooks/truenas/deploy.yml
- name: Deploy Custom Apps to TrueNAS SCALE hosts
  hosts: truenas
  become: true
  vars:
    truenas_apps_source_dir: "{{ playbook_dir }}/../../roles/docker/files/{{ inventory_hostname }}"
  roles:
    - role: zenfokus.truenas_scale.deploy_apps
```

```yaml
# inventory/host_vars/truenas-01/main.yml
truenas_apps_storage_base: /mnt/system-storage/System/Docker/docker-compose
```

`truenas_apps_api_key` is expected to come from `host_vars/<host>/vault.yml` (or similar),
since it is per-host too.

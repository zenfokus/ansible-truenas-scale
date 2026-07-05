#!/usr/bin/python
# -*- coding: utf-8 -*-
# MIT License

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = r"""
---
module: app
short_description: Manage TrueNAS SCALE Docker Apps through the middleware REST API
description:
  - Creates, updates, starts, stops or deletes a TrueNAS SCALE "App" (the Docker-based
    Apps feature) by talking directly to the middleware REST API.
  - Supports both custom apps (your own Compose file/content) and catalog apps.
  - This lets Apps be managed as code instead of through the web UI, while apps still
    show up normally in the TrueNAS SCALE Apps UI.
version_added: "1.0.0"
author:
  - Mathias (@zenfokus)
options:
  api_url:
    description:
      - Base URL of the TrueNAS middleware REST API, e.g. C(https://truenas.example.com:9443).
      - Do not include a trailing slash or C(/api/v2.0) suffix.
    type: str
    required: true
  api_key:
    description:
      - TrueNAS API key. It is strongly recommended to use a key belonging to a user
        scoped to just the C(APPS_WRITE) role rather than a full admin/root key.
    type: str
    required: true
    no_log: true
  validate_certs:
    description:
      - Whether to validate the TLS certificate of I(api_url).
      - TrueNAS SCALE ships a self-signed certificate by default, so this is C(false) by default.
    type: bool
    default: false
  name:
    description:
      - Name of the app (matches the app's C(id) in the TrueNAS Apps UI).
    type: str
    required: true
  state:
    description:
      - C(present) creates the app if missing and updates it otherwise.
      - C(absent) deletes the app.
      - C(started) / C(stopped) additionally ensure the app's running state.
    type: str
    choices: [present, absent, started, stopped]
    default: present
  custom_app:
    description:
      - Whether this is a custom app (your own compose content) as opposed to a catalog app.
    type: bool
    default: true
  compose:
    description:
      - Docker Compose configuration as a YAML string.
      - Required when I(custom_app=true) and the app does not exist yet.
      - When the app already exists, omit this to leave its configuration untouched
        (e.g. when all you want is to start/stop/redeploy it).
      - Commonly a small Compose "include" wrapper pointing at a compose file that already
        lives on the TrueNAS host, so relative paths/build contexts/env_file references in
        that file keep resolving correctly. See the examples.
    type: str
  catalog_app:
    description:
      - Name of the catalog application to install. Required when I(custom_app=false).
    type: str
  train:
    description:
      - Catalog train to install from. Only used when I(custom_app=false).
    type: str
    default: stable
  version:
    description:
      - Catalog app version to install. Only used when I(custom_app=false).
    type: str
    default: latest
  force:
    description:
      - Always re-apply I(compose) (C(PUT) the app) even when the stored app
        configuration looks unchanged. Does not pull new images.
      - Needed with the "include wrapper" pattern above, since TrueNAS only sees the
        wrapper, not the content of the file it points at, so it can look unchanged
        even after you update that file's content.
    type: bool
    default: false
  redeploy:
    description:
      - Stop the app, pull the latest images for it, and restart it.
      - This is the "Update" action from the Apps UI. Use this to roll out new image
        versions/tags; use I(force) to just re-apply an unchanged-looking compose config.
      - Ignored when the app does not exist yet (nothing to redeploy).
    type: bool
    default: false
  timeout:
    description:
      - Request timeout in seconds. C(create)/C(update)/C(redeploy) block until the
        underlying job finishes, which can take a while on a slow link or a large image,
        so raise this if you hit timeouts.
    type: int
    default: 120
"""

EXAMPLES = r"""
- name: Register a custom app from a compose file already staged on the NAS
  zenfokus.truenas_scale.app:
    api_url: "https://truenas.example.com:9443"
    api_key: "{{ truenas_apps_api_key }}"
    name: duplicati
    custom_app: true
    compose: |
      include:
      - path: /mnt/pool/docker-compose/duplicati/compose.yml
      services: {}
    force: "{{ duplicati_files_changed }}"

- name: Install a catalog app
  zenfokus.truenas_scale.app:
    api_url: "https://truenas.example.com:9443"
    api_key: "{{ truenas_apps_api_key }}"
    name: jellyfin
    custom_app: false
    catalog_app: jellyfin
    train: stable

- name: Remove an app
  zenfokus.truenas_scale.app:
    api_url: "https://truenas.example.com:9443"
    api_key: "{{ truenas_apps_api_key }}"
    name: old-app
    state: absent

- name: Pull latest images and restart an already-deployed app
  zenfokus.truenas_scale.app:
    api_url: "https://truenas.example.com:9443"
    api_key: "{{ truenas_apps_api_key }}"
    name: duplicati
    redeploy: true
"""

RETURN = r"""
app:
  description: The app object as returned by TrueNAS after the operation (empty dict when deleted).
  type: dict
  returned: success
"""

import json

import yaml
from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.urls import fetch_url


def api_call(module, method, path, body=None):
    url = "%s/api/v2.0%s" % (module.params["api_url"].rstrip("/"), path)
    headers = {
        "Authorization": "Bearer %s" % module.params["api_key"],
        "Content-Type": "application/json",
    }
    data = json.dumps(body) if body is not None else None
    response, info = fetch_url(
        module,
        url,
        method=method,
        headers=headers,
        data=data,
        timeout=module.params["timeout"],
    )
    status = info.get("status", -1)
    if status == -1:
        module.fail_json(msg="Could not reach %s: %s" % (url, info.get("msg")))
    raw = response.read() if response is not None else b""
    parsed = json.loads(raw) if raw else None
    return status, parsed, info


def get_app(module, name):
    status, body, info = api_call(module, "GET", "/app/id/%s" % name)
    if status == 404:
        return None
    if status != 200:
        module.fail_json(msg="Failed to query app %s: HTTP %s: %s" % (name, status, info.get("body")))
    return body


def get_current_config(module, name):
    # app.config takes the app name as a bare JSON string body, like app.start/app.stop.
    status, body, info = api_call(module, "POST", "/app/config", name)
    if status != 200:
        module.fail_json(msg="Failed to fetch config for app %s: HTTP %s: %s" % (name, status, info.get("body")))
    return body


def create_app(module):
    name = module.params["name"]
    body = {"app_name": name, "custom_app": module.params["custom_app"]}
    if module.params["custom_app"]:
        body["custom_compose_config_string"] = module.params["compose"]
    else:
        body["catalog_app"] = module.params["catalog_app"]
        body["train"] = module.params["train"]
        body["version"] = module.params["version"]
    status, resp, info = api_call(module, "POST", "/app", body)
    if status != 200:
        module.fail_json(msg="Failed to create app %s: HTTP %s: %s" % (name, status, info.get("body")))
    return get_app(module, name) or resp


def update_app(module):
    name = module.params["name"]
    body = {"custom_compose_config_string": module.params["compose"]}
    status, resp, info = api_call(module, "PUT", "/app/id/%s" % name, body)
    if status != 200:
        module.fail_json(msg="Failed to update app %s: HTTP %s: %s" % (name, status, info.get("body")))
    return get_app(module, name) or resp


def set_running_state(module, name, start):
    # app.start / app.stop take the app name as a bare JSON string body.
    action = "start" if start else "stop"
    status, resp, info = api_call(module, "POST", "/app/%s" % action, name)
    if status != 200:
        module.fail_json(msg="Failed to %s app %s: HTTP %s: %s" % (action, name, status, info.get("body")))
    return get_app(module, name) or resp


def redeploy_app(module, name):
    # app.redeploy stops the app, pulls latest images, and restarts it.
    status, resp, info = api_call(module, "POST", "/app/redeploy", name)
    if status != 200:
        module.fail_json(msg="Failed to redeploy app %s: HTTP %s: %s" % (name, status, info.get("body")))
    return get_app(module, name) or resp


def delete_app(module, name):
    status, resp, info = api_call(module, "DELETE", "/app/id/%s" % name)
    if status != 200:
        module.fail_json(msg="Failed to delete app %s: HTTP %s: %s" % (name, status, info.get("body")))
    return resp


def configs_differ(module, current_config):
    if not module.params["custom_app"] or not module.params["compose"]:
        return False
    try:
        desired = yaml.safe_load(module.params["compose"])
    except yaml.YAMLError as exc:
        module.fail_json(msg="compose is not valid YAML: %s" % exc)
    return desired != current_config


def run(module):
    name = module.params["name"]
    state = module.params["state"]
    existing = get_app(module, name)
    changed = False
    result_app = existing or {}

    if state == "absent":
        if existing:
            delete_app(module, name)
            changed = True
            result_app = {}
        module.exit_json(changed=changed, app=result_app)

    if existing is None:
        if module.params["custom_app"] and not module.params["compose"]:
            module.fail_json(msg="compose is required to create a new custom app")
        if not module.params["custom_app"] and not module.params["catalog_app"]:
            module.fail_json(msg="catalog_app is required to create a new catalog app")
        if module.check_mode:
            module.exit_json(changed=True, app={})
        result_app = create_app(module)
        changed = True
    else:
        needs_update = module.params["force"]
        if module.params["custom_app"] and module.params["compose"] and not needs_update:
            current_config = get_current_config(module, name)
            needs_update = configs_differ(module, current_config)
        if needs_update:
            if not module.check_mode:
                result_app = update_app(module)
            changed = True

        if module.params["redeploy"]:
            if not module.check_mode:
                result_app = redeploy_app(module, name)
            changed = True

    if state in ("started", "stopped"):
        want_running = state == "started"
        is_running = result_app.get("state") == "RUNNING"
        if want_running != is_running:
            if not module.check_mode:
                result_app = set_running_state(module, name, want_running)
            changed = True

    module.exit_json(changed=changed, app=result_app)


def main():
    module = AnsibleModule(
        argument_spec=dict(
            api_url=dict(type="str", required=True),
            api_key=dict(type="str", required=True, no_log=True),
            validate_certs=dict(type="bool", default=False),
            name=dict(type="str", required=True),
            state=dict(type="str", default="present", choices=["present", "absent", "started", "stopped"]),
            custom_app=dict(type="bool", default=True),
            compose=dict(type="str"),
            catalog_app=dict(type="str"),
            train=dict(type="str", default="stable"),
            version=dict(type="str", default="latest"),
            force=dict(type="bool", default=False),
            redeploy=dict(type="bool", default=False),
            timeout=dict(type="int", default=120),
        ),
        supports_check_mode=True,
    )
    run(module)


if __name__ == "__main__":
    main()

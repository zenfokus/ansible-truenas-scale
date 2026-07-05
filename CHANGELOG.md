# Changelog

## 1.0.0

Initial release.

- `zenfokus.truenas_scale.app` — create, update, start, stop, delete, and redeploy
  TrueNAS SCALE Apps through the middleware REST API. Idempotent: compares the stored
  app config before deciding whether to re-apply it.
- `zenfokus.truenas_scale.deploy_apps` — stage per-app compose directories onto TrueNAS
  storage and register/update them as Custom Apps.
- `zenfokus.truenas_scale.update_apps` — discover installed custom apps and redeploy them
  (pull latest images, restart).

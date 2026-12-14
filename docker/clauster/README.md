# Clauster

[Clauster](https://github.com/schubydoo/clauster) is a self-hosted web dashboard
that spawns and manages Claude Code `claude remote-control` bridges as child
processes, driven from a browser; the bridges appear at claude.ai/code and in the
Claude app. It runs on the **second Docker VM**, deployed by Dockhand through that
VM's Hawser agent.

This is a different model from `docker/claude-code`'s lanes: there, one container
per instance with its own memory limit; here, one container with every bridge as a
subprocess sharing the container's `mem_limit` (no per-bridge isolation). Watch
`docker stats clauster`.

## Image

Clauster doesn't ship the `claude` CLI, and its own image is Alpine (musl), where
Anthropic's signed Debian `claude` won't run. So `Dockerfile` builds a Debian image
with Claude Code from the signed apt repo (as `docker/claude-code` does) plus
`clauster` from PyPI. Hawser receives only the compose file (no build context), so
it can't build on the VM; instead GitHub Actions
(`.github/workflows/clauster-image.yml`) builds and pushes it to
`ghcr.io/d4rkeagle65/clauster:latest`, and this stack pulls it. Dockhand redeploys
the stack when `docker/clauster/` changes on `main` (its webhook, stack 21). A
`Dockerfile` change also triggers the GHCR rebuild, which the redeploy can race, so
it may pull the previous `:latest` until the build finishes — redeploy once it has.

## Access

Reached at `https://clauster.<domain>` through Traefik, private networks only
(LAN / cluster / tailnet, never the internet), behind Authentik forward-auth
restricted to **authentik Admins** — the dashboard can run shell commands on the
VM. Clauster's own password is a second layer. The cluster-side manifests are
`kubernetes/prod/system/external-services/external-services/app/clauster.yaml`
(Service + EndpointSlice to the VM's management address, the `authentik-outpost`
callback Service, and the Ingress) and the `clauster.yaml` Authentik blueprint in
`authentik-extras` (added to the default-proxy-outpost in `mesh-mini.yaml`).

## One-time setup (owner, on first deploy)

1. **GHCR image:** after this merges, let the `clauster-image` workflow run, then
   make the `clauster` package public (GitHub → Packages → clauster → settings →
   visibility) so the VM can pull it without a login.
2. **Dashboard password hash:** generate an argon2id hash and store it in Key Vault
   as `CLAUSTER-AUTH-PASSWORD-HASH`:
   `docker run --rm -it ghcr.io/d4rkeagle65/clauster:latest clauster hash-password`
3. **On the VM:** `sudo mkdir -p /opt/clauster/{config,projects} && sudo chown -R 1000:1000 /opt/clauster`
4. **Dockhand:** add the stack for the second Docker VM's environment, bind Key Vault
   as its secret provider (empty selector), Populate its variables from `.env`, deploy.
5. **Claude login (once):** `docker exec -it clauster claude` (or
   `claude setup-token`) so the bridges inherit a login; it writes
   `/opt/clauster/config/.claude`, which persists across redeploys.
6. **Webhook (auto-deploy):** turn on this stack's webhook in Dockhand (stack 21) so a
   change to `docker/clauster/` on `main` redeploys it, as the other stacks do; the Flux
   Provider/Alert are in `dockhand-webhooks`.

The Authentik blueprint applies itself (the worker mounts the blueprints ConfigMap),
and ExternalDNS gives `clauster.<domain>` a Pi-hole record from the Ingress.

## Variables

See `.env` (each a Key Vault reference, resolved by Dockhand at deploy) and the
`clauster:` block in `docker/secret-names.yaml`.

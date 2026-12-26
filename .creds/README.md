# `.creds/` -- credentials & session reference

This README is written to be **safe to track**: it contains no real hostnames, IPs, or secret
values -- only placeholders and references to the files that hold the real values. **Every other
file in `.creds/` is gitignored** and holds real endpoints/tokens that must never be committed
to this public repo (no domains, IPs, hostnames, or secrets in git).

It is not auto-loaded -- point a new session at it with: `read .creds/README.md`.

---

## Quick session setup (what's already wired)

- **Cluster:** `.kube-config` is copied to `~/.kube/config` (`/config/.kube/config`, persistent),
  so `kubectl`/`flux` work out of the box as the `claude-code` service account.
- **Git push:** auth comes from `.creds/.git-credentials` via
  `git config credential.helper "store --file=$PWD/.creds/.git-credentials"` (set it if a fresh
  checkout lost it). The repo is public; pushes go over HTTPS with the PAT.
- **Mutating kubectl toggle:** `flux` and read-only `kubectl` are always allowed; the mutating
  set (`patch/drain/cordon/uncordon/scale/rollout restart/delete pod(s)/annotate/apply`) is
  gated -- `.claude/k8s-maint on` to enable, `off` to disable, `status` to check.

---

## Credentials

Token files are secrets (not shown here). `*-url` files hold the real endpoint. All files `0600`.

| Token file | `*-url` file | Service | Auth scheme |
|---|---|---|---|
| `.git-credentials` | -- | GitHub (push) | `https://<user>:<PAT>@github.com` (git credential store) |
| `.kube-config` | -- | Kubernetes cluster | kubeconfig token; SA `claude-code` (namespace per the file); server/context in the file |
| `.ha-token` | `.ha-url` | Home Assistant | `Authorization: Bearer <token>` |
| -- | -- (`.ha-iot-areas.json`) | HA IoT area map (NOT a secret) | consumed by `scripts/ha_iot_setup.py`; format `[["keyword|kw", "Area Name"], ...]` |
| `.semaphore-token` | `.semaphore-url` | Semaphore | `Authorization: Bearer <token>` (account `claude-code`, non-admin) |
| `.netbox-token` | `.netbox-url` | NetBox | `Authorization: Token <token>` |
| `.n8n-token` | `.n8n-url` | n8n | header `X-N8N-API-KEY: <token>` |
| `.linkwarden-token` | `.linkwarden-url` | Linkwarden | `Authorization: Bearer <token>` |
| `.kea-api` | `.kea-url` | Kea DHCP Control Agent | basic auth; file is `admin:<secret>`, use `curl -u "$(cat .creds/.kea-api)"` |
| `.proxmox-token` | `.proxmox-url` | Proxmox VE API | file is the WHOLE header value (`PVEAPIToken=USER@REALM!TOKENID=SECRET`) |

### Gotchas
- **Proxmox:** `.proxmox-token` already includes the `PVEAPIToken=` prefix -- pass it as the
  entire `Authorization` header (`-H "Authorization: $(cat .creds/.proxmox-token)"`); adding
  another `PVEAPIToken=` gives `401`. Point `.proxmox-url` at a per-node name on `:8006` whose
  TLS cert validates; a cluster-wide vanity name may not be reachable from the VM, and the
  internal `.mgmt` DNS form can fail cert validation. Node names come from NetBox
  (`dcim/devices?name__ic=prox`); only test **Active** nodes.
- **Kea:** `.kea-url` is an `IP:port` (no DNS name); the Control Agent only accepts `POST` of
  JSON commands -- `version-get` is a safe read-only check.
- `-k` / skip-TLS-verify is blocked by the auto-mode classifier; prefer a hostname whose cert
  validates.

### Backed by Key Vault (rotate / restore)

On the Clauster VM these files are seeded from Azure Key Vault, so a credential can be rotated
without editing files on the VM by hand. Each file has one secret named after it, uppercased
with `.`/`-` as `-` and the prefix `CLAUSTER-CREDS-` (`.git-credentials` ->
`CLAUSTER-CREDS-GIT-CREDENTIALS`, `.ha-iot-areas.json` -> `CLAUSTER-CREDS-HA-IOT-AREAS-JSON`),
holding the value verbatim (raw, not base64).

- **Populate / restore:** run the Semaphore template for
  `ansible/dockervm-setting-clauster-creds.yml` against the VM. It reads every
  `CLAUSTER-CREDS-*` secret and writes the files into this folder at `0600`, owned as the
  checkout is. A dry run reports which would change and writes nothing.
- **Rotate one:** change its Key Vault secret, then re-run the template (the whole set is
  rewritten; unchanged files stay as they are).
- **Set the secrets up the first time, and add the Semaphore template:** QUEUE.md, "Clauster
  creds -> Key Vault". These files are the source of truth until the secrets exist.

### Verify credential access (read-only)

Endpoints are read from the `*-url` files, so these need no literal hostnames:

```bash
cd /projects/k8s-homelab
git ls-remote origin -h refs/heads/main >/dev/null && echo "github: OK"
kubectl auth whoami && kubectl get nodes                      # Kubernetes
curl -sS -m15 -H "Authorization: Bearer $(cat .creds/.ha-token)" "$(cat .creds/.ha-url)/api/" -w '\n[%{http_code}]\n'
curl -sS -m15 -H "Authorization: Bearer $(cat .creds/.semaphore-token)" "$(cat .creds/.semaphore-url)/api/user" -w '\n[%{http_code}]\n'
curl -sS -m15 -H "Authorization: Token $(cat .creds/.netbox-token)" "$(cat .creds/.netbox-url)/api/status/" -w '\n[%{http_code}]\n'
curl -sS -m15 -H "X-N8N-API-KEY: $(cat .creds/.n8n-token)" "$(cat .creds/.n8n-url)/api/v1/workflows?limit=1" -w '\n[%{http_code}]\n'
curl -sS -m15 -H "Authorization: Bearer $(cat .creds/.linkwarden-token)" "$(cat .creds/.linkwarden-url)/api/v1/tags" -w '\n[%{http_code}]\n'
curl -sS -m15 -u "$(cat .creds/.kea-api)" -H 'Content-Type: application/json' -d '{"command":"version-get"}' "$(cat .creds/.kea-url)/" -w '\n[%{http_code}]\n'
curl -sS -m15 -H "Authorization: $(cat .creds/.proxmox-token)" "$(cat .creds/.proxmox-url)/api2/json/version" -w '\n[%{http_code}]\n'
```
All should return `[200]` (Kea returns `"result": 0`).

---

## Verify package installations (new session)

These ship in the Clauster image (`docker/clauster/Dockerfile`). If any are **missing**, the
image wasn't rebuilt/redeployed with the tooling -- redeploy stack 21 once the `clauster-image`
GHCR build has finished (`docker/clauster/README.md`).

```bash
kubectl version --client        # v1.36.5
flux --version                  # v2.9.6
helm version --short            # v4.3.1
tofu version                    # v1.11.0
pwsh --version                  # 7.6.9
gh --version                    # latest from the gh apt repo
python3 -c "import pytest, ruamel.yaml; print('pytest', pytest.__version__, '+ ruamel.yaml OK')"
ansible --version | head -1
for b in ssh dig ping nc ps; do command -v "$b" >/dev/null && echo "$b: ok" || echo "$b: MISSING"; done
kubectl --request-timeout=15s get nodes          # needs ~/.kube/config
```

Expected: every tool reports a version, the Python line prints OK, each apt extra is `ok`, and
`get nodes` lists the cluster. If `kubectl`/`flux` have no kubeconfig, re-copy it:
`install -m600 .creds/.kube-config ~/.kube/config`.

# scanopy

Scanopy Community Edition (AGPL-3.0, [scanopy.net](https://scanopy.net)): a self-hosted network
mapper. It discovers hosts, physical links and VLANs and draws a live topology you click around.
Three containers (`compose.yaml`): `scanopy-server` (UI + API, port 60072), `scanopy-daemon` (the
scanner), and `scanopy-postgres`.

Served at `https://scanopy.${BASE_DOMAIN}` through Traefik on the private networks only
(`kubernetes/prod/system/external-services/external-services/app/scanopy.yaml`). Scanopy's own
login is the authentication.

## Why the daemon is privileged + host-network

`scanopy-daemon` runs `network_mode: host` and `privileged: true` — upstream's documented
requirement. Layer-2 discovery (ARP, MAC addresses, switch-port edges) needs raw access to the
host's real interfaces, which a bridge-networked container doesn't have. Consequence:

- The daemon maps at **Layer 2** only the subnets **this VM (VM2) has a NIC on**. It finds those
  hosts by ARP and records their MACs and switch ports.
- Every other subnet is reached at **Layer 3** (ping / port probe) through a router; MACs for
  those come from the router's ARP table over SNMP, not from the daemon directly.
- For full L2 detail on another VLAN, run **another daemon** on a host that has an interface
  there. Count subnets, not VLANs. The server can stay on VM2; extra daemons connect out to it.

The upstream Docker-integration mount of `/var/run/docker.sock` is intentionally **omitted** — a
privileged container plus the Docker socket is effectively host root.

## First deploy (owner)

1. Add Key Vault secret `SCANOPY-POSTGRES-PASSWORD` (a new strong value). `BASE-DOMAIN` and
   `DOCKER-VM-2-MGMT-ADDRESS` already exist.
2. Create the Git stack in Dockhand pointing at `docker/scanopy/`, **Populate** its variables
   (`.env`), and deploy. Its data lives in bind mounts under `/opt/scanopy/` on VM2.
3. Open `https://scanopy.${BASE_DOMAIN}`, register the first user, then set
   `SCANOPY_DISABLE_REGISTRATION=true` in Dockhand and redeploy so sign-up is invite-only.
4. In the UI, add **scan targets** (the subnets to map) and **SNMP credentials** for the
   switches/router (SNMPv3 AuthPriv, or v2c community). These are per-discovery settings, not in
   this repo.
5. Turn the stack's webhook on in Dockhand (`DOCKHAND_WEBHOOK_SECRET`) and add its Provider/Alert
   under `dockhand-webhooks/` once the stack ID is known, for auto-redeploy on changes.

## Sizing

~2 vCPU / 2 GB for up to 500 hosts (upstream). `mem_limit`s here are a first guess
(postgres 512m, server 1g, daemon 768m); tune against cAdvisor. VM2 is shared with Clauster
(4g limit), so watch `docker stats`.

## Upgrades

Images are pinned (`v0.20.8`); Renovate moves them. Scanopy ships frequent releases including
security fixes — keep server and daemon current.

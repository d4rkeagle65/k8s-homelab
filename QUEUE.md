# Homelab work queue

Outstanding work on the cluster and on this repo, roughly in the order worth doing it.
`CLAUDE.md` holds the rules for keeping it.

## Contents

- [Waiting on the owner](#waiting-on-the-owner)
- [Next](#next)
- [Cleanup](#cleanup)
- [Later](#later)
- [Working queue files](#working-queue-files) - one `QUEUE-<task>.md` per long job.

## Waiting on the owner

- **Semaphore's address for the sessions** (2026-11-07): `scripts/semaphore_run.py` (the
  `semaphore` skill) reads `~/.semaphore-url` beside `~/.semaphore-token`. On the Docker host's
  Claude, save the address in the credentials shell, restart the lanes and run its test
  (`docker/claude-code/README.md`, "Semaphore API token"); on the PC, the same two files in
  the home folder, or `SEMAPHORE_URL` and `SEMAPHORE_TOKEN`. Until then the script refuses,
  naming what's missing. Its first real run checks what the tests only fake: that Semaphore
  stores `params.dry_run` and the survey values as sent.
- **Clauster creds -> Key Vault** (2026-12-26, this PR): the second Docker VM's Clauster
  bridges read their tokens and endpoints from the host's `.creds` folder, which is gitignored,
  so a fresh checkout has none. `ansible/dockervm-setting-clauster-creds.yml` reads the
  seventeen `CLAUSTER-CREDS-*` secrets from Key Vault and writes the files (`.creds/README.md`,
  "Backed by Key Vault"). Owner, one-time, in order:
  1. **Create the seventeen secrets** from the VM's current files. Run where you have `az`
     (logged in, "Key Vault Secrets Officer" on the vault) and the files -- the VM's
     `/opt/clauster/projects/k8s-homelab/.creds/` -- and set `VAULT` to the vault's name (the
     one in the "Key Vault Sync" group's `AZURE_KEYVAULT_URL`, or `az keyvault list`):

     ```bash
     VAULT=<vault-name>                 # not the URL; stays out of git
     cd /opt/clauster/projects/k8s-homelab   # the folder holding .creds
     for pair in \
       .git-credentials:CLAUSTER-CREDS-GIT-CREDENTIALS \
       .kube-config:CLAUSTER-CREDS-KUBE-CONFIG \
       .ha-token:CLAUSTER-CREDS-HA-TOKEN \
       .ha-url:CLAUSTER-CREDS-HA-URL \
       .ha-iot-areas.json:CLAUSTER-CREDS-HA-IOT-AREAS-JSON \
       .semaphore-token:CLAUSTER-CREDS-SEMAPHORE-TOKEN \
       .semaphore-url:CLAUSTER-CREDS-SEMAPHORE-URL \
       .netbox-token:CLAUSTER-CREDS-NETBOX-TOKEN \
       .netbox-url:CLAUSTER-CREDS-NETBOX-URL \
       .n8n-token:CLAUSTER-CREDS-N8N-TOKEN \
       .n8n-url:CLAUSTER-CREDS-N8N-URL \
       .linkwarden-token:CLAUSTER-CREDS-LINKWARDEN-TOKEN \
       .linkwarden-url:CLAUSTER-CREDS-LINKWARDEN-URL \
       .kea-api:CLAUSTER-CREDS-KEA-API \
       .kea-url:CLAUSTER-CREDS-KEA-URL \
       .proxmox-token:CLAUSTER-CREDS-PROXMOX-TOKEN \
       .proxmox-url:CLAUSTER-CREDS-PROXMOX-URL ; do
       file=${pair%%:*}; name=${pair#*:}
       az keyvault secret set --vault-name "$VAULT" --name "$name" \
         --file ".creds/$file" --encoding utf-8 --only-show-errors --output none \
         && echo "set $name" || echo "FAILED $name"
     done
     ```

  2. **Add a Semaphore template** "Setting: Docker VM Clauster creds" for the playbook, on the
     Docker VM inventory (the `docker_vm` group), and attach the **"Key Vault Sync"** variable
     group (the same one "Sync: Key Vault -> Semaphore (script)" uses -- its
     `semaphore-keyvault-reader` SP already has "Key Vault Secrets User"). Survey: `target_hosts`
     (required; name the second Docker VM, exactly one host).
  3. **Dry-run it** (reports which files would change, writes nothing), then a real run. Rotate a
     credential later by changing its `CLAUSTER-CREDS-*` secret and re-running; schedule a
     check-mode run to report drift if wanted.
- **Key Vault's copy outside Azure** (`scripts/keyvault-secrets.ps1 -Export`): a first export
  opens with `-Read` (the owner, 2026-10-31). Left: once the secrets' reorganisation in another
  session settles, a fresh export, then `-Import` of it without `-Apply` against the same vault,
  which should report every secret "the same" (an older export reports what changed since).
  Keep the file and its password apart, both off the workstation: on it, losing the workstation
  loses the copy with it.
- **The secret-words list's leftovers** (2026-10-31): `scripts/secret_words.py` writes one list
  per clone from Key Vault (`SECRET-WORDS` plus `scripts/secret_words.toml`'s variables); the PC
  and a cloud session each read back all 37 words. Two choices left:
  - **The old `.secret-words` copies:** delete them. The hook reads one only where its clone's
    list is absent, so a stale copy is dead weight. That is 15 on the PC (the main checkout and
    each worktree), and one in the Docker VM container's clone once its first session after
    the merge has written the list (`.claude/settings.json`).
  - **Two public logins:** `SECRET-WORDS` still holds the base64 of two app logins #505 made
    public (`IMMICH_POSTGRES_SUPERUSER_USERNAME`, `OBSIDIAN_COUCHDB_ADMINUSERNAME`). Keep them
    or drop them.

- **The HP laptop (hpprox03, 64 GB, a 256 GB NVMe) is the sixth Proxmox host** (joined
  2026-11-06: six votes, quorate), for the host-loss rule above. Its wired networks are laid out
  as deprox02's (`nic0`, the ASIX USB adapter, 1 GbE, the trunk: Management untagged on `vmbr0`,
  VLANs 3, 6, 7, 8 bridged; `nic1`, the Realtek RTL8156, 2.5 GbE, the 2.5G network on `vmbr1`),
  its default route is Management's, and source routing (tables 250 and 227, `post-up` lines
  the owner added) answers each address from its own network: Wi-Fi stays on Production as a
  way in, and without those rules its replies to Production bypassed the firewall. NetBox holds
  its interfaces and addresses, Management primary, the `proxmox` tag and the hsn-prod cluster.
  Left, in order:
  - Done 2026-11-06/07: "Baseline: Debian Hosts" (task 1628), status Active, "Setting: Proxmox
    Hosts" (task 1640: the ARC cap, the ACME certificate, lldpd, the NTP server file, and the
    installer's NAT bridge removed, its nftables table and file after it, task 1642). `syn-nfs`
    mounts: the Synology baseline gave it an NFS rule (task 1638, `synology_proxmox_share` in the
    Synology's local context). `nas_block: false` in its local context: no LUN of its own, as
    `nas-block` leaves the hosts. The inventory caches NetBox for 300 s, so a run within five
    minutes of a NetBox edit reads the old values.
  - Its network config is hand-made (`/etc/network/interfaces`): nothing in Ansible holds it.
  - Its two NetBox DNS records (its own name and `proxmox-hosts`) were added by hand on
    2026-11-09, after a lockup went unalerted: without the `proxmox-hosts` one Prometheus never
    scraped it. A new Proxmox host needs both; nothing derives them from NetBox's devices yet.
  - **It locked up 2026-11-08** (a hard hang, nothing logged; an NMI of unknown reason 3c the
    day before, no machine-check or thermal event). memtest86+ passed (2026-11-20), so the
    64 GB on a board whose firmware claims 32 is not the cause. Its hang
    recovery is in "Setting: Proxmox Hosts" (this PR): once merged, `proxmox_lockup_reboot:
    true` and `proxmox_watchdog_module: sp5100_tco` in its local context (the owner loaded
    `sp5100_tco` by hand, 2026-11-10: it initializes, a 60-second heartbeat), the run, then a
    reboot for the watchdog. Its CPU temperature isn't visible (`k10temp` shows nothing).
  - Its worker and control plane through OpenTofu, the worker's `local-db` disk 48 GB, not 128
    (the others use about 9 GB of theirs).

- **Delete the old single-version Hyper Backup copy on the TerraMaster** (2026-10-22): the
  cancelled first run of the single-version `k8s-to-tnas` task left `k8sData_synology/` in the
  `k8sBackups` share; the multi-version task's `k8sData_synology.hbk` beside it succeeded on
  2026-10-21, so nothing reads the old folder. Delete only that folder, never `garage/` (every
  database backup) or `k8sData_synology.hbk`. Left, it holds a partial copy of the Synology's
  `k8sData` taking TerraMaster space.

- **Report the TerraMaster's SNMP setting to TerraMaster** (from the monitoring work): TOS's SNMP
  page doesn't reach `/etc/snmp/snmpd.conf` (snmpd kept `rocommunity public`), so line 33 holds
  a hand-edited community limited to the management network. An update, a reboot or saving SNMP
  in TOS's UI can rewrite it; `TerraMasterSNMPDown` then alerts, and the line is edited again.

- **Delete two orphan iSCSI LUNs on the Synology** (found 2026-10-22): `k8s-pvc-b71edef3-...`
  from the 2026-10-14 `iscsi-move-test7` claim, and `k8s-pvc-9afd3fcf-...`, Zammad's first
  Elasticsearch volume (`old-queues/QUEUE-zammad.md`). Neither has a PV any more; delete each LUN and its
  target in DSM's SAN Manager. Left, they hold NAS space nothing reads (both still listed by
  the Synology's SNMP, hex-encoded, 2026-10-22).
- **Dockhand's Key Vault principal down to "Key Vault Secrets User"** (from
  `old-queues/QUEUE-azure-keyvault.md`): its provider only lists and reads secrets
  (`azure-kv.ts`), yet "Dockhand Key Vault Access" holds "Key Vault Secrets Officer"; the role
  change run 2026-10-21 didn't take (Claude Code's, run alongside, did), and it still held only
  Officer on 2026-10-22. Left, anything that reaches Dockhand's credential can write every secret.
- **`nas-block` off the hosts and the NAS** (from `old-queues/QUEUE-talos.md`), in this order:
  the Proxmox storage removed (`pvesm remove nas-block`, cluster-wide); on each host, its iSCSI
  session logged out, its node record deleted (`iscsiadm`) and its volume group removed; the
  LUNs (`metrics-1` to `-5`) and targets deleted in DSM; then `ansible/tasks/proxmox-nas-block.yml`,
  its include in `proxmox-setting.yml`, the `nas_block_*` variables in Semaphore and the Drives
  dashboard's LUN-writes panel. Read 2026-10-22: no PV or class uses it; the storage is still
  defined on all five hosts (0 used) and the five LUNs are still on the Synology.
- **The power-cut failover test** (from `old-queues/QUEUE-talos.md`): one host at a time, its
  power cut in a quiet window, everything back on the others; for H4, the Docker VM and the DC
  VM back on H5 within about three minutes, then on H4 again once it's up. Check the room first:
  without H5 the other workers hold about 43 GiB against about 48 GiB of memory requests
  (2026-10-22), so some pods would wait for it.
- **Wipe H5's old `HDD` volume group** (from `old-queues/QUEUE-talos.md`, Phase 0): the 2 TB
  HDD still holds it; wipe it once its two old VM disks (111, 117) are confirmed backed up.
  Unverified 2026-10-22 (no Proxmox storage lists it, which doesn't show the group is gone).
- **Add the Synology's `dockerData` share to a Hyper Backup task to the TerraMaster**
  (2026-10-28): `k8s-to-tnas`, the only task, backs up `k8sData` alone (Run Command task 1417).
  Left, NetBox's uploads have no backup: the Docker VM's nightly backup no longer holds them.

Decisions that unblock the work below; each gives a recommendation. Numbers stay as
assigned (items below refer to them); 1 to 10 are all done (7, Docker's upgrade from
Semaphore, with the first VM's reboot on 2026-10-22).

## Next

- **mariadb-operator switchover can deadlock a cluster read-only, with no self-recovery**
  (hit on `grimmory-db`, operator 26.10.1, 2026-12-19). A `ReplicasFirstPrimaryLast` roll (here
  seemingly `autoFailover` firing, not a Renovate merge) started a primary switchover; one
  replica couldn't reach the target GTID, so the operator looped `Wait sync` forever and held the
  **old primary `read_only` on every retry** — the DB was down for writes ~7h and every write
  failed (app symptom here: OIDC login failing on `insert into oidc_session`, and the authors
  CronJob erroring). It does **not** self-heal: `replica.recovery` is gated behind the stuck
  switchover reconcile, and a replica that diverged (GTID split, threads still "running") isn't
  seen as unhealthy. Restarting the replica, the operator pod, and rebuilding the replica's PVC
  did **not** clear it. **What worked:** scale the MariaDB `3 -> 2` to drop the stuck replica so
  the switchover completes and promotes the new primary (suspend the app's Flux Kustomization
  first so `replicas` isn't reverted; delete the dropped replica's leftover `storage-*` PVC, or
  the scale-back fails `storage PVCs already exist`), verify writes, then scale back to `3` and
  resume Flux. Left: report upstream (the no-timeout/no-rollback switchover holding the primary
  read-only indefinitely is the real gap); `26.10.2` is available (rate-limited on the Renovate
  Dependency Dashboard #3) but its replication fixes are mostly MaxScale-specific and don't
  clearly cover this, so take it as hygiene, not the fix.
- **Nextcloud first login and OIDC verification** (`kubernetes/prod/apps/nextcloud/`, PR #634):
  `nextcloud:35.0.3-apache` + CloudNativePG (`nextcloud-db`) + a dedicated Redis, LAN/VPN-only,
  local admin plus Authentik OIDC via `user_oidc` (blueprint `nextcloud.yaml` in
  `authentik-extras`). oCIS was replaced by this (torn down #633). Left, verified live:
  - The Authentik `nextcloud` blueprint reads `!Env NEXTCLOUD_OIDC_CLIENT_SECRET`; it only
    applies after the worker restarts with that env (values.yaml). A blueprint that reads a new
    env fails its first apply and isn't retried — re-apply once the restarted worker is up.
  - Confirm the `occ` setup hook (`configmap-nextcloud.yaml`) actually ran: Redis cache/locking
    set, `trusted_proxies` = `10.229.0.0/16`, cron mode, and the `Authentik` user_oidc provider
    created. The exact `user_oidc:provider` **attribute-mapping flags weren't pinned** (research
    gap) — confirm login maps uid/email/displayname correctly via `occ user_oidc:provider
    --help`; add `--mapping-*` to the hook if the defaults are wrong.
  - Owner adds their Authentik user to **Nextcloud Users/Admins** and tests the OIDC login
    button; local admin stays reachable at `/login?direct=1` (password in `nextcloud-secrets`).
  - Confirm `cloud.${BASE_DOMAIN}` is not reachable through the Cloudflare tunnel.
  - Right-size `nextcloud-data` (50Gi) and the app `mem_limit`/requests from cAdvisor after use.
- **OnlyOffice for Nextcloud** (follow-up): in-browser document editing with best MS-format
  fidelity (Collabora is the LibreOffice-engine alternative). Cloud M365 / Office-for-the-web
  can't be used (Microsoft gates WOPI behind its Cloud Storage Partner Program). Separate
  Deployment + the Nextcloud connector app; scope when wanted.
- **Expose Nextcloud through the Cloudflare tunnel?** (follow-up): decide whether off-LAN
  desktop/mobile sync is wanted; if so add a `cloudflare-tunnel` Ingress straight to the
  `nextcloud` Service (the `Nextcloud Users/Admins` binding + Nextcloud auth are then the gate).

- **The Claude Code stack moves to one container per lane** (this PR, `docker/claude-code/`):
  each lane is its own service with its own `mem_limit` and clone, so a lane that spikes is
  killed alone instead of OOM-ing the others (the VM has no swap). Runs `main` and `netbox` at
  `mem_limit: 2g` each; the three spare lanes (`lane3`–`lane5`) are parked (commented out in
  `compose.yaml`) because the VM OOM-killed lanes when all five ran at once beside NetBox, Kea
  and its other stacks - re-add one only with host headroom (the RAM items below). A lane is renamed in the list once at claude.ai (no `compose.yaml` edit); its first
  name comes from the lane id, or an optional second word in `command`. The lanes share the home
  `/opt/claude-code/home` (login, settings, `~/.claude.json`, each lane's conversations) and
  read their infra credentials from `/opt/claude-code/creds`, mounted read-only, so no lane can
  change them; they're managed on the host (README.md, Credentials). Remote Control is re-established
  on every start by `remoteControlAtStartup` in the shared settings
  (`ensure_remote_control_at_startup`), so a lane returns online after a redeploy, which
  recreates the container and drops the session recorded in the conversation; `--remote-control`
  still names a brand-new lane on its first start, and `--continue` resumes without
  re-registering a live id (the HTTP 403, verified live on 2.1.311 for an in-container restart).
  Verified after a redeploy (#621 merged 2026-11-23): both lanes return ONLINE, so the
  headless-after-redeploy gap is closed. But `remoteControlAtStartup` registers a fresh session
  with an auto-generated (hostname-based) name, not the lane's display name, so the lanes now
  show under auto names, not `Main`/`Netbox`. A per-lane session-name prefix
  (`CLAUDE_REMOTE_CONTROL_SESSION_NAME_PREFIX`, set in `bin/claude-code-start`) now makes a
  re-registered session carry the lane's name (#622). As of 2026-11-23 both lanes show ONLINE
  with their correct names (`Main`, `Netbox`), but on the same session ids as the earlier
  auto-named ones - a rename/reconnect, not yet a fresh-registration test of the prefix. Left to
  verify on the next redeploy that recreates the sessions: each lane comes up carrying its lane
  name (exact, or the prefix plus an auto suffix); rename each once at claude.ai to lock an exact
  name (the "rename once" path below). Also watch whether an in-container restart (a lane-process crash) spawns another
  auto-named session instead of reconnecting; if so, the durable name needs the marker route (an
  exact `--remote-control` name on a recreated container, at the cost of resuming the
  conversation). Left, the owner's, in README.md's "Migrating
  from one container": create `/opt/claude-code/creds`, move the credential files into it,
  redeploy (each lane re-clones to `~/<lane>`, so the old clone's conversations don't carry
  over), then attach to each lane, confirm it shows online at claude.ai/code, and rename it once
  from claude.ai to lock its display name (a web-set name syncs to the CLI and survives
  auto-titling). A credential change is now a host-side edit in the credentials shell, not a
  `docker exec` into a lane. Supersedes PR #615 (`--fork-session`), to be closed unmerged:
  forking starts a new session id each restart, fragmenting the lane's history.

- **The core switch (TP-Link TL-SG3428 v2.0) is a single point of failure; owner follow-ups
  from the 2026-11-11 outage** (~20:00 EDT): core-switch port `gi 1/0/21` (the firewall's
  WAN-uplink path, by timing) lost link at 20:00, and the firewall's WAN and one AP dropped
  with it; internal access was lost too, and a power-cycle of the switch restored it
  (~20:36-20:56). The switch's SNMP stayed responsive with clean if_mib counters - no
  broadcast storm, no errors/discards - so a loop/storm is ruled out. CPU/memory telemetry is
  now scraped and alerted (PR #596: the `tplink_sysmonitor` module and `CoreSwitchCPUHigh`,
  verified live on firmware 2.0.11); SNMP-down, port-down, interface-down and interface-error
  alerts already existed. Left, all owner/switch-side:
  - check the switch's own log for ~20:00 (the Omada controller if it's adopted, else the web
    UI log, and only if it was saving to flash);
  - give the uplink ports (esp. the WAN-uplink port) a description, so `CoreSwitchPortDown`
    (it fires only for a port with an `ifAlias`) covers them;
  - verify loop protection (RSTP/MSTP + Loopback Detection) and consider a firmware update
    (2.0.11 is mid-2023);
  - ship the switch's syslog to `alloy-syslog` (QUEUE-network-monitoring.md).
  Note: `FirewallInterfaceDown` likely fired for the WAN port at 19:58 but couldn't be
  delivered - the alert path runs over the internet that was down; an out-of-band channel is
  a separate consideration.
- **Confirm the old dnsmasq DHCP server is decommissioned and clients aren't caching its
  server-id** (found during the 2026-11-11 outage): clients across VLANs were still
  unicast-renewing to the old dnsmasq addresses, not Kea, and the firewall's default-deny
  dropped them; they recover only by falling back to broadcast -> relay -> Kea
  (`docker/kea/README.md` phase-1 step 6, "Move one VLAN at a time"). If a client keeps the
  stale server-id, its renewals fail silently until a rebind. Verify dnsmasq is off and
  every VLAN has fully cut over to Kea.
- **leprox01's second corosync link (the 2.5G network) has been down since 2026-10-25**: no host
  answers it on that network, though its port has carrier, so it runs on one link, and nothing
  alerted (245 link-down events in its corosync log). Check its 2.5G port's VLAN and cable, then
  `corosync-cfgtool -s` there; an alert on a corosync link down is its own item.

- **Host-loss capacity, by the owner's rule (2026-11-04):** any one Proxmox host down for a
  rolling restart (`proxmox-reboot.yml`) without an issue; any two down, and `homelab-critical`
  and Docker VM 1 stay up. Measured 2026-11-04 (worker requests with native sidecars, after
  #578), the gaps:
  - **One host:** only deprox01's loss fails, 4.0 GiB short (w04a's 11.7 GiB to move, 7.8
    free, the low tier 2.7). w06a 16 to 20 GiB closes it with room (hpprox01 has 10.1 GiB
    available): its memory in NetBox, the guests sync's pull request, an OpenTofu apply (the
    owner's), then `talos-reboot.yml` for that VM (the owner's run).
  - **deprox02 nearly ran out:** 86 MiB available at its lowest in 14 days (w05a 14 GiB and
    Docker VM 1 12 GiB on 31 GiB). Docker VM 1 used at most about 5.6 GiB (6.1 GiB available at
    its lowest): 9 GiB would leave room on the host and make it easier to place under HA.
  - **Two hosts, etcd:** three control planes on deprox01, leprox01 and hpprox02, so any two of
    those lose quorum. Surviving any two needs five, one per host (deprox02 and hpprox01 have
    none), which deprox02 has no memory for.
    **A Lenovo ThinkPad L13 Yoga (Gen 1, i5-10210U, 8 GB soldered) as a seventh Proxmox host
    for the fifth control plane** (the owner, 2026-11-09), instead of hpprox01, which then keeps
    its free memory for w06a or HA room: a 4 GB control plane and nothing else, and a seventh
    vote. Its NVMe is nearly new (0% used, 100% spare, 2.25 TB written, no media errors); a
    control plane writes about 24 GB a day. Left: how it connects (one USB NIC as the trunk with
    a single corosync ring, or a two-NIC dock for both), then the HP laptop's steps (NetBox
    Staged, the network, `pvecm add`, the baseline and settings), its memtest and lockup
    watchdog, and the battery's charge limit (`charge_control_end_threshold`).
  - **Two hosts, databases:** every CloudNativePG cluster has two instances on local disk, so 8
    of the 10 host pairs leave some cluster with none (rreading-glasses-db has one instance).
    Three instances on three hosts for each database that must stay up; which ones are
    critical is the owner's call (the media apps' are on `homelab-critical` today).
  - **Two hosts, Docker VM 1:** HA needs a surviving host with its memory free: today only
    deprox01 has 12 GiB, so deprox01 and deprox02 down leaves it nowhere.
    Its HA rule (`infra-vms`, `/etc/pve/ha/rules.cfg`) allows only deprox02 and deprox01, so
    the laptop's room counts once the rule lists it too (the owner's, in Proxmox).
  - The critical tier's stateless pods fit on any two surviving workers once lower tiers are
    preempted. Meeting the two-host rule in full needs more host memory than the hosts have.
  - **No host takes more RAM** (`dmidecode`, task 1578, 2026-11-04): each is at its board's
    stated maximum (the Precision 3420 4 x 16 GB of 64; the OptiPlex 5050 Micro, ProDesk 600 G2
    Mini and ThinkCentre M910x 2 x 16 GB of 32; the Elite 8300 USDT 2 x 8 GB DDR3 of 16), and no
    report found has 2 x 32 GB working in the three DDR4 minis. More memory means replacing a
    host; the Elite 8300 (16 GB, DDR3) is the one to replace first.
  - **Docker VM 1 to 9 GiB** (the owner, 2026-11-04): VM 107's memory in NetBox (9216 MB), the
    guests sync's pull request, an OpenTofu apply, then a restart of the VM, all the owner's
    (it takes Semaphore, NetBox and this session's container down while it restarts).

- **Monitoring Staged hosts without alerts** (from `old-queues/QUEUE-netbox-status.md`): the
  status standard says a Staged device or VM is scraped but raises no alerts. Prometheus's
  NetBox discovery takes Active and Failed only; Staged needs its status as a target label
  (the SD plugin's `__meta_netbox_status`) and the host-down rules to skip it.
- **The lab's Proxmox hosts onto 9** (2026-10-25): the two test hosts run 8.3.5, production
  9.2.21. `ansible/proxmoxlab-update-major.yml` upgrades them in place, one at a time, the group
  `proxmox_lab` only, from Semaphore's template 35 "Update: Proxmox Lab (8 to 9)" (made
  2026-10-26; survey `target_hosts`, `stop_guests`). Dry run 1328 passed; real run 1329 (2026-10-26) took
  cotedeprox01 to 9 (pve8to9: 0 failures, 0 warnings; sources on trixie; upgrade installed),
  then lost it at the reboot: no SSH or web UI 20 minutes on, so the run stopped before
  cotedeprox02 (still 8.3.5, untouched). Left: the owner at deprox01's console (where boot
  stopped; if at a login, `ip -br link` against /etc/network/interfaces, as a renamed NIC
  under the new kernel is the usual cause, `proxmox-network-interface-pinning generate` the
  fix), then the playbook changed to match (pin names first, or wait through the reboot)
  before a run on cotedeprox02. Nothing on them needs keeping.
- **RomM, the ROM manager** (2026-11-27, PR #645): new `.handwritten` app
  `kubernetes/prod/apps/romm/`, `ghcr.io/rommapp/romm:5.0.0` (full image: EmulatorJS + embedded
  Valkey), LAN-only (Traefik private), CloudNativePG `romm-db` (`ROMM_DB_DRIVER=postgresql`),
  Authentik OIDC by env (the `romm` blueprint; roles are managed in RomM's UI, NOT from the claim,
  so SSO can't demote the admin). ROMs at `/romm/library/roms` = `/volume1/media/games/roms` (RW);
  hashing off (`configmap-config.yaml`) for ~1.5Gi memory. The same PR repoints **Gameyfin**'s
  library `/volume1/media/games` → `/volume1/media/games/pc`. Owner, before/at rollout:
  - On the NAS under `/volume1/media/games`: create `pc/` (owned `MEDIA_PUID:999`) and move
    Gameyfin's PC games into it; create `roms/` with per-platform subfolders, **group 999,
    group-writable, setgid (`chmod 2775`)** so RomM (uid 1000 + supplementary group 999) can RW it.
  - Recreate the PVs (paths/modes are immutable): for Gameyfin scale to 0, delete
    `pvc/gameyfin-games` + `pv/gameyfin-games-nfs`, reconcile source + the `gameyfin` and `romm`
    kustomizations + the gameyfin helmrelease; restart `deploy/authentik-worker` so the `romm`
    blueprint applies (it reads a new worker env).
  - Read back: RomM pod's Alembic migrations apply on PostgreSQL (the first-boot risk); add
    yourself to the `RomM Users` Authentik group; bootstrap a local admin then SSO-link by email;
    add platforms under `roms/{platform}` and scan. Metadata providers (IGDB/ScreenScraper/...)
    deferred — their keys go in Key Vault when chosen. Notes: `ROMM_AUTH_SECRET_KEY` is a
    64-char generated secret (if RomM needs strict hex, swap to a Key Vault `openssl rand -hex 32`;
    `externalsecret-auth.yaml` says so); image pinned `5.0.0` (verify it's current).
- **Gameyfin, the game library manager** (2026-11-23, PRs #625/#627/#629/#630/#638/#641 all
  merged; working): `.handwritten` app `kubernetes/prod/apps/gameyfin/`, `ghcr.io/gameyfin/gameyfin:2`
  (runs 2.7.1), LAN-only (Traefik private), CloudNativePG `gameyfin-db`, Authentik OIDC (blueprint,
  matched by **email**, owner is in `Gameyfin Superadmins` → `GAMEYFIN_SUPERADMIN`), homepage tile.
  Library moved to `/volume1/media/games/pc` by RomM's PR #645. Left, owner first-run in the UI:
  add a library at `/library`, enable a metadata plugin (Administration → Plugins; until then the
  scheduled scan logs "At least one metadata plugin must be enabled"), and scan.
  - Operational notes (durable): the OIDC `roles` claim REPLACES the account's roles each login, so
    the primary admin must stay in `Gameyfin Superadmins` or a login demotes them and Gameyfin
    forces the setup wizard; OIDC settings load at startup, so **restart the deployment after
    changing OIDC settings** (`kubectl rollout restart deploy/gameyfin -n gameyfin`); an OIDC login
    overwrites the username with the `preferred_username` claim (here the owner's email); the image
    is a floating `:2` tag (no pinned `x.y.z`), so Renovate can't track it.
- **ImmichFrame beside Immich** (2026-10-28): `kubernetes/prod/apps/immich/immichframe/`, videos
  with sound, private route only. Its two Key Vault variables are in `cluster-secrets` (#443).
  The frame's networking, Home-default fallback and overnight blanking are handled by the boot
  components in `devices/picture-frame/`; Home Assistant's `:8766` commands are answered by
  `command-listener/` (Home HQ no longer runs); the slideshow interval is 15s (live via
  `/api/Admin/Settings`, and the `Settings.yml` seed for a rebuild). **Open:** verify from Home
  Assistant that `picture_frame_next`/`_back`/`_pause`/`_mute`/`_reboot` each act on the slideshow -
  `next`/`back` are gesture swipes and `pause` a best-effort centre tap, none visually confirmed yet
  (the panel was in its overnight-off window during setup).
- **Picture-frame screen schedule** (2026-12-20): `devices/picture-frame/screen-schedule/` blanks the
  panel 20:00-07:00 local by writing the Allwinner backlight level (`/sys/class/disp/disp/attr/lcdbl`),
  not by sleeping - this board can't be woken once asleep (power key is mute, touch doesn't wake it,
  Wi-Fi drops; only a power cycle recovers it). Cold-boot blanking confirmed (starts from
  `install-recovery.sh`, device stays `Awake`); it captured the live day level (197) into `$D/day-level`,
  so 07:00 restores to that, not the `ON_LEVEL` default. Left: confirm the first 07:00 restore actually
  fires (logcat tag `ScreenSchedule`).
- **The Wyze cameras in Home Assistant** (2026-10-30): the hallway v3 is on HACS' Wyze
  integration (SecKatie/ha-wyzeapi), through Wyze's cloud: video, the power (privacy), motion
  detection and notification switches, its siren a disabled entity (read back), on the Wyze
  Cameras dashboard (`app/dashboards/wyze-cameras.yaml`). The integration and the Wyze bridge
  (`kubernetes/prod/apps/homeassistant/wyze-bridge/`, host networking) sign in to the same Wyze
  account separately: if either loses its login, that's the first suspect. The bridge connects
  but won't stream the hallway: it answers `only DTLS cameras are supported`, so its firmware
  needs an update in the Wyze app; then add it to Home Assistant as a Generic camera from
  `rtsp://wyze-bridge.homeassistant:8554/<cam>` (options under `advanced`) and move its picture
  to it from the cloud's. Decide then on the bridge's `TUTK_FALLBACK_THRESHOLD`: after 5 failed
  local connections in a row, for any reason including privacy mode, the bridge moves a camera to
  Wyze's cloud path until it restarts (`recordTUTKFailure`, v4.5.0); 0 turns that off.
  The living-room Pan v3 now runs thingino (a master build - the Pan v3 has secure boot, so only
  master builds boot) and is its own ONVIF camera in Home Assistant
  (`camera.living_room_camera_profile_0`, its IP reserved in Kea), re-pointed on the dashboard;
  it is off the Wyze integration and the bridge, and its old Wyze switches are gone. Root's
  `authorized_keys` holds the bastion and Semaphore keys, and NetBox tags it `thingino` (the
  owner, 2026-11-02). Left: once the sync that logs `thingino` in as root is merged, read it back
  in Termix (its next run adds the camera; until then it has no login tag, so it's skipped); fix
  its NetBox entry (listed as a plain v3 - it's a Pan v3 - with its MAC now a locally-administered
  one thingino derives, not the stock Wyze MAC); and, for pan/tilt in Home Assistant, bring the
  motors in over thingino's MQTT or an ONVIF PTZ profile, as the ONVIF profile it advertises has
  none.
- **Kept in the cluster** (2026-10-24): `QUEUE-kept.md` (decisions, the owner's Key Vault and
  Garage steps first, then two pull requests in order).
- **The IoT devices in Home Assistant** (2026-10-23): a firewall rule lets the 4 workers reach
  the IoT prefix on the devices' ports (HA is hostNetwork, so devices are added by IP, without
  discovery). `scripts/ha_iot_setup.py` adds each local device from NetBox by its setup flow
  and puts devices in rooms from their NetBox Location; NetBox's `ha-setup` and `ha-attended`
  tags and its `home_assistant` config contexts make its `ha_iot_setup.yaml`
  (`scripts/ha_iot_generate.py`, a pull request from Semaphore), and an attended run picks its
  TVs by the survey's `ATTENDED` (the owner, 2026-11-03: all of it run and working). NetBox has a
  Location per room, and all 49 IoT devices are in theirs (read back). Left:
  HA's Nursery area stays for Baby Buddy. Tabled by the owner on 2026-10-24. The dryer and
  washer Tapo plugs refuse the TP-Link login (invalid_auth, tasks 1276-1280, also after a
  restart of both), though the group's values are copied from the owner's working login: next,
  add the dryer plug in the UI by hand; if that works, make the script trim stray whitespace
  and quotes from the login variables; if not, toggle Third-Party Compatibility with the plugs
  online. The "livcor" Kasa device is off, so each run spends 90 s on it and ends in error. The cloud integrations (Tuya, VeSync, Whirlpool;
  HACS' Alexa Media Player, Govee Cloud Integration, Hatch, eufy) take the owner's logins in
  the UI; a later run places their devices that carry a MAC. The HACS add-ons update themselves
  on Sundays at 4:00 and HA restarts if one did (`automation hacs_updates` in configuration.yaml,
  the owner's choice on 2026-11-10 over pinning them); a big version change waits, named in the
  phones' message, for the owner to install from HACS. After the first Sunday with an update,
  read back the message, the add-on's new version and HA up again. The son's-room ceiling fan doesn't work: look into it.
  Revoke the token in ~/.ha-token when this is done. Attended run 1354 (2026-10-26): the bedroom Fire Stick took the
  ADB connection but its prompt never showed (asleep or off its input), the living-room Fire TV
  and the Samsung TV were off the network; the next attended run with each TV on and showing. Eufy (2026-10-26): the eufy-sdk bridge (`kubernetes/prod/apps/homeassistant/eufy-bridge/`)
  signed in with a second, admin account, push connected; six devices in HA. The living-room E30's
  live view works directly (the firewall's UDP to it). The travel router's devices stay on it (it's the portable
  baby kit). Read with the bridge's P2P debug log (2026-11-01, #518): the bridge reaches them through
  eufy's public P2P route, not Tailscale, and holds a live session with the sock base (T8351); it
  never opens one with the E20 baby camera (T8352), so Home Assistant offers it no stream, and it
  logs "per-device params are owner-gated for this account" (it signs in with a shared admin
  account). eufy's relay still refuses its keys (`get_dsk_keys` 20028, upstream #154; the owner
  chose not to comment there). Next, the owner's call: report the E20 (T8352, no session while its
  sock base connects) to the bridge's author as a new issue. The C10 is on the IoT network as `coioteuc10nurs` and streams live in Home Assistant
  (2026-10-31, after the bridge moved to host networking, #517); the unnamed T8353's name and room (the owner). The living-room Fire TV reports its Ethernet MAC to HA (an unused port, through ADB), so its
  eth0 MAC goes in NetBox (the owner's) and the script matches any interface MAC (this pull request).
  Laundry (2026-10-26): `binary_sensor.washer_running` and `dryer_running` from the Tapo plugs' power
  and a phone notification when either finishes (`configuration.yaml`'s `template:` and `automation
  laundry:`), tuned from the first wash and dry (2026-10-27).
  The front-door ULTRALOQ, a U-Bolt Pro that speaks only Bluetooth behind its Bridge, is in HA
  through HACS' chaseflick4/ultraloq-ble-ha v0.4.0 and an ESPHome Bluetooth proxy on Wi-Fi, a
  WT32-ETH01 (`devices/door-bt-proxy/`) (2026-10-30, read back: the entry keeps only the enrolled
  lock, no U-tec password; `lock.front_door` and five more entities on the device "Front Door" in
  Stairs; the proxy's Kea lease on its reservation, HA holding its API connection, NetBox Active
  in Stairs). Left, the owner's: the proxy's 15-character name in its `secrets.yaml` and an OTA
  update (its README.md), since its build still carries the old, longer `device_name`. Mine:
  after the next NetBox sync, read back wifi0 holding the base MAC and the address. If the fork
  stops reaching the lock, upstream (inventor7777/ultraloq-ble-ha) is the fallback; its config
  entry keeps the U-tec email and password, in HA's backups too, and both are the `ultraloq_ble`
  domain, so one at a time.
- **The IoT devices' exact models and DNS names** (2026-10-23): the NetBox sync's "iot
  devices:" step (#340) made all 39 on its first run (task 1244, read back: 39 devices, each
  wifi0 with its MAC and address), types and roles from `scripts/netbox_seed_iot.yaml`'s rules.
  Left: the exact models the rules can't tell, which the Kasa devices report to Home Assistant:
  set by hand in NetBox the "kalihall" and "kalistairs" switches to HS210, "kalidining" to
  HS220, "kalilivcou" and "kalilivend" to HS103 plugs ("kalilivcor" is unknown, no lease);
  and the Echo generations, by NETBOX_SEED_IOT_MODELS in the "Netbox Sync" variable group or
  by hand in NetBox (the sync sets a type only when it creates the device); and the zone the
  IoT hostnames go in, for their DNS names (the owner wants them there: the IoT prefix is in
  NetBox DNS's default view, so a DNS name becomes a Pi-hole record). Left, every IoT
  switch reads HS200, and the hostnames sit in the descriptions. Kea holds 49 IoT
  reservations and NetBox has a device for each (sync task 1254, read back). The two Hatch
  Rest 2nd Gens are still on Production: their reservations wait for the owner to move them
  to IoT.
- **The Immich import from OneDrive** (2026-10-21): Cloud Sync on the NAS brings the owner's
  OneDrive pictures down into the media share's `oneDrive` folder, and
  `kubernetes/prod/apps/immich/immich-import/`'s CronJob uploads what Immich lacks, nightly at
  04:30 (the Immich CLI, as the media apps' user, 1028:100, to the in-cluster Service, at 4Gi:
  the CLI holds each file in memory while it uploads it). The bulk upload (2026-10-22) accounted
  for all 5,071 new files; a nightly run hashes the whole folder, 7m53s for 9,264 files
  (2026-10-22, none new), and Immich's job queues are empty. Left: the owner reviews Immich's
  duplicates (Utilities, Review duplicates: 734 assets in 211 groups on 2026-10-22), the
  re-encoded copies the hash couldn't match.
- **Dockhand's Restart of `kea` leaves `stork-agent` stopped** (found 2026-10-22): after compose
  has started the stack, Dockhand restarts its containers once more, and `stork-agent`, which
  shares `kea-dhcp4`'s network and PID namespaces, dies with it and fails to come back ("cannot
  join network namespace of a non running container"; Dockhand logs "1 orphan container(s)
  failed to restart"). Redeploy kea instead, which runs `compose up`. Left: report it to Dockhand
  (github.com/Finsys/dockhand) with that log line; until then, a Restart leaves Stork blind to
  Kea while DHCP runs on.
- **Report two Grimmory 3.5.0 bugs upstream** (found 2026-10-22, worked around here):
  Refresh Metadata's task (`LibraryRescanTask.validatePermissions`) checks
  `permissionAccessTaskManager` without the admin fallback the other tasks have (fixed here by
  listing every permission on the admin group, #332); and it copies a file's "ASIN" unchecked
  into the 20-character `book_metadata.asin`, where Calibre's 36-character UUIDs (MOBI EXTH
  113) fail the save, and because the whole library is one transaction
  (`LibraryRescanHelper.handleRescanOptions`) that one book undoes every book's refresh. 27
  books had their ASIN locked through Grimmory's field lock (`asinLocked`), and the refresh
  then completed (2026-10-23, 179 books, 47 s). Posting the issues needs the owner's go-ahead.
  Left as is, a new book whose file carries such an ID fails the next refresh again: lock its
  ASIN the same way.
- **Read the Grimmory relink job's first real relink** (on since 2026-10-22): the
  `grimmory-relink` CronJob (`kubernetes/prod/apps/grimmory/grimmory/app/`, hourly at :50)
  points a book at its file again when Bookshelf moves it, before Grimmory's 01:00 scan would
  delete the book with its shelves, progress and notes. Proved before it was turned on: its
  hash equals Grimmory's stored one on all 214 files, none shared, and a file renamed by hand
  on the share gave one "would move" line with the right book and new path. Left: after
  Bookshelf's next rename or move pass, read the job's log ("relinked", then the read-back)
  and check the book kept its shelves. Not covered, and reported only: an upgrade (Bookshelf
  replacing a book's file with a different one) is new content, so the scan still replaces
  that book.
- **The nightly Proxmox backup could make the HA master's watchdog reset its host** (found
  2026-10-19, cause 2026-10-21, Run Command tasks 1010-1016): on 2026-10-18 every host's vzdump
  wrote to the TerraMaster's `tm-nfs` (mounted `hard`) at once; the NAS fell behind, the first
  HP host's writes backed up until even journald stopped, and as HA CRM master (watchdog
  armed) it was reset, taking its worker with it. Changed 2026-10-21 in the hand-made job
  (Datacenter, Backup; not in git): the four Talos workers (VMs 114-117) are excluded, their
  data being replicated and in Garage, and each host's limit is 25 MiB/s, down from 50; the
  owner set its retention to 7 daily, 4 weekly, 3 monthly, 1 yearly. The first night after
  (2026-10-22, 01:00-03:12 UTC) was clean on every host. Left: check a few more nights' runs
  (each host's vzdump task OK, no "nfs: server not responding" on any host, no
  CRM master change at 21:00-23:30); if the NAS still falls behind, run the hosts one after
  another. (The workers' old archives, and those of every guest that no longer exists, were
  deleted on 2026-10-22: `tm-nfs` went from 4.1 to 2.2 TB.)
- **rreading-glasses keeps only some of a new author's works** (upstream issue 602, open;
  found 2026-10-18): its first load of an author attaches the works in batches that each start
  from the pre-refresh snapshot (the `ra<id>` key, by design per the declined PR 509), so the
  last batch overwrites the others and Bookshelf shows a short bibliography. The
  `rreading-glasses-repair` CronJob (`kubernetes/prod/apps/media/rreading-glasses/app/`, its
  script's docstring says how) finds every Bookshelf author missing works it has cached,
  without a Hardcover lookup, and repairs them through upstream's own path (`DELETE` then
  `GET /work/<id>`), paced to Hardcover's daily budget. Its first nightly dry run
  (2026-10-22 07:15 UTC) listed 4 authors short by 27 works, as the session's check had; it
  now repairs (`DRY_RUN` "false"). The first repair, started by hand 2026-10-22, attached 26
  of the 27 (27 lookups; 4,973 of the day's budget left), so `DELETE` then `GET` works. One
  didn't: work 2813965 of Hardcover author 132049 (Bookshelf author 10). Its cached record
  names that author on all 99 editions, and no work of the same title is on the author's
  record, yet the record (295 works) lacks it, so the job failed as designed. Left: read the
  next nightly run (it tries that work again, one lookup); if it still won't attach, look at
  how rreading-glasses attaches a work whose author record was refreshed after it (upstream
  issue 602's area). Until then the job fails each night on it, and KubeJobFailed tickets it
  (the hand-started job's ticket was cleared by deleting it, 2026-10-22).
  **Pace any repair by hand to Hardcover's daily budget** (2026-10-18: about 2,000 repair
  lookups in an afternoon spent the token's whole day, and every uncached Bookshelf lookup
  failed for hours): read `rg_gql_ratelimit_remaining{bucket="daily"}` before and during a
  batch and stop well short of 0; one work every few seconds; never while Bookshelf is
  identifying new files, or several large authors at once. The budget (Hardcover's response
  headers, 2026-10-19): 5,000 lookups a day, reset at 00:00 UTC, and 60 a minute with bursts
  of 10; a re-fetched work costs about one, so keep a day's repairs to about 1,000. The
  HardcoverDailyBudget alerts (homelab.bookshelf) ticket both the low and the spent budget.
- **The second Proxmox host's NVMe drive (512 GB, the one carrying its guests) is at 86% of its
  rated wear** (`nvme_percentage_used_ratio`, 2026-10-10). The owner knows, decides when it's
  replaced, and chose what runs on it (a control plane and Pi-hole 1 since 2026-10-20): don't
  raise it again, and don't project its remaining life, which earlier estimates got wrong. The first host's 256 GB boot drive is at 66% (about 1.4 years). Every host's
  drives write 40 to 70 GB a day on lifetime average, far more than Prometheus did: once a few
  days of `node_disk_written_bytes_total` and `pve_disk_written_bytes` exist, find the writers
  (etcd, the workers' databases, images and logs, Proxmox's own files) and cut what can be.
  Found 2026-10-21 (7-day rates): the hosts' guest drives write 40 to 147 GB a day; the guests
  about 280 of the 470, the rest Proxmox's own. The CloudNativePG instances were the largest,
  about 4.5 GB a day each from forced 5-minute WAL switches (now hourly, `archive_timeout: 1h`).
  Left: each control plane writes 26 to 30 GB a day (its kube-apiserver about 5, the rest
  etcd, which isn't a pod: read it from the etcd scrape, `old-queues/QUEUE-monitoring.md` phase 5); both Prometheus
  replicas about 7 each; the first Docker VM 21; and the hosts' own share. Remeasure a week
  after the archive change.
  Alerts on wear and spare capacity are phase 5 of `old-queues/QUEUE-monitoring.md`.
- **Claude Code's Key Vault sign-in, checked from inside its container** (from
  `old-queues/QUEUE-azure-keyvault.md`): deployed 2026-10-21 (#206), Dockhand resolving 3/3
  references, but Entra has no sign-in by `k8s-homelab-claude-code` since. Left:
  `docker/claude-code/README.md`'s dry run from inside the container, `already the same` for
  each name.
- **Kea: the Stork agent on the standby** (from `old-queues/QUEUE-kea-ha.md`):
  `docker/kea-standby/` runs Kea alone; the agent's image (`homelab/kea-tools`, built on the
  host by the primary's stack) has to be built on the second Docker VM first. Until then Stork
  sees only the primary.

- **ManicTime over Tailscale Funnel, behind a self-hosted WAF** (`QUEUE-manictime-waf.md`,
  2026-11-11): the ManicTime client on a laptop and a Windows 365 VM (neither can run
  Tailscale) reaches the server over a public Funnel endpoint, fronted by a WAF with a GUI.
  Built and deployed: a **BunkerWeb Docker stack** on the funnel's VM (`docker/bunkerweb/`,
  DetectionOnly, UI reachable, off the memory-constrained cluster), the funnel repointed at it
  (#599, confirmed by `tailscale serve status`), and the in-cluster CRS `manictime-waf` release
  retired with `manictime-server`'s own Ingress re-enabled (this branch). Left: the owner
  enables the `bunkerweb` Dockhand webhook (#601), confirms a full ManicTime client sync over
  the funnel, then reviews hits in the UI and flips the WAF to blocking
  (`MODSECURITY_SEC_RULE_ENGINE: On`). Detail in `QUEUE-manictime-waf.md`.

## Cleanup

- **`docker/kea/tools/import_leases.py` reads its files in the locale's encoding**
  (`read_text()` with no `encoding=`, for the credentials file and the leases list): on Windows
  a non-ASCII byte in either reads wrong. One argument each; left for the next change to
  `docker/kea/`, since any change there makes Dockhand redeploy Kea, restarting DHCP.

- **YAML the hygiene scans can't parse is skipped without a word** (PR #650 open)
  (`scripts/tests/test_secrets_hygiene.py`, each scan's `except Exception: continue`): three
  tracked files hold tags the safe loader refuses (Home Assistant's `configuration.yaml`,
  configarr's `config.yml`, `devices/door-bt-proxy/door-bt-proxy.yaml`), so the Secret,
  entropy, env-var and public-IP scans never read them. The text scans (credential patterns,
  identifying data, the hook's shapes) still do. Left as is, a value in one of them gets past
  those four scans. The fix: load them with the unknown tags as plain values, or fail on an
  unparseable file outside a named list.

- **The removed Config Diff plugin's leftovers in NetBox's database** (found 2026-10-28, Run
  Command task 1407): its four object types (`netbox_config_diff.*`, pks 197-200) are still
  there, and likely its tables and migration records. The owner's, on the host, after a backup;
  the commands are in #198's description. Left, they're empty, but every `manage.py shell` in
  `netbox` prints a "skipping ObjectType ... stale row" line for each.

- **Tdarr's old server volume, `tdarr-server` (NFS), once its move to `tdarr-server-data`
  (nas-iscsi) is proven** (2026-10-27): the init container `copy-server-data` in
  `kubernetes/prod/apps/media/tdarr/app/helmrelease.yaml` copies it once (marker
  `.copied-from-nfs`). After Tdarr has run on the new volume for a while (libraries and
  settings intact, no "DB File Operation ... still in queue" in its log), remove the init
  container, the `server-nfs` volume and the `tdarr-server` PVC from git, then delete the
  claim and its released PV by hand (CLAUDE.md: prove the data exists elsewhere first).

- **A new `nas-iscsi` volume's first mount takes minutes, and its pod waits** (found
  2026-10-26, tdarr-cache, 200 GiB: about 12 minutes in `mkfs.ext4 -m 0 /dev/sdX`, in
  democratic-csi's node container, I/O-bound): `mkfs` discards the whole LUN first, which the
  Synology does slowly. The kubelet's first MountDevice times out at 2 minutes and retries
  until it ends. A Deployment with the Recreate strategy is down meanwhile. If it matters,
  give the `nas-iscsi` StorageClass mkfs options that skip the discard (`-E nodiscard`, if
  democratic-csi's synology-iscsi driver takes filesystem create options:
  `kubernetes/prod/system/democratic-csi/`); otherwise expect the wait for a large new volume.

- **No check catches a `raw` script Ansible can't split** (PR #652 open; found 2026-10-25, task 1302): Ansible
  splits a `raw` task's free-form text on quotes, comments included, so one bare apostrophe
  (`tasks/nas-bastion-keys.yml`, "ls's") failed the Synology run at loading, before any
  change. `--syntax-check` doesn't load `include_tasks` files, and the suite has no Ansible. A
  test that parses every `raw` task with `ansible.parsing.mod_args.ModuleArgsParser` (after
  `init_plugin_loader()`) when Ansible is installed, in `tests/test-ansible-hosts.py`, would
  have caught it; without one the next stray quote fails a run on the host.

- **calico-apiserver logs about 860 to 1,250 error lines an hour** (found 2026-10-22, the Logs
  dashboard's error table; cause read 2026-10-22; 1,250 by that afternoon): every one is a `GET
  /apis/projectcalico.org/v3` through the kube-apiserver's aggregation that the caller cut
  short ("Timeout or abort while handling", then three "Unhandled Error" lines for the same
  request: http2 stream closed, Handler timeout), about 350 such requests an hour, most on the
  replica running on a control-plane node. Benign, by Calico's maintainers (projectcalico/calico
  issues 7791 and 13079): aborted long-running requests through an aggregated API are logged
  as errors where a plain resource logs nothing; the Kubernetes fix (kubernetes/kubernetes PR
  131245) was closed unmerged. The APIService is Available, nothing is throttled
  (`calico-apiserver` at 10m CPU, no CFS throttling) and Calico works. Two ways to quiet it,
  neither done: drop those four messages from `calico-system` in Alloy before Loki (the
  monitoring stack's own change), or Calico's native v3 CRDs, which retire the aggregated API
  server (preview since Calico 3.32; this is 3.33.0), a Calico change for the owner to choose.
  Left as is, the lines fill the Logs dashboard's error table and hide real errors there.
- **Report Topology Views' two faults upstream** (found 2026-10-22; the text is in #266): NetBox's
  change-log API failed on the plugin's role-icon rows, fixed here by `patch_topology_views.py`
  in NetBox's image (#266, #277), and on `dcim.PortTemplateMapping`, fixed by NetBox 4.7.3
  (#290); every page of `/api/core/object-changes/` answers 200 since 2026-10-22. Nothing is
  filed on netbox-community/netbox-topology-views yet. Left unreported, every plugin release
  needs the patch checked again.

- **Drop `kea` from `kea-postgres` from 2026-10-24** (from `old-queues/QUEUE-kea-ha.md`): both
  Keas read `kea-db` since the 2026-10-17 cutover, and the old copy stays a week. Then the
  database goes from the first Docker VM's `kea-postgres`, `docker/kea/initdb/00-databases.sh`
  stops creating it, and Databasus stops dumping it (it still did on 2026-10-21).

## Later

- **Key Vault per app, with workload identity, so `cluster-secrets` can retire** (the owner,
  2026-10-24): today one service principal reads the whole vault, and the `azure-keyvault`
  store serves `flux-system` and namespaces labelled `homelab.local/keyvault: allowed`
  (opt-in, the first being the Tailscale exporter's). The end state: each app's
  ServiceAccount federated to an Azure identity holding "Key Vault Secrets User" on only its
  own secrets, a namespaced `SecretStore` per app, nothing secret stored in the cluster. It
  needs the Talos service-account issuer's OIDC discovery document and keys at a public URL
  Azure can fetch. Then move each app off `cluster-secrets` and retire it. A queue file of
  its own when started.
- **Vaultwarden's backup puts its archive password on 7z's command line** (found 2026-10-22):
  `ttionya/vaultwarden-backup` 1.27.2's `scripts/backup.sh` runs `7z a ... -p"${ZIP_PASSWORD}"`,
  so for the seconds the nightly archive takes, any process on the first Docker VM that lists
  processes reads `VAULTWARDEN_BACKUP_ZIP_PASSWORD`. Dockhand's backup feeds 7-Zip the
  password on its standard input instead (`docker/dockhand-backup/backup.sh`, `with_password`;
  7-Zip 24.09 reads it there). Report it upstream, or wrap the image the same way. Left, the
  vault's backup password is readable by whatever runs on that host during each backup.
- **Databasus's two alert emails on 2026-10-21 at 08:03 were refused** ("554 Transaction
  failed" from the cluster's SMTP relay): the relay's log (Loki, namespace `smtp-relay`) has
  Microsoft Graph answering 429 `ApplicationThrottled` at 08:03:52 and 08:04:51 UTC; none failed
  before or since. Left: if it recurs, a retry of a throttled send, in the relay or the sender.
  Left as is, an alert in a burst can be lost.

- **Point-in-time recovery for Grimmory's MariaDB** (`old-queues/QUEUE-mariadb.md`): on
  mariadb-operator 26.10.1 the agent logged "Starting binary log archiver" and archived nothing
  to Garage, added to a running MariaDB or configured from creation. Retry on a later operator
  release, on a scratch MariaDB first; until then a restore goes back to the nightly physical
  backup (03:40), up to a day of Grimmory's changes.

- **A new private value's first promotion is #189's live check** (`scripts/promote.py`,
  `varsub.pending_rows`): the next Secret capture promotes should list its row in
  `kubernetes/.local/keyvault-pending.yaml` plain, with its `template` entry, and its
  manifest be written once the value is in Key Vault and mapped with that entry. A row still
  base64 for a value that is text means capture's `secret_data` mark didn't reach
  `varsub.pending_rows`. Left, a new value can go into Key Vault base64 and reach its app
  encoded twice.
- **A promoted Secret's value that isn't text has no supported form**: Key Vault holds only
  text, and `scripts/tests/test_structure.py`'s `test_every_substituted_variable_is_defined`
  refuses a Secret's variable without its `{{ .NAME | b64enc }}` template entry (capture's
  pending note says so). None exists today. One route, untried: Key Vault holds its base64,
  and its `cluster-secrets.yaml` entry adds `decodingStrategy: Base64` to `remoteRef`, so the
  usual template line gives the Secret that base64 back; the structure test's
  `remoteRef == {key: ...}` check and `keyvault-secrets.ps1`'s listing would need to allow it.
  Left, the first such Secret can't be promoted.

- **Lidarr back to stable tags** (from 2026-10-18 it runs the nightly channel, pinned, for
  qBittorrent's API key; Renovate's `linuxserver/lidarr` rule follows nightlies only): once a
  stable release is past the nightly running, set `tag` in `prod/apps/media/lidarr/app/
  helmrelease.yaml` to it and remove that rule. Left alone, Lidarr stays on nightly builds.
- **Faster recovery from a node loss** (with the owner: a Talos control-plane change): every database now fails over in under a minute, but
  the app pods on a lost node wait out the default 5-minute
  `node.kubernetes.io/unreachable`/`not-ready` tolerations before moving. One place sets that
  for every pod: the API server's `--default-not-ready-toleration-seconds` and
  `--default-unreachable-toleration-seconds` (the DefaultTolerationSeconds admission plugin),
  in the Talos control planes' config: about 60 seconds, rolled node by node with `talosctl
  patch mc --mode=no-reboot` (tofu/CLAUDE.md), then the OpenTofu apply the owner confirms.
- **Proxmox host cleanup.**
  - Once kernel 7.0 has run cleanly for a couple of weeks (from about 2026-10-16), set
    `remove_old_kernels: true` on the Proxmox inventory and run the upgrade template. Read
    2026-10-22: `6.14.11-4` is already gone; four hosts have `6.14.11-9`, `7.0.14-20` and
    `7.0.14-22` (running), the fifth only 7.0 kernels, and the daily check lists nothing to
    remove. Every run lists what it would remove.
  - Don't run `zpool upgrade` unless a new ZFS feature is needed.

- **Ansible for the hosts outside the cluster**, so their hand-made setup
  can be rebuilt from git instead of from notes:
  - **Docker VM:** netplan (its three network legs, routing tables and rule
    priorities), the nft scripts and their systemd units for the DMZ marks and the
    `DOCKER-USER` rules for Tailscale, sysctls, Dockhand's own compose file and the
    certificate-sync cron. Docker (`dockerhost-deploy.yml`) and the management return path
    (`tasks/management-routing.yml`) are done.
  - **Proxmox hosts:** `ansible/proxmox-setting.yml` holds the ZFS ARC cap, the ACME
    certificates and the NAS block storage (all applied), `debian-baseline.yml` the common
    packages, and `proxmox-update.yml` the kernel cleanup. Still to add there: repositories.
  - **Pi-hole:** `ansible/pihole-setting.yml` sets what nebula-sync can't copy
    (`misc.dnsmasq_lines`) on both, from Semaphore. Everything else (local
    records such as `vaultwarden-direct`, CNAMEs, lists, `bogusPriv`) lives on
    Pi-hole 1 and is copied to Pi-hole 2 by nebula-sync, so losing both would
    lose it: a scheduled Teleporter export to Garage would cover that.
  - **Named logins instead of root:** the owner's account with sudo is on every machine
    (`debian-baseline.yml`, run 2026-10-10). Once it's proven everywhere: remove the owner's
    key from root's `authorized_keys` (on the Proxmox hosts the shared
    `/etc/pve/priv/authorized_keys`), and set `sshd` to `PasswordAuthentication no` and
    `PermitRootLogin prohibit-password` (never `no`: the Proxmox hosts and Semaphore log in
    as root by key), from a playbook that first checks the named login works.
  - **Scheduled check-mode runs in Semaphore:** weekly since 2026-10-22 (schedules 14-17, the
    Setting templates with `dry_run`; pending updates daily already). A failed run is a Zammad
    ticket (the bridge's `/semaphore` route, the project's Alert on, 2026-10-22). Left: a run
    that finds drift still succeeds, its `changed=` count only in the log; consider failing a
    check run that would change something.

  The inventory and every address stay out of this public repo (a
  gitignored inventory, or values from Vaultwarden).
- **OpenTofu for the rest of what's created through APIs** (decision 9; the Proxmox guests and
  Cloudflare's DNS records are done, `tofu/`, `old-queues/QUEUE-terraform.md`):
  - **Cloudflare:** the tunnel's public hostnames.
  - **The *arr settings:** download clients, root folders, auth and
    Prowlarr's app links, through the devopsarr providers. This is the
    alternative to a small in-cluster Job calling the apps' APIs, which
    needs no state file.
  - **Dockhand:** its Git credentials, the Git stacks it deploys from
    `docker/<stack>/` and their variables, plus its own settings and login,
    through the community `kalebharrison/dockhand` provider (unofficial,
    with known gaps, so a Dockhand update can break it). Dockhand can't set
    itself up: Ansible installs it on the VM, then Terraform configures it.
- **The PC's Claude sessions get API tokens of their own** (found 2026-10-20): local
  sessions on separate forks may be given copies of the claude-code container's
  `~/.semaphore-token` and `~/.netbox-token` (`/opt/claude-code/home/` on the Docker host),
  so one token serves two machines, and revoking it cuts off both. Make a Semaphore user and
  a NetBox token for the PC sessions instead, each revocable on its own, as the cluster
  access already is (`claude-code` ServiceAccount vs the PC's admin kubeconfig).
- **Stork's agent exports only some subnets' lease figures after a restart** (found 2026-10-22):
  since the kea stack's redeploy recreated `stork-agent` (2.5.1) that afternoon,
  `kea_dhcp4_addresses_assigned_total` exists for subnets 227 and 237 only, not 107 (38 leases)
  or 250, though Kea's own `statistic-get-all` has all four; after the next restart (16:25 EDT)
  it was 237 and 250, so each restart drops a different set. Homepage and the overview
  dashboard read Kea's own counts from `kea-ha-exporter` instead (`docker/kea/README.md`), so
  nothing here reads Stork's figures now. Left: an upstream report to Stork, before anything is
  built on its metrics again.
- **Kea LFC off for Stork's Leases List: backfill in progress, watch file growth** (set
  2026-11-07, #586 deployed): `lfc-interval: 0` is live on both nodes (config-get confirms;
  kea-dhcp4 recreated 2026-11-07 22:50Z). Stork's agent snoops only the live `kea-leases4.csv`;
  the restart loaded all 45 leases into memory but did NOT fold the old `kea-leases4.csv.2` into
  the live file, so the list backfills as devices renew — subnet 227 (lease 3600s) within the
  hour, subnet 107's 42 over ~6-12h (lease 43200s) — then stays full with no more rotation. Left:
  once it reaches ~45, confirm; with no LFC the file grows append-only (Kea de-dupes on load), so
  if it bloats, move the lease backend to PostgreSQL (the reservations' database already). NOTE
  for the next kea-dhcp4.conf change: a Dockhand redeploy cycles only stork-agent + the init
  containers, not kea-dhcp4 (it bind-mounts the conf, whose content change doesn't recreate it) -
  force-recreate kea-dhcp4 on both nodes to apply it.
- **Immich's storage-template migration fails for some files** (found 2026-10-22: 19 failures
  beside 42 successes in 12 hours of its log, after the OneDrive import): read why before the
  duplicate review. Left, those files stay where they were uploaded, outside the template's
  layout.

- **Lease names into DNS** (from `old-queues/QUEUE-kea-ha.md`): Kea's DDNS to the Pi-holes, or
  a sync; its own decision when it's taken up. Until then a device is reachable by name only
  if NetBox has it.
- **Immich's PostgreSQL, when an Immich release calls for it** (from
  `old-queues/QUEUE-updates.md`): `immich-postgres` runs `cloudnative-vectorchord:16-1.1.1`
  (Debian 12), which is supported; it moves when an Immich release's notes ask for a newer
  PostgreSQL or VectorChord, as the others did (`old-queues/QUEUE-postgres18.md`), on a
  VectorChord image of the new major. Immich 3.3.5's notes, read 2026-10-22, ask for neither.
- **Kubernetes 1.36.5 -> 1.37.1** (Renovate's #9, held since 2026-10-15; from
  `old-queues/QUEUE-updates.md`): until Flux (2.9.6 lists 1.34-1.36), cert-manager (1.21.2,
  1.33-1.36; 1.22 due about 2026-11), External Secrets (2.13.0 lists 1.36) and CloudNativePG
  (1.30.1, 1.34-1.36) support it; Talos 1.14 and Calico 3.33 already do, and no removed API is
  in use. Then `kubernetes_version` in `tofu/proxmox/talos-config.tf` in a commit,
  `ansible/kubernetes-update.yml` (its dry run first), the OpenTofu job, and afterwards the
  claude-code image's `KUBECTL_VERSION`.
- **PyYAML's pin in the sync jobs, once it has Python 3.15 wheels** (PR #653 open: PyYAML 6.0.4
  ships cp315 wheels incl. `musllinux_1_2_x86_64`, confirmed 2026-12-10): Python 3.15.1 is in
  (#14 and #300, merged 2026-10-23 before PyYAML had them; read back 2026-10-25: the Grimmory,
  media and Organizr sync jobs each succeeded on `python:3.15.1-alpine`, Baby Buddy's MCP pod
  Ready on 3.15.1). PyYAML 6.0.3, still its newest, has no cp315 wheels, so the four build it
  from source at every start. When a release has them (`pip download --only-binary=:all:
  --python-version 3.15`, for `musllinux_1_2_x86_64` and the `manylinux` tags), move the
  three jobs' `pyyaml==6.0.3` pin to it, since Renovate can't see a pin inside a command.
  Left, each run spends its first minute building PyYAML.

- **Authentik's proxy outpost can't hold its websocket to Authentik** (`ak-outpost-default-proxy-outpost`,
  "reconnecting websocket in 300s", attempt 176 on 2026-11-03, "peer closed connection without
  sending TLS close_notify"). It still loads its providers through the API, but only now and then,
  so a new forward-auth provider (a blueprint's) waits for that load, and changes to a session
  aren't pushed. Find where the connection is closed (the outpost's `AUTHENTIK_HOST`, the server,
  Traefik) and fix it.

## Working queue files

- [QUEUE-n8n-zammad.md](QUEUE-n8n-zammad.md) (about 95%): the bridge is gone and every source tickets through n8n; left, a real Databasus notification and a container down past its hold, read back.
- [QUEUE-resource-limits.md](QUEUE-resource-limits.md) (about 90%): requests and limits on every container; the week-long recheck merged (#572-#577); left, the databases read back after #577, the Docker VM's containers, ManicTime's priority class and the CPU cap (the owner's).
- [QUEUE-kept.md](QUEUE-kept.md) (about 80%): Kept deployed and backed up; left, the owner's first account and recovery kit, then a restore test of `kept-db`.
- [QUEUE-tailscale.md](QUEUE-tailscale.md) (about 75%): the policy applied and the exporter live; left, the travel router's new tag (the owner) and its old one dropped, and a second subnet router later.
- [QUEUE-bastion.md](QUEUE-bastion.md) (about 70%): Termix live with SSO, the bastion key on every host; left, an alert for an unmerged Termix release, then Docker, Kubernetes and cloud.
- [QUEUE-network-monitoring.md](QUEUE-network-monitoring.md) (about 60%): SNMPv3 and syslog from the switch and the firewall; left, the switch's syslog parsing, alerts once real lines are seen, and CloudGen's MIB later.
- [QUEUE-kiosk.md](QUEUE-kiosk.md) (about 40%): the wall display's share link works; left, the dashboard on the screen, the deploy template and run (the owner), and more tiles.

The percentages are estimates as of 2026-10-31 (resource-limits 2026-11-07), from each file's checklist weighed by the
size of what's left; update one when its file changes. A long job gets a `QUEUE-<task>.md` at
the repo root; `CLAUDE.md` says when. A
finished one moves to `old-queues/`, whose README indexes what each settled and which checks
came back negative.

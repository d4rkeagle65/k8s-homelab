# Codeman

[Codeman](https://github.com/Ark0N/Codeman) is a self-hosted "mission control"
dashboard for AI coding agents (Claude Code among several). Each session is an
isolated **case** container Codeman spawns on the host's Docker daemon
(Docker-outside-of-Docker), driven from a browser. It runs on the **second Docker
VM**, deployed by Dockhand through the VM's Hawser agent. This is a trial
alongside `docker/clauster/` (a different take on the same idea).

## Why this stack is unusual

Codeman owns its own code: its compose **builds from, and bind-mounts, a clone of
its own repo**, and it updates itself in place (App Settings → Updates) by
git-pulling that clone. Hawser only gets the compose *content* (no build context),
so this stack builds from a clone kept on the VM at `/opt/codeman/src` instead of
from this folder. Turn on **"Build images on deploy"** for the stack in Dockhand.
There's **no webhook**: a redeploy rebuilds and restarts Codeman, ending its
running cases, so redeploy by hand.

## Security

Codeman mounts the **host Docker socket** and so controls the VM's Docker —
**root-equivalent on that host**. Its own password is the only gate, so it is
published on **loopback only**; reach it with an SSH tunnel. Cases run their agent
with `--dangerously-skip-permissions` by default. Keep this in mind before
widening access (e.g. a Traefik + Authentik route like Clauster's — a possible
follow-up, not done here).

## One-time setup (owner, on the VM)

1. **Clone Codeman** on the VM: `git clone https://github.com/Ark0N/Codeman.git /opt/codeman/src`
2. **Folders:** `sudo mkdir -p /opt/codeman/{appdata,cases} && sudo chown -R 1000:1000 /opt/codeman`
3. **Password:** put a strong password in Key Vault as `CODEMAN-PASSWORD` (HTTP Basic, user `admin`).
4. **Socket group:** `stat -c '%g' /var/run/docker.sock` on the VM, and set `DOCKER_SOCKET_GID`
   to it in the stack's Dockhand environment (compose falls back to `999`).
5. **Dockhand:** add the stack to the second Docker VM's environment, bind Key Vault as its secret
   provider (empty selector), turn on **"Build images on deploy"**, deploy. The first start builds
   the server image from `/opt/codeman/src`; the first Docker case auto-builds the agent image.
6. **Claude login:** open the UI (step below), start a Shell/Terminal session, and sign Claude in
   there; the login persists in `/opt/codeman/appdata`. New cases with "Mount host credentials" on
   inherit it.

## Reaching the UI

```powershell
ssh -L 3000:localhost:3000 <your-user>@<the second Docker VM>
```

Then browse `http://localhost:3000` and log in (`admin` + the Key Vault password).
Phone access uses Codeman's single-use QR tokens shown in the desktop UI.

## Updating

Codeman updates its own code in place (App Settings → Updates), which git-pulls
`/opt/codeman/src` and rebuilds in the container. A Dockhand redeploy also rebuilds
from that clone. Either restarts Codeman and ends running cases.

## Variables

See `.env` (Key Vault references, resolved by Dockhand at deploy) and the
`codeman:` block in `docker/secret-names.yaml`. `DOCKER_SOCKET_GID` is left blank
in `.env` and set per-host in Dockhand.

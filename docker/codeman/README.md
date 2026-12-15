# Codeman

[Codeman](https://github.com/Ark0N/Codeman) is a self-hosted "mission control"
dashboard for AI coding agents (Claude Code among several). Each session is an
isolated **case** container Codeman spawns on the host's Docker daemon
(Docker-outside-of-Docker), driven from a browser. It runs on the **second Docker
VM**, deployed by Dockhand through the VM's Hawser agent. This is a trial
alongside `docker/clauster/` (a different take on the same idea).

## Why this stack is unusual

Codeman owns its own code: it **bind-mounts a clone of its own repo** and updates
itself in place (App Settings → Updates) by git-pulling that clone. Its image
(`homelab/codeman:local`: Codeman's `codeman:local` plus this folder's `Dockerfile`, which
adds this repo's tools) is built **on the VM's host**, not by Dockhand — Dockhand's build
runs where it can't see the host checkout at `/opt/codeman/src`, so the stack only
**runs** the pre-built image (`pull_policy: never`). You build the images on the host
once (below), and again only when a Dockerfile changes; the in-container
self-updater handles ordinary code updates. There's **no webhook**: a redeploy
restarts Codeman, ending its running cases, so redeploy by hand.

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
5. **Build the images on the host** (a plain `docker build` on the VM finds the checkout,
   Dockhand's build can't). Codeman's first: `cd /opt/codeman/src && docker build -f
   docker/server.Dockerfile --build-arg CODEMAN_RUNTIME_USER=codeman --build-arg PUID=1000
   --build-arg PGID=1000 -t codeman:local .` — slow (~10+ min cold: npm install + build + a
   native compile). Then this folder's `Dockerfile` on top of it, which copies no files, so it
   builds from `main` with no context: `curl -fsSL
   https://raw.githubusercontent.com/<owner>/<repo>/main/docker/codeman/Dockerfile | docker
   build -t homelab/codeman:local -`. It adds kubectl, flux, helm, OpenTofu, `gh`, PowerShell
   and Python 3.13 with the scripts' packages; credentials still go in the home folder.
6. **Dockhand:** add the stack to the second Docker VM's environment, bind Key Vault as its secret
   provider (empty selector), leave **"Build images on deploy" off**, and deploy — it runs the image
   you built. The first Docker case auto-builds the agent image.
7. **Claude login:** open the UI (below), start a Shell/Terminal session, and sign Claude in there;
   the login persists in `/opt/codeman/appdata`. New cases with "Mount host credentials" on inherit it.

## Reaching the UI

```powershell
ssh -L 3000:localhost:3000 <your-user>@<the second Docker VM>
```

Then browse `http://localhost:3000` and log in (`admin` + the Key Vault password).
Phone access uses Codeman's single-use QR tokens shown in the desktop UI.

## Updating

Codeman updates its own code in place (App Settings → Updates), which git-pulls
`/opt/codeman/src` and rebuilds inside the container (ending running cases). The images
need a host rebuild only when a Dockerfile changes: Codeman's (rebuild both, in step 5's
order) or this folder's, including Renovate's version bumps (rebuild `homelab/codeman:local`).
Then redeploy.

## Variables

See `.env` (Key Vault references, resolved by Dockhand at deploy) and the
`codeman:` block in `docker/secret-names.yaml`. `DOCKER_SOCKET_GID` is left blank
in `.env` and set per-host in Dockhand.

# syntax=docker/dockerfile:1
# Clauster (self-hosted web UI for spawning/managing Claude Code remote-control
# bridges) with the `claude` CLI baked in. Clauster doesn't vendor claude and its
# own image is Alpine (musl), where Anthropic's signed Debian `claude` won't run,
# so this is a Debian base with Claude Code from the signed apt repo (the same
# method as docker/claude-code) plus `clauster` from PyPI. It also carries the same
# repo tooling as docker/claude-code -- kubectl, flux, helm, OpenTofu, PowerShell,
# the GitHub CLI, and the Python packages scripts/ and its tests need -- so the
# bridges can do this repo's work. See docker/claude-code/Dockerfile for the
# per-tool notes; the same Renovate annotations keep the versions in step.
#
# Built and pushed to ghcr.io/d4rkeagle65/clauster by
# .github/workflows/clauster-image.yml; the docker/clauster stack (on the second
# Docker VM, via Hawser) pulls it. Hawser gets no build context, so the stack
# can't build this itself -- hence the registry image.
FROM debian:trixie-slim

# Claude Code's release channel: stable (about a week old) or latest.
ARG CLAUDE_CODE_CHANNEL=stable
# renovate: datasource=pypi depName=clauster
ARG CLAUSTER_VERSION=1.7.0
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# Base tools + Claude Code and the GitHub CLI from their signed apt repos (the
# Claude Code key is checked against Anthropic's published fingerprint before apt
# trusts it), + Python for Clauster. The extra CLI tools match docker/claude-code.
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ca-certificates curl gnupg git tmux jq less nano openssh-client \
        dnsutils iputils-ping netcat-openbsd procps python3 python3-venv \
        libicu76 && \
    install -d -m 0755 /etc/apt/keyrings && \
    curl -fsSL https://downloads.claude.ai/keys/claude-code.asc \
        -o /etc/apt/keyrings/claude-code.asc && \
    gpg --show-keys --with-colons /etc/apt/keyrings/claude-code.asc \
        | grep -q '^fpr:::::::::31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE:' && \
    echo "deb [signed-by=/etc/apt/keyrings/claude-code.asc] https://downloads.claude.ai/claude-code/apt/${CLAUDE_CODE_CHANNEL} ${CLAUDE_CODE_CHANNEL} main" \
        > /etc/apt/sources.list.d/claude-code.list && \
    curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
        -o /etc/apt/keyrings/githubcli-archive-keyring.gpg && \
    echo "deb [signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
        > /etc/apt/sources.list.d/github-cli.list && \
    apt-get update && \
    apt-get install -y --no-install-recommends claude-code gh && \
    rm -rf /var/lib/apt/lists/*

# kubectl: the raw binary and its .sha256 (which holds only the hash).
# renovate: datasource=github-releases depName=kubernetes/kubernetes
ARG KUBECTL_VERSION=1.36.5
RUN --mount=type=cache,target=/dl,sharing=locked \
    arch="$(dpkg --print-architecture)" && cd /dl && \
    base="https://dl.k8s.io/release/v${KUBECTL_VERSION}/bin/linux/${arch}" && \
    f="kubectl-${KUBECTL_VERSION}-${arch}" && \
    { [ -s "$f" ] || { curl -fsSL -o "$f.part" "$base/kubectl" && mv -f "$f.part" "$f"; }; } && \
    echo "$(curl -fsSL "$base/kubectl.sha256")  $f" | sha256sum -c - && \
    install -m 0755 "$f" /usr/local/bin/kubectl

# flux
# renovate: datasource=github-releases depName=fluxcd/flux2
ARG FLUX_VERSION=2.9.6
RUN --mount=type=cache,target=/dl,sharing=locked \
    arch="$(dpkg --print-architecture)" && cd /dl && \
    f="flux_${FLUX_VERSION}_linux_${arch}.tar.gz" && \
    rel="https://github.com/fluxcd/flux2/releases/download/v${FLUX_VERSION}" && \
    { [ -s "$f" ] || { curl -fsSL -o "$f.part" "$rel/${f}" && mv -f "$f.part" "$f"; }; } && \
    curl -fsSL "$rel/flux_${FLUX_VERSION}_checksums.txt" | grep " ${f}\$" | sha256sum -c - && \
    tar -xzf "${f}" -C /usr/local/bin flux

# helm
# renovate: datasource=github-releases depName=helm/helm
ARG HELM_VERSION=4.3.1
RUN --mount=type=cache,target=/dl,sharing=locked \
    arch="$(dpkg --print-architecture)" && cd /dl && \
    f="helm-v${HELM_VERSION}-linux-${arch}.tar.gz" && \
    { [ -s "$f" ] || { curl -fsSL -o "$f.part" "https://get.helm.sh/${f}" && mv -f "$f.part" "$f"; }; } && \
    curl -fsSL "https://get.helm.sh/${f}.sha256sum" | sha256sum -c - && \
    tar -xzf "${f}" --strip-components=1 -C /usr/local/bin "linux-${arch}/helm"

# OpenTofu
# renovate: datasource=github-releases depName=opentofu/opentofu
ARG TOFU_VERSION=1.11.0
RUN --mount=type=cache,target=/dl,sharing=locked \
    arch="$(dpkg --print-architecture)" && cd /dl && \
    f="tofu_${TOFU_VERSION}_linux_${arch}.tar.gz" && \
    rel="https://github.com/opentofu/opentofu/releases/download/v${TOFU_VERSION}" && \
    { [ -s "$f" ] || { curl -fsSL -o "$f.part" "$rel/${f}" && mv -f "$f.part" "$f"; }; } && \
    curl -fsSL "$rel/tofu_${TOFU_VERSION}_SHA256SUMS" | grep " ${f}\$" | sha256sum -c - && \
    tar -xzf "${f}" -C /usr/local/bin tofu

# PowerShell for scripts/*.ps1, best-effort in its own layer: a download or
# checksum failure warns and leaves pwsh out rather than failing the image
# (scripts/*.ps1 can't be checked in it then), while the tools above stay fatal
# on a bad checksum. Its hashes.sha256 is UTF-16 with CRLF, so it's decoded
# (tr strips the NULs and CRs) before the check; grep -a keeps grep in text mode
# past the byte-order mark.
# renovate: datasource=github-releases depName=PowerShell/PowerShell
ARG PWSH_VERSION=7.6.9
RUN --mount=type=cache,target=/dl,sharing=locked \
    arch="$(dpkg --print-architecture)" && cd /dl && \
    pa="$([ "${arch}" = amd64 ] && echo x64 || echo "${arch}")" && \
    f="powershell-${PWSH_VERSION}-linux-${pa}.tar.gz" && \
    rel="https://github.com/PowerShell/PowerShell/releases/download/v${PWSH_VERSION}" && \
    { { [ -s "$f" ] || { curl -fsSL -o "$f.part" "$rel/${f}" && mv -f "$f.part" "$f"; }; } && \
        curl -fsSL "$rel/hashes.sha256" \
            | tr -d '\000\r' | grep -a " \*${f}\$" | sed 's/ \*/  /' | sha256sum -c - && \
        install -d /opt/microsoft/powershell && \
        tar -xzf "${f}" -C /opt/microsoft/powershell && \
        chmod 0755 /opt/microsoft/powershell/pwsh && \
        ln -s /opt/microsoft/powershell/pwsh /usr/local/bin/pwsh && \
        echo "PowerShell ${PWSH_VERSION} installed."; } || \
    echo "WARNING: PowerShell ${PWSH_VERSION} not installed (download or checksum verification failed); scripts/*.ps1 cannot be checked in this image." >&2

# Clauster from PyPI (the PyPI `clauster` package is github.com/schubydoo/clauster)
# into a venv -- the [pty] extra enables the live terminal view -- plus the Python
# packages scripts/ and its tests use (the same as docker/claude-code: ruamel.yaml,
# pytest, and ansible-core). pip's download cache is a BuildKit cache mount, reused
# across rebuilds.
RUN --mount=type=cache,target=/root/.cache/pip \
    python3 -m venv /opt/venv && \
    /opt/venv/bin/pip install "clauster[pty]==${CLAUSTER_VERSION}" \
        'ruamel.yaml>=0.18' 'pytest>=8.0' 'ansible-core>=2.19'

# Runtime user (uid 1000), HOME=/config -- mirrors Clauster's official image so its
# config/state land in the /config volume and `claude` logs in to /config/.claude.
RUN useradd --uid 1000 --home-dir /config --shell /bin/bash clauster

ENV PATH=/opt/venv/bin:$PATH \
    CLAUSTER_HOME=/config \
    CLAUSTER_CONFIG=/config/clauster.yml \
    CLAUSTER_HOST=0.0.0.0 \
    CLAUSTER_PORT=7621 \
    CLAUSTER_SETUP_HOST=0.0.0.0 \
    CLAUSTER_LOG_FORMAT=json \
    PYTHONUNBUFFERED=1 \
    LANG=C.UTF-8 \
    TERM=xterm-256color

USER clauster
WORKDIR /config
EXPOSE 7621
CMD ["clauster", "run"]

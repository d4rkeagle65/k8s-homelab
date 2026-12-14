# syntax=docker/dockerfile:1
# Clauster (self-hosted web UI for spawning/managing Claude Code remote-control
# bridges) with the `claude` CLI baked in. Clauster doesn't vendor claude and its
# own image is Alpine (musl), where Anthropic's signed Debian `claude` won't run,
# so this is a Debian base with Claude Code from the signed apt repo (the same
# method as docker/claude-code) plus `clauster` from PyPI.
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

# Base tools + Claude Code from its signed apt repo (the key is checked against
# Anthropic's published fingerprint before apt trusts it), + Python for Clauster.
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ca-certificates curl gnupg git tmux jq less nano \
        python3 python3-venv libicu76 && \
    install -d -m 0755 /etc/apt/keyrings && \
    curl -fsSL https://downloads.claude.ai/keys/claude-code.asc \
        -o /etc/apt/keyrings/claude-code.asc && \
    gpg --show-keys --with-colons /etc/apt/keyrings/claude-code.asc \
        | grep -q '^fpr:::::::::31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE:' && \
    echo "deb [signed-by=/etc/apt/keyrings/claude-code.asc] https://downloads.claude.ai/claude-code/apt/${CLAUDE_CODE_CHANNEL} ${CLAUDE_CODE_CHANNEL} main" \
        > /etc/apt/sources.list.d/claude-code.list && \
    apt-get update && \
    apt-get install -y --no-install-recommends claude-code && \
    rm -rf /var/lib/apt/lists/*

# Clauster from PyPI (the PyPI `clauster` package is github.com/schubydoo/clauster),
# into a venv. The [pty] extra enables the live terminal view.
RUN python3 -m venv /opt/venv && \
    /opt/venv/bin/pip install --no-cache-dir "clauster[pty]==${CLAUSTER_VERSION}"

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

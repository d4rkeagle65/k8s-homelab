# syntax=docker/dockerfile:1
# Codeman's own image (codeman:local, built on the VM from Codeman's checkout)
# plus the tools this repo's work needs, the same set and versions as
# docker/claude-code/Dockerfile: kubectl, flux, helm, OpenTofu, the GitHub CLI,
# PowerShell, and Python 3.13 with the scripts' packages and ansible-core.
# Built on the VM's host after codeman:local, and again whenever either changes
# (README.md). Nothing here adds a credential: a kubeconfig or token still has
# to reach the home folder.
FROM codeman:local

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# Base tools the lanes have and Codeman's image lacks, then the GitHub CLI from
# its own signed repository. libicu72 is PowerShell's (bookworm's ICU).
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        jq less nano dnsutils iputils-ping netcat-openbsd libicu72 && \
    install -d -m 0755 /etc/apt/keyrings && \
    curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
        -o /etc/apt/keyrings/githubcli-archive-keyring.gpg && \
    chmod go+r /etc/apt/keyrings/githubcli-archive-keyring.gpg && \
    echo "deb [signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
        > /etc/apt/sources.list.d/github-cli.list && \
    apt-get update && \
    apt-get install -y --no-install-recommends gh && \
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

# OpenTofu, kept equal to Semaphore's (renovate.json's opentofu rule).
# renovate: datasource=github-releases depName=opentofu/opentofu
ARG TOFU_VERSION=1.11.0
RUN --mount=type=cache,target=/dl,sharing=locked \
    arch="$(dpkg --print-architecture)" && cd /dl && \
    f="tofu_${TOFU_VERSION}_linux_${arch}.tar.gz" && \
    rel="https://github.com/opentofu/opentofu/releases/download/v${TOFU_VERSION}" && \
    { [ -s "$f" ] || { curl -fsSL -o "$f.part" "$rel/${f}" && mv -f "$f.part" "$f"; }; } && \
    curl -fsSL "$rel/tofu_${TOFU_VERSION}_SHA256SUMS" | grep " ${f}\$" | sha256sum -c - && \
    tar -xzf "${f}" -C /usr/local/bin tofu

# PowerShell for scripts/*.ps1, best-effort as in the lanes' image: a failed
# download or checksum warns and leaves pwsh out. hashes.sha256 is UTF-16 with
# CRLF, so tr strips the NULs and CRs and grep -a reads past the byte-order mark.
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

# Python for scripts/ and its tests: bookworm's python3 is 3.11 and the scripts
# need 3.12 or later, so uv (in Codeman's image) installs 3.13 outside the home
# folder, which is a bind mount that would hide it. The packages are
# scripts/requirements*.txt's plus ansible-core, as in the lanes' image.
ARG PYTHON_VERSION=3.13
RUN --mount=type=cache,target=/root/.cache/uv \
    UV_PYTHON_INSTALL_DIR=/opt/uv-python uv venv --python "${PYTHON_VERSION}" /opt/venv && \
    uv pip install --python /opt/venv/bin/python 'ruamel.yaml>=0.18' 'pytest>=8.0' 'ansible-core>=2.19' && \
    chmod -R a+rX /opt/uv-python /opt/venv

# The venv first on PATH, so python3 is 3.13 with those packages. Codeman's
# self-updater compiles node-pty with node-gyp, which runs on 3.13 too.
ENV PATH=/opt/venv/bin:$PATH

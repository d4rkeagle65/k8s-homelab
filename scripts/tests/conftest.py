"""Shared fixtures for the GitOps repo test suite.

Run with `pytest scripts/tests` from the repo root, or `pytest` from
anywhere inside the repo (pytest walks up looking for tests/ automatically).
The repo root is located relative to this file (repo_root/scripts/tests/
conftest.py), not the current working directory, so it works either way.
"""

from __future__ import annotations

import copy
import subprocess
from pathlib import Path

import pytest
from ruamel.yaml import YAML
from ruamel.yaml.composer import ComposerError
from ruamel.yaml.nodes import MappingNode, ScalarNode, SequenceNode

REPO_ROOT = Path(__file__).resolve().parents[2]

_yaml = YAML(typ="safe", pure=True)


def _keep_unknown_tag(constructor, tag_suffix, node):
    """Load an application-specific YAML tag as its plain underlying value instead of refusing
    the whole document. Home Assistant (`!secret`, `!include`), ESPHome (`!lambda`) and
    configarr use such tags; without this the safe loader raised and the hygiene scans skipped
    those files entirely, so a leaked value in one went unscanned. The tag is dropped and only
    its scalar/sequence/mapping content is kept, which is all the scans read."""
    if isinstance(node, ScalarNode):
        return constructor.construct_scalar(node)
    if isinstance(node, SequenceNode):
        return constructor.construct_sequence(node, deep=True)
    if isinstance(node, MappingNode):
        return constructor.construct_mapping(node, deep=True)
    return None


# "" matches every tag prefix, but only as the fallback for tags that have no exact constructor
# (the standard str/int/map/seq tags keep theirs), so this catches just the unknown ones.
_yaml.constructor.add_multi_constructor("", _keep_unknown_tag)


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def all_files(repo_root: Path) -> list[Path]:
    """Every git-tracked file in the repo (staged files included), via
    `git ls-files`. Untracked and .gitignored files are excluded on purpose:
    these checks vet what gets COMMITTED, and .gitignore owns the exclusion
    list (root CLAUDE.md: "Select files through git"). A .gitignored local file
    (e.g. a devices/*/secrets.yaml, or the kubernetes/.local/ store) is not
    committed, so it is not tested.

    Falls back to a filesystem walk only when git isn't available -- then it
    scans everything, and the per-test .local/.gitignore filters still apply.
    """
    try:
        out = subprocess.run(
            ["git", "-C", str(repo_root), "ls-files", "-z"],
            capture_output=True, check=True,
        ).stdout
        tracked = [repo_root / rel for rel in out.decode("utf-8").split("\0") if rel]
        files = [p for p in tracked if p.is_file()]
        if files:
            return files
    except (OSError, UnicodeDecodeError, subprocess.CalledProcessError):
        pass
    return [
        p
        for p in repo_root.rglob("*")
        if p.is_file() and ".git" not in p.relative_to(repo_root).parts
    ]


@pytest.fixture(scope="session")
def all_yaml_files(all_files: list[Path]) -> list[Path]:
    return [p for p in all_files if p.suffix in (".yaml", ".yml")]


# Each file parsed once a session: ruamel's pure-Python parser takes about 5 seconds over the
# repo's YAML, and several tests read every file. Keyed by path, size and mtime, so a file a test
# writes is read afresh; an error is kept and raised again, as a fresh parse would.
_parsed: dict[tuple, tuple] = {}


def _documents(path: Path) -> list:
    st = path.stat()
    key = (str(path), st.st_size, st.st_mtime_ns)
    if key not in _parsed:
        try:
            _parsed[key] = ("ok", list(_yaml.load_all(path.read_text(encoding="utf-8"))))
        except Exception as e:  # noqa: BLE001 - kept to raise again for the caller to judge
            _parsed[key] = ("error", e)
    kind, value = _parsed[key]
    if kind == "error":
        raise value
    return value


@pytest.fixture(scope="session")
def load_yaml():
    """A file's one YAML document (None when it has none), as YAML.load gives it: a file of
    several documents raises ComposerError. Each call gets its own copy, so a test may change
    what it's given. A scan that skips a file it can't load uses load_yaml_all, or it skips
    every file of several documents unread."""
    def _load(path: Path):
        docs = _documents(path)
        if len(docs) > 1:
            raise ComposerError("expected a single document in the stream", None,
                                "but found another document", None)
        return copy.deepcopy(docs[0]) if docs else None

    return _load


@pytest.fixture(scope="session")
def load_yaml_all():
    """Every YAML document in a file, as YAML.load_all gives them, each call its own copy."""
    return lambda path: copy.deepcopy(_documents(path))


@pytest.fixture(scope="session")
def allowlist(repo_root: Path) -> set[str]:
    """Exact strings the secret/entropy scan should not flag.

    One entry per line in docs/secrets-scan-allowlist.txt (repo-relative,
    optional). Use this only for confirmed-safe values a scan flags by
    mistake (e.g. a legitimately high-entropy but non-secret string) --
    never to silence a real finding. `#`-prefixed lines are comments.
    """
    path = repo_root / "docs" / "secrets-scan-allowlist.txt"
    if not path.exists():
        return set()
    entries = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            entries.add(line)
    return entries

"""
How each Ansible playbook picks its hosts and says where it runs (ansible/README.md, "Picking
the hosts"): a playbook that works on inventory hosts imports _select-hosts.yml, so a run can
name its hosts in target_hosts, and its plays run on the group that picks; what runs on
Semaphore itself runs as the host semaphore, never localhost.

  no _select-hosts.yml   a job with no way to limit it to some hosts, and no guard against an
                        inventory that parsed to nothing (the run exits 0 having done nothing)
  a play on its group   a play that ignores target_hosts and runs on every host anyway
  localhost             a log line that reads [localhost], not where the step ran
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _testcommon as t
from ruamel.yaml import YAML

# The standard's own parts.
PIECES = {"_select-hosts.yml", "_semaphore-host.yml", "_require-hosts.yml"}
# Playbooks that pick their hosts another way, and why. The ones marked True still read
# target_hosts themselves.
EXEMPT = {
    "talos-update.yml": (True, "its nodes come from the cluster, not the inventory"),
    "talos-reboot.yml": (True, "its VMs come from Proxmox and the cluster, not the inventory"),
    "kea-setting-ha.yml": (False, "it names its pair by role, kea_primary and kea_standby"),
}

# The glob matches in subfolders too: keep the playbooks, the files directly in ansible/.
playbooks = [p for p in t.tracked_files("ansible/*.yml") if os.path.dirname(t.rel(p)) == "ansible"]
task_files = [p for p in t.tracked_files("ansible/tasks/*.yml") if os.path.dirname(t.rel(p)) == "ansible/tasks"]
t.scanned("AnsiblePlaybooks", len(playbooks), "Ansible playbooks")


def code_lines(text):
    """The lines that aren't comments."""
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


def localhost_uses(text):
    """Each way a file runs something as localhost: a delegation, or reading its facts."""
    code = code_lines(text)
    return (re.findall(r"delegate_to:\s*['\"]?localhost\b", code)
            + re.findall(r"hostvars\[\s*['\"]localhost['\"]\s*\]", code))


def problems(name, text):
    """What's wrong with one playbook's host selection, as short descriptions."""
    found = []
    items = YAML(typ="safe", pure=True).load(text) or []
    plays = [i for i in items if isinstance(i, dict) and "hosts" in i]
    imports = {i.get("ansible.builtin.import_playbook") or i.get("import_playbook")
               for i in items if isinstance(i, dict)} - {None}
    for play in plays:
        if play["hosts"] == "localhost" and name != "_semaphore-host.yml":
            found.append("a play on localhost: %s" % play.get("name"))
    found += ["%s: run it as semaphore" % use for use in localhost_uses(text)]
    on_hosts = [p for p in plays if p["hosts"] not in ("semaphore", "localhost")]
    if name in PIECES or not on_hosts:
        return found
    if name in EXEMPT:
        if EXEMPT[name][0] and "target_hosts" not in code_lines(text):
            found.append("doesn't read target_hosts")
        return found
    if "_select-hosts.yml" not in imports:
        found.append("doesn't import _select-hosts.yml")
    found += ["a play on %s, not targets: %s" % (p["hosts"], p.get("name"))
              for p in on_hosts if p["hosts"] != "targets"]
    return found


t.section("the scanner, proven against sample text")
GOOD = ("- ansible.builtin.import_playbook: _select-hosts.yml\n  vars: {select_from: pihole}\n"
        "- name: Work\n  hosts: targets\n  tasks: []\n"
        "- name: Report\n  hosts: semaphore\n  tasks: []\n")
t.check("SELF-TEST: a playbook keeping to the standard passes", problems("x.yml", GOOD), [])
t.check("  a play on its group instead of targets is CAUGHT",
        problems("x.yml", GOOD.replace("hosts: targets", "hosts: pihole")),
        ["a play on pihole, not targets: Work"])
t.check("  one without _select-hosts.yml is CAUGHT",
        problems("x.yml", GOOD.replace("_select-hosts.yml", "_require-hosts.yml")),
        ["doesn't import _select-hosts.yml"])
t.check("  a play on localhost is CAUGHT",
        problems("x.yml", GOOD.replace("hosts: semaphore", "hosts: localhost")),
        ["a play on localhost: Report"])
t.check("  a delegation to localhost is CAUGHT",
        len(localhost_uses("    - command: x\n      delegate_to: localhost\n")), 1)
t.check("  so is reading localhost's facts",
        len(localhost_uses("    kubectl_cmd: \"{{ hostvars['localhost'].kubectl_cmd }}\"\n")), 1)
t.check("  a comment naming localhost isn't",
        localhost_uses("# not delegate_to: localhost, as hostvars['localhost'] would\n"), [])
t.check("  _semaphore-host.yml's own play on localhost passes",
        problems("_semaphore-host.yml", "- name: Name it\n  hosts: localhost\n  tasks: []\n"), [])
t.check("  an exempt playbook that should read target_hosts and doesn't is CAUGHT",
        problems("talos-update.yml", "- name: Work\n  hosts: talos_upgrade_nodes\n  tasks: []\n"),
        ["doesn't read target_hosts"])
t.check("  every exemption names a playbook here",
        sorted(set(EXEMPT) - {os.path.basename(p) for p in playbooks}), [])

t.section("every playbook picks its hosts through target_hosts")
for path in playbooks:
    name = os.path.basename(path)
    t.check(name, problems(name, t.source(path)), [])

t.section("every playbook is named <target>-<action>[-<detail>].yml (ansible/README.md, Names)")
ACTIONS = ("update", "reboot", "deploy", "baseline", "setting", "sync", "retire", "tool")
NAME = re.compile(r"^[a-z0-9]+-(%s)(-[a-z0-9]+)*\.yml$" % "|".join(ACTIONS))


def name_problem(name):
    """Why a playbook's file name breaks the standard, or None."""
    if name.startswith("_"):
        return None if name in PIECES else "starts with _ but isn't one of the imported pieces"
    if name in PIECES:
        return None
    return None if NAME.match(name) else "not <target>-<action>[-<detail>].yml, the action one of " + ", ".join(ACTIONS)


t.check("SELF-TEST: a standard name passes", name_problem("proxmox-update.yml"), None)
t.check("  one with a detail passes", name_problem("debian-setting-admins.yml"), None)
t.check("  an imported piece passes", name_problem("_select-hosts.yml"), None)
t.check("  an action-first name is CAUGHT", name_problem("upgrade-proxmox.yml") is not None, True)
t.check("  an unknown action is CAUGHT", name_problem("proxmox-upgrade.yml") is not None, True)
t.check("  a bare target is CAUGHT", name_problem("baseline.yml") is not None, True)
t.check("  an underscore name that isn't a piece is CAUGHT", name_problem("_scratch.yml") is not None, True)
for path in playbooks:
    name = os.path.basename(path)
    t.check(name, name_problem(name), None)

t.section("tasks files run on Semaphore as semaphore")
for path in task_files:
    t.check(t.rel(path), localhost_uses(t.source(path)), [])

t.section("every raw task's free-form is one Ansible can split")
# Ansible splits a raw task's free-form on quotes, comments included, so one stray apostrophe
# fails the whole run at load time, before any change (tasks/nas-bastion-keys.yml once held
# "ls's"). --syntax-check doesn't load include_tasks files, so only parsing each raw free-form
# with Ansible's own ModuleArgsParser catches it.
RAW_KEYS = {"raw", "ansible.builtin.raw", "ansible.legacy.raw"}


def raw_freeforms(node):
    """Every (module key, free-form string) raw task found anywhere in a loaded document."""
    found = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key in RAW_KEYS and isinstance(value, str):
                found.append((key, value))
            else:
                found += raw_freeforms(value)
    elif isinstance(node, list):
        for item in node:
            found += raw_freeforms(item)
    return found


_raw_yaml = YAML(typ="safe", pure=True)
raw_tasks = [(path, key, freeform)
             for path in playbooks + task_files
             for doc in (_raw_yaml.load_all(t.source(path)) or [])
             for key, freeform in raw_freeforms(doc)]
t.scanned("AnsibleRawTasks", len(raw_tasks), "raw-task free-forms")

try:
    from ansible.errors import AnsibleError
    from ansible.parsing.mod_args import ModuleArgsParser
    from ansible.plugins.loader import init_plugin_loader
except Exception:  # noqa: BLE001 - Ansible is an environment prerequisite, not always present
    t.detail("Ansible not importable; the split check is skipped (run --include-environment)")
else:
    init_plugin_loader()

    def raw_split_error(key, freeform):
        """The first line of Ansible's error if it can't split this raw free-form, else None."""
        try:
            ModuleArgsParser({key: freeform}).parse()
            return None
        except AnsibleError as e:
            return str(e).splitlines()[0]

    t.check("SELF-TEST: a clean raw free-form parses",
            raw_split_error("ansible.builtin.raw", "echo hello"), None)
    t.check("  a stray apostrophe (Ansible splits on quotes) is CAUGHT",
            raw_split_error("ansible.builtin.raw", "echo ls's thing") is not None, True)
    for path, key, freeform in raw_tasks:
        first = next((ln for ln in freeform.splitlines() if ln.strip()), "")
        t.check("%s: %s" % (t.rel(path), first.strip()[:40]), raw_split_error(key, freeform), None)

t.complete()

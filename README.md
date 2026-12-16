# Ubuntu 24.04 Security Patching with Ansible

Ansible playbook that applies Ubuntu security updates and urgent hotfixes to
Ubuntu 24.04 LTS (`noble`) servers safely and repeatably. It checks the host
before changing anything, upgrades only the Ubuntu `-security` pocket by
default, reboots only when a patch needs it and rebooting is explicitly
allowed, verifies the result, and writes a per-host report.

## Project layout

```text
.
├── ansible.cfg                  # inventory path, become settings, callbacks
├── patch_ubuntu.yml             # main playbook
├── group_vars/all.yml           # all variables and defaults
├── inventory/hosts.ini          # inventory example (no secrets)
├── tasks/collect_changes.yml    # builds old->new version diff after a real run
├── templates/patch_report.md.j2 # per-host report template
├── examples/hotfix_vars.yml     # example extra-vars for an urgent hotfix run
├── requirements.txt             # pinned Python tools (ansible-core, ansible-lint, yamllint)
├── requirements.yml             # pinned Ansible collections
├── .ansible-lint, .yamllint     # lint configuration
├── docs/                        # run outputs, decisions, notes, evidence
├── reports/                     # generated per-host patch reports
└── screenshots/                 # proof screenshots of the runs
```

## Prerequisites

- **Control node:** Python 3.11+, `pip`, an SSH client, and network access to
  the managed hosts. Tested with Python 3.12 on Ubuntu 24.04 and Python 3.14
  on WSL.
- **Managed hosts:** Ubuntu 24.04 LTS (`noble`), Python 3, SSH key access, and
  a user with `sudo` rights (passwordless or run with `--ask-become-pass`).
- **Pinned versions:** `ansible-core==2.20.1`, `ansible-lint==26.1.1`,
  `yamllint==1.38.0` in `requirements.txt`; `community.general 9.5.0` and
  `ansible.posix 2.0.0` in `requirements.yml` (the collections are used by the
  timer/profile callbacks enabled in `ansible.cfg`).

### Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ansible-galaxy collection install -r requirements.yml
```

### Inventory

Edit `inventory/hosts.ini` to match your hosts. The example has a `web_servers`
group and a parent group `ubuntu_prod`:

```ini
[web_servers]
ubuntu-node-01 ansible_connection=local ansible_python_interpreter=/usr/bin/python3
ubuntu-node-02 ansible_host=10.97.0.21 ansible_user=ubuntu ansible_python_interpreter=/usr/bin/python3

[ubuntu_prod:children]
web_servers
```

No hostname or IP address is written in the playbook. The play targets
`hosts: "{{ target_hosts | default('all') }}"`, so you can pick another host or
group with `-l` without editing any file, for example:

```bash
ansible-playbook patch_ubuntu.yml --check -l web_servers
ansible-playbook patch_ubuntu.yml -l ubuntu-node-02
```

In the lab, `ubuntu-node-01` is also the Ansible controller, so it uses
`ansible_connection=local`. A normal production controller connects to all
hosts over SSH.

## Variables and defaults

All variables live in `group_vars/all.yml`. Override them with `-e` or in your
own group/host variables.

| Variable | Default | Description |
| :--- | :--- | :--- |
| `target_hosts` | `"all"` | Host pattern used by the play. Usually limited with `-l`. |
| `expected_codename` | `"noble"` | Required `/etc/os-release` `VERSION_CODENAME`. |
| `min_root_free_mb` | `2048` | Minimum free space on `/` in MB before patching. |
| `rollout_serial` | `"50%"` | Batch size for rolling execution (number or percentage). |
| `max_fail_pct` | `25` | Maximum failed hosts per batch before the rollout stops. |
| `full_upgrade` | `false` | `false` = security pocket only. `true` = full `dist-upgrade`. |
| `reboot_if_required` | `false` | Allow reboot only when `/var/run/reboot-required` exists. |
| `reboot_timeout_sec` | `600` | Seconds to wait for SSH after a reboot. |
| `hotfix_packages` | `[]` | Extra packages to upgrade. Each item: `name` and optional `min_version`. |
| `controller_report_dir` | `"./reports"` | Directory on the controller for per-host reports. |

## What the playbook does

1. **Pre-checks (before any change):**
   - reads `/etc/os-release` and stops if `ID` is not `ubuntu` or
     `VERSION_CODENAME` is not `noble`;
   - stops if `/` has less than `min_root_free_mb` MB free;
   - stops if `fuser` finds another process holding an apt/dpkg lock.
   Each failure prints a `PRE-CHECK FAILED` message and makes no changes.
2. **Metadata refresh:** updates the apt cache (`cache_valid_time: 0`) so the
   run never uses stale package lists.
3. **Plan:** snapshots installed versions, simulates `dist-upgrade`, and
   classifies every pending upgrade by pocket (security, updates, other).
4. **Security-only by default:** upgrades only packages whose candidate comes
   from the `-security` pocket, pinned to that exact candidate version with
   `only_upgrade: true`. Set `-e full_upgrade=true` for a full `dist-upgrade`.
5. **Hotfixes:** upgrades the packages in `hotfix_packages` with `state: latest`
   and asserts the installed version is at least `min_version`.
6. **Reboot policy:** reboots only when `/var/run/reboot-required` exists AND
   `reboot_if_required` is `true`. If the file exists and the flag is `false`,
   the run logs `REBOOT PENDING` and does not reboot. When rebooting, it waits
   for SSH to return, then runs `uptime` to prove the host is back.
7. **Verification:** a real run fails if any `-security` update is still
   pending. A dry run reports the pending packages instead of failing.
8. **Reports:** writes `reports/<host>_<timestamp>.md` on the controller with
   timestamp, host, packages upgraded (old to new version), reboot state, and
   verification result. Report writing does not count as a host change.
9. **Rolling rollout:** runs in `serial` batches; if more than
   `max_fail_percentage` of a batch fails, later batches are not started.

## Commands

```bash
# Lint and syntax checks
yamllint .
ansible-lint
ansible-playbook --syntax-check patch_ubuntu.yml

# Dry run (security-only is the default)
ansible-playbook patch_ubuntu.yml --check
ansible-playbook patch_ubuntu.yml --check -l web_servers

# Dry run showing the full-upgrade difference
ansible-playbook patch_ubuntu.yml --check -e full_upgrade=true

# Real run (security-only)
ansible-playbook patch_ubuntu.yml

# Urgent hotfix run (example file: tmux with minimum version)
ansible-playbook patch_ubuntu.yml -e @examples/hotfix_vars.yml
# or inline:
ansible-playbook patch_ubuntu.yml -e '{"hotfix_packages":[{"name":"tmux","min_version":"3.4-1ubuntu0.3"}]}'

# Allow rebooting when /var/run/reboot-required exists
ansible-playbook patch_ubuntu.yml -e reboot_if_required=true
ansible-playbook patch_ubuntu.yml -l ubuntu-node-02 -e reboot_if_required=true

# If sudo needs a password (do not store it in the repo)
ansible-playbook patch_ubuntu.yml --ask-become-pass
```

The sudo password can also be stored with `ansible-vault encrypt_string` and
passed as a vaulted variable. No passwords, private keys, or tokens are in
this repository.

## Rollback

Ubuntu/Debian packages can be downgraded if the old version is still available
from a configured repository or from a saved `.deb` file.

```bash
# Check whether the old version is still available
apt-cache policy wget

# Roll back on one host (on the host, or over SSH)
sudo apt install wget=1.21.4-1ubuntu4.5

# Same action through Ansible
ansible ubuntu-node-01 -b -m ansible.builtin.apt \
  -a "name=wget=1.21.4-1ubuntu4.5 state=present allow_downgrade=true"
```

For example, the security run in this lab upgraded `wget` from
`1.21.4-1ubuntu4.5` to `1.21.4-1ubuntu4.6`; the rollback target is
`wget=1.21.4-1ubuntu4.5`. Rollback targets for the other packages upgraded in
the lab run:

| Package | Upgraded to | Rollback target |
| :--- | :--- | :--- |
| `dpkg` | `1.22.6ubuntu6.7` | `dpkg=1.22.6ubuntu6.6` |
| `libbpf1` | `1:1.3.0-2ubuntu0.1` | `libbpf1=1:1.3.0-2build2` |
| `libperl5.38t64` | `5.38.2-3.2ubuntu0.8` | `libperl5.38t64=5.38.2-3.2ubuntu0.7` |
| `patch` | `2.7.6-7ubuntu0.24.04.2` | `patch=2.7.6-7ubuntu0.24.04.1` |
| `perl` | `5.38.2-3.2ubuntu0.8` | `perl=5.38.2-3.2ubuntu0.7` |
| `perl-base` | `5.38.2-3.2ubuntu0.8` | `perl-base=5.38.2-3.2ubuntu0.7` |
| `perl-modules-5.38` | `5.38.2-3.2ubuntu0.8` | `perl-modules-5.38=5.38.2-3.2ubuntu0.7` |
| `wget` | `1.21.4-1ubuntu4.6` | `wget=1.21.4-1ubuntu4.5` |
| `tmux` (hotfix) | `3.4-1ubuntu0.3` | `tmux=3.4-1ubuntu0.1` |

Notes:

- If the old version is no longer in the apt index, `apt install pkg=old`
  fails with "no available installation candidate". In that case get the old
  `.deb` from a snapshot/archive/backup and run
  `sudo apt install /path/to/pkg_<old-version>_amd64.deb` (or use a VM
  snapshot). During lab testing, rolling back `patch` failed for this reason.
- After a rollback, restart affected services and check whether the package
  set `/var/run/reboot-required`. Running the playbook again will re-apply the
  security update unless the host is excluded.
- Rollback reopens the vulnerability. Use it only as a temporary measure and
  record why it was needed.

## Evidence from the lab runs

See [`docs/EVIDENCE.md`](docs/EVIDENCE.md) for the full mapping. Summary:

- **Dry run, security-only:** `ubuntu-node-01` planned 8 security upgrades out
  of 43 pending; `ubuntu-node-02` planned 0 out of 35 pending (its updates are
  in the `-updates` pocket, so they were left alone).
- **Dry run, full upgrade (`-e full_upgrade=true`):** planned all 43 on
  `ubuntu-node-01` and all 35 on `ubuntu-node-02`.
- **Real run, security-only:** 8 packages upgraded on `ubuntu-node-01`
  (old -> new versions in `reports/ubuntu-node-01_20261216T162613.md`),
  `ubuntu-node-02` unchanged, verification passed.
- **Second run:** `changed=0` on both hosts, no reboot.
- **Hotfix run:** `tmux` upgraded `3.4-1ubuntu0.1 -> 3.4-1ubuntu0.3` on both
  hosts and minimum version verified.
- **Reboot policy:** with a reboot marker and `reboot_if_required=false`, the
  play reported `REBOOT PENDING` and did not reboot (`changed=0`). With
  `reboot_if_required=true`, it rebooted `ubuntu-node-02`, waited for SSH,
  confirmed uptime was 0 min, and wrote a report with `Reboot executed: True`.
- **Failure test:** with the apt lock held on `ubuntu-node-01`, the run
  stopped at the pre-check with `PRE-CHECK FAILED`, exit code 2, no new
  reports, and zero `ubuntu-node-02` mentions in the log (the second batch was
  never touched).
- **Lint and syntax:** `yamllint`, `ansible-lint` (profile `production`), and
  `ansible-playbook --syntax-check` all pass with exit code 0.

## Decisions and production notes

See [`docs/DECISIONS.md`](docs/DECISIONS.md) for the short write-up on why
security-only is the default, why reboots are opt-in, the rollback approach,
and what to add for production (maintenance windows, snapshots before
patching, alerting on failed runs). [`docs/NOTES.md`](docs/NOTES.md) lists the
environment setup and commands used to produce the evidence.

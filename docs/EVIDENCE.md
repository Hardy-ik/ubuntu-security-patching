# Evidence summary

Raw terminal logs are in `docs/logs/`, per-host Markdown reports are in
`reports/`, and rendered screenshots are in `screenshots/`.

## Before and after versions

### `ubuntu-node-01` - real security-only run

| Package | Before | After |
| :--- | :--- | :--- |
| `dpkg` | `1.22.6ubuntu6.6` | `1.22.6ubuntu6.7` |
| `libbpf1` | `1:1.3.0-2build2` | `1:1.3.0-2ubuntu0.1` |
| `libperl5.38t64` | `5.38.2-3.2ubuntu0.7` | `5.38.2-3.2ubuntu0.8` |
| `patch` | `2.7.6-7ubuntu0.24.04.1` | `2.7.6-7ubuntu0.24.04.2` |
| `perl` | `5.38.2-3.2ubuntu0.7` | `5.38.2-3.2ubuntu0.8` |
| `perl-base` | `5.38.2-3.2ubuntu0.7` | `5.38.2-3.2ubuntu0.8` |
| `perl-modules-5.38` | `5.38.2-3.2ubuntu0.7` | `5.38.2-3.2ubuntu0.8` |
| `wget` | `1.21.4-1ubuntu4.5` | `1.21.4-1ubuntu4.6` |

Pending security updates: 8 before, 0 after. Pending updates in all pockets:
43 before, 34 after (the 35 non-security updates were left alone, minus the
`tmux` hotfix below).

### Hotfix run (both hosts)

| Package | Before | After | Minimum required |
| :--- | :--- | :--- | :--- |
| `tmux` | `3.4-1ubuntu0.1` | `3.4-1ubuntu0.3` | `3.4-1ubuntu0.3` |

### `ubuntu-node-02` security-only

Pending security updates: 0 before, 0 after. Pending `-updates` packages: 35
before, 34 after (only the `tmux` hotfix changed it). This is the expected
result: its updates are not from the `-security` pocket.

## Run index

| Evidence | Command | Result | Log | Reports |
| :--- | :--- | :--- | :--- | :--- |
| Lint and syntax | `yamllint .; ansible-lint; ansible-playbook --syntax-check patch_ubuntu.yml` | all exit 0, ansible-lint profile production passed | `docs/01_lint_and_syntax.txt` | - |
| Dry run, security-only | `ansible-playbook patch_ubuntu.yml --check` | node-01 planned 8 of 43 (all `security`); node-02 planned 0 of 35 | `docs/logs/dry_run_security_only.log` | `20261216T162308` (01), `20261216T162324` (02) |
| Dry run, full upgrade | `ansible-playbook patch_ubuntu.yml --check -e full_upgrade=true` | node-01 planned 43; node-02 planned 35 | `docs/logs/dry_run_full_upgrade.log` | `20261216T162402` (01), `20261216T162416` (02) |
| Real run, security-only | `ansible-playbook patch_ubuntu.yml` | node-01 changed=1 (8 packages), node-02 changed=0; verification passed | `docs/logs/real_run_security_only.log` | `20261216T162613` (01), `20261216T162637` (02) |
| Idempotency (second run) | `ansible-playbook patch_ubuntu.yml` | changed=0 on both hosts, failed=0, no reboot | `docs/logs/idempotent_second_run.log` | `20261216T162905` (01), `20261216T162917` (02) |
| Hotfix run | `ansible-playbook patch_ubuntu.yml -e @examples/hotfix_vars.yml` | tmux upgraded on both hosts; `Hotfix verified: tmux 3.4-1ubuntu0.3 >= 3.4-1ubuntu0.3` | `docs/logs/hotfix_run.log` | `20261216T162943` (01), `20261216T163000` (02) |
| Reboot pending, disallowed | marker present; `ansible-playbook patch_ubuntu.yml -l ubuntu-node-02` | `REBOOT PENDING`, reboot skipped, changed=0, same boot ID | `docs/logs/reboot_pending_no_reboot.log` | `20261216T163113` (02) |
| Reboot allowed | marker present; `ansible-playbook patch_ubuntu.yml -l ubuntu-node-02 -e reboot_if_required=true` | reboot executed, changed=1, failed=0, SSH returned, uptime 0 min, marker gone | `docs/logs/reboot_executed.log` | `20261216T164422` (02) |
| Failure test (locked apt) | hold `flock` on `/var/lib/dpkg/lock-frontend` on node-01; `ansible-playbook patch_ubuntu.yml` | `PRE-CHECK FAILED ... No changes were made`, exit code 2, `NO MORE HOSTS LEFT`, 0 mentions of node-02, report count unchanged | `docs/logs/failure_locked_apt.log` | none written |

Notes on report filenames: reports are named
`<host>_<YYYYMMDDTHHMMSS>.md` using the host's local time at run start (the
content shows the UTC timestamp). Reports from intermediate attempts are also
kept in `reports/` as an audit trail.

## Screenshots

| Screenshot | Shows |
| :--- | :--- |
| `screenshots/01_lint_and_syntax.png` | yamllint, ansible-lint and syntax-check passing |
| `screenshots/02_dry_run_security_only.png` | security-only plan counts for both hosts |
| `screenshots/03_dry_run_full_upgrade.png` | full-upgrade plan counts for both hosts |
| `screenshots/04_real_run_security_only.png` | real run apply, verification passed, recap |
| `screenshots/05_idempotent_second_run.png` | second run changed=0, verification passed |
| `screenshots/06_hotfix_run.png` | tmux hotfix and minimum-version verification |
| `screenshots/07_reboot_pending_no_reboot.png` | reboot marker present, reboot not executed |
| `screenshots/08_reboot_executed.png` | reboot executed, SSH returned, host back |
| `screenshots/09_failure_locked_apt.png` | pre-check failure with locked apt, no second batch |
| `screenshots/10_real_run_report.png` | example per-host report with old -> new versions |

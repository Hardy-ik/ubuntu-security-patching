# Decisions

## 1. Security-only is the default

**Decision:** `full_upgrade` defaults to `false`. The playbook builds a
simulated upgrade plan, keeps only packages whose candidate comes from the
`-security` pocket, and installs that exact candidate version with
`only_upgrade: true`.

**Why:**

- Security updates carry fewer functional changes than general updates. That
  lowers the risk of regressions on production servers.
- Servers can stay current on security fixes without pulling new features or
  larger version jumps on every run.
- The run is faster and less likely to need a reboot or a service restart.
- Full upgrades (`-e full_upgrade=true`) remain available for planned
  maintenance windows.
- Urgent fixes outside the security pocket use `hotfix_packages`, which gives
  an explicit, audited exception instead of opening the whole server to every
  update.
- In the lab, the difference was clear: `ubuntu-node-02` had 35 pending
  updates from `-updates` and 0 from `-security`. The security-only dry run
  planned nothing for it, while the full-upgrade dry run planned all 35.

The risk of this choice is that non-security bug fixes and newer versions are
not applied by default. That is accepted, and handled with periodic full
upgrade windows.

## 2. Reboots are opt-in

**Decision:** the playbook reboots only when both conditions are true:

1. `/var/run/reboot-required` exists on the host, and
2. the variable `reboot_if_required` is set to `true`.

Otherwise the run continues, prints `REBOOT PENDING`, and the report records
that a reboot is still needed.

**Why:**

- A reboot causes downtime and drops SSH sessions. On production servers
  that must happen inside an agreed maintenance window, not in the middle of
  an automated patch run.
- The marker file is the host's own signal that a reboot is needed (usually a
  kernel or core library update). The playbook does not reboot blindly.
- Making reboot opt-in lets operators patch many hosts now, then schedule the
  reboot for a later window with the same playbook:
  `-e reboot_if_required=true`.
- When reboot is allowed, the playbook uses the `reboot` module, waits for SSH
  with `wait_for_connection`, and runs `uptime` to confirm the host is back.
  It also records whether a reboot is still pending after the run.

Lab note: no pending package in the lab needed a reboot, so the marker
`/var/run/reboot-required` was created with `touch` to test both paths. The
same test was run with the marker present:
`reboot_if_required=false` did not reboot (`changed=0`, same boot ID);
`reboot_if_required=true` rebooted the VM, SSH returned, uptime showed 0 min,
the boot ID changed, and the marker was gone.

## 3. Rollback approach

**Decision:** rollback is a documented manual action, not automatic.

```bash
sudo apt install <package>=<old-version>
# or through Ansible
ansible <host> -b -m ansible.builtin.apt \
  -a "name=<package>=<old-version> state=present allow_downgrade=true"
```

**Why manual:**

- Package rollback can need matching dependency versions and service
  restarts. Some changes (database migrations, configuration changes) cannot
  be undone by downgrading a package alone.
- An automatic rollback could hide a failed patch run instead of alerting the
  team. Failed verification should stop the run and let people decide.
- The report records old and new versions for every changed package, so the
  exact rollback target is known.

**Limits found in the lab:** `apt` can only install an old version if it is
still in the configured package index or available as a saved `.deb`. During
testing, an attempted rollback of `patch` to `2.7.6-7ubuntu0.24.04.1` failed
with "no available installation candidate" because that version had already
left the index. For production, keep a package cache, a repository snapshot,
or a VM snapshot so old versions can be restored. After rollback, re-check the
host (and reboot if needed) and note that the security vulnerability is open
again.

## 4. Safety and failure handling

- **Pre-checks before any change:** OS codename (`VERSION_CODENAME=noble`),
  minimum free space on `/`, and apt/dpkg locks. Each failure prints
  `PRE-CHECK FAILED` and stops the host before any change. This was tested
  with a real apt lock held on `ubuntu-node-01`.
- **Rolling batches:** `serial` defaults to `50%` and `max_fail_percentage`
  defaults to `25`. In the failure test, batch 1 (`ubuntu-node-01`) failed
  the pre-check and the play stopped with `NO MORE HOSTS LEFT`; the second
  batch (`ubuntu-node-02`) was never touched.
- **Metadata refresh:** the apt cache is refreshed on every run
  (`cache_valid_time: 0`), so the plan does not use stale lists. It is marked
  `changed_when: false` because refreshing the cache is not a host change.
- **Idempotency:** a second run immediately after the first shows `changed=0`
  on both hosts. Report writing is also marked `changed_when: false`, and the
  old/new diff only reports packages whose versions actually changed.
- **Verification:** a real run asserts that no `-security` upgrades remain
  pending. A dry run lists them without failing.

## 5. What to add for production

- **Maintenance windows:** run patching from a scheduler (cron, systemd timer,
  CI pipeline, or automation platform) only inside agreed windows per host
  group. Separate the patch run from the reboot run, or pass
  `reboot_if_required=true` only for the reboot window. Notify owners before
  and after.
- **Snapshots before patching:** take a VM/cloud snapshot, LVM snapshot, or
  configuration/backup checkpoint before each batch. Test a restore. Keep a
  package cache or repository snapshot so rollback targets stay available.
- **Alerting on failed runs:** send failed pre-checks, failed batches,
  verification failures, and pending-reboot flags to a central channel
  (email, Slack/Teams webhook, or monitoring). Ship the per-host reports to
  central logging or an artifact store. Alert on hosts that stay in
  `REBOOT PENDING` beyond the agreed window.
- **Extra safety:** canary batch first (for example one host), health checks
  after restart (SSH/HTTP/load), coordination with unattended-upgrades so two
  package operations do not collide, and a documented rollback runbook per
  service.

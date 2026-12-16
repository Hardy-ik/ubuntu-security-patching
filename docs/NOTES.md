# Lab notes and commands

## Environment

- Host: Windows laptop, Git Bash, Multipass with two Ubuntu 24.04 LTS VMs:
  - `ubuntu-node-01` (10.97.0.249) - also used as the Ansible controller.
  - `ubuntu-node-02` - initially 10.97.0.228, got 10.97.0.21 after a reboot.
- WSL (`Ubuntu`) has the pinned lint tools in
  `/home/user1/.venvs/ansible` (`ansible-core 2.20.1`, `ansible-lint 26.1.1`,
  `yamllint 1.38.0`). WSL could not route to the Multipass network, so lint
  ran in WSL and playbook runs ran on `ubuntu-node-01`.
- Controller setup on `ubuntu-node-01`:
  ```bash
  python3 -m venv /home/ubuntu/.venvs/patching
  /home/ubuntu/.venvs/patching/bin/pip install ansible-core==2.20.1
  /home/ubuntu/.venvs/patching/bin/ansible-galaxy collection install -r requirements.yml \
    -p /home/ubuntu/.ansible/collections
  ```
- Project files were copied to `/home/ubuntu/patching-project` with
  `multipass transfer`; logs were saved in `/home/ubuntu/logs` and reports in
  `/home/ubuntu/patching-project/reports`, then copied back to this repo.
- `ubuntu-node-01` connects to `ubuntu-node-02` with its SSH key as user
  `ubuntu` and uses passwordless sudo.

## Initial state of the VMs

- `ubuntu-node-01`: Ubuntu 24.04.5 LTS (noble), 8 pending `-security` updates,
  43 pending updates in total:
  `dpkg`, `libperl5.38t64`, `perl`, `perl-base`, `perl-modules-5.38`,
  `libbpf1`, `wget`, `patch`.
- `ubuntu-node-02`: Ubuntu 24.04.5 LTS (noble), 0 pending `-security` updates,
  35 pending `-updates` updates (for example `systemd`, `udev`, `gnupg`,
  `tmux`).

## Environment fixes made during the lab

1. **Controller access:** WSL could not reach the Multipass VMs and the
   Multipass mount on `ubuntu-node-01` was stuck/empty. Worked around by
   installing Ansible on `ubuntu-node-01` and copying the project there.
2. **Stable IP for reboot test:** after the first reboot, `ubuntu-node-02`
   changed from `10.97.0.228` to `10.97.0.21` and Ansible could not reconnect
   at the old address. The inventory was updated to `10.97.0.21` and
   `ubuntu-node-02` was changed to a static lab address in
   `/etc/netplan/50-cloud-init.yaml` (with cloud-init network config
   disabled), gateway `10.97.0.1`, DNS `192.168.0.1`.
3. **Reboot marker simulation:** no pending package in the lab triggered a
   reboot, so `/var/run/reboot-required` was created with
   `ansible ubuntu-node-02 -b -m ansible.builtin.file -a "path=/var/run/reboot-required state=touch"`
   to test the reboot policy.

## Commands run

```bash
# Lint and syntax (in WSL on a copy of the repo)
yamllint .
ansible-lint
ansible-playbook --syntax-check patch_ubuntu.yml

# Dry runs (controller: ubuntu-node-01, project: /home/ubuntu/patching-project)
ansible-playbook patch_ubuntu.yml --check
ansible-playbook patch_ubuntu.yml --check -e full_upgrade=true

# Real security-only run
ansible-playbook patch_ubuntu.yml

# Idempotency check (second run straight after)
ansible-playbook patch_ubuntu.yml

# Hotfix run
ansible-playbook patch_ubuntu.yml -e @examples/hotfix_vars.yml

# Reboot policy: marker present, reboot disallowed
ansible ubuntu-node-02 -b -m ansible.builtin.file -a "path=/var/run/reboot-required state=touch"
ansible-playbook patch_ubuntu.yml -l ubuntu-node-02

# Reboot policy: marker present, reboot allowed
ansible-playbook patch_ubuntu.yml -l ubuntu-node-02 -e reboot_if_required=true

# Failure test: hold apt lock on the first host, then run against both hosts
ansible ubuntu-node-01 -b -m ansible.builtin.shell \
  -a "exec flock -x /var/lib/dpkg/lock-frontend sleep 120" -B 150 -P 0
ansible-playbook patch_ubuntu.yml
# release the lock
ansible ubuntu-node-01 -b -m ansible.builtin.shell -a "fuser -k /var/lib/dpkg/lock-frontend"

# Rollback demonstration attempt (failed because old version left the index)
ansible ubuntu-node-01 -m ansible.builtin.apt \
  -a "name=patch=2.7.6-7ubuntu0.24.04.1 state=present allow_downgrade=true"
```

## Issues found and fixed while producing the evidence

- The change-diff loop originally ran over every installed package and printed
  hundreds of `skipping:` lines. Replaced with a `dpkg-query` snapshot diff in
  `tasks/collect_changes.yml`.
- The snapshot file was first stored in `/tmp`, which is cleared by a reboot,
  so the post-reboot diff failed. Moved it to `/var/tmp/pre_pkg_versions.txt`
  and added cleanup at the end of the run.
- `ansible_date_time` and `ansible_fqdn` caused deprecation warnings in
  ansible-core 2.20; switched to `ansible_facts.date_time` and
  `ansible_facts.fqdn`.
- Report table rows were joined on one line because of Jinja whitespace
  trimming around inline `{% if %}` tags; template was rewritten with
  separate branches.
- Report writing counted as `changed`; marked report tasks `changed_when: false`
  so a second run reports `changed=0`.
- Planned-plan task looped over all pending packages and skipped non-security
  ones noisily; now loops only over `scoped_packages`.
- Dry-run report previously showed no packages; now shows the planned old->new
  list for the selected mode.

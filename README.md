# Ubuntu 24.04 Security Patching with Ansible

Automates safe, repeatable security patching and urgent hotfix rollouts on Ubuntu 24.04 LTS (`noble`) servers with pre-flight safety checks, rolling batch execution, controlled reboots, post-patch verification, and per-host audit reports.

## Prerequisites

- **Control Node:** Python 3.10+, `ansible-core==2.17.5`, `ansible-lint==24.9.2`, `yamllint==1.35.1`
- **Target Nodes:** Ubuntu 24.04 LTS (`noble`), SSH access, Python 3, and `sudo` privileges
- **Setup:**
  ```bash
  python3 -m venv .venv && source .venv/bin/activate
  pip install -r requirements.txt
  ansible-galaxy collection install -r requirements.yml
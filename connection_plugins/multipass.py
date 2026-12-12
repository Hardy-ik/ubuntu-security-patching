from __future__ import annotations
import os
import subprocess
from ansible.errors import AnsibleError
from ansible.plugins.connection import ConnectionBase

DOCUMENTATION = """
    name: multipass
    short_description: Run tasks in Multipass VMs via multipass.exe
    description:
        - Executes commands and transfers files via multipass.exe exec/transfer.
    options:
      remote_addr:
        default: inventory_hostname
        vars:
          - name: inventory_hostname
          - name: ansible_host
"""

class Connection(ConnectionBase):
    transport = "multipass"
    has_pipelining = False

    def _connect(self):
        self._connected = True
        return self

    def exec_command(self, cmd, in_data=None, sudoable=True):
        super().exec_command(cmd, in_data=in_data, sudoable=sudoable)
        vm = self._play_context.remote_addr
        p = subprocess.Popen(
            ["multipass.exe", "exec", "-n", vm, "--", "sh", "-c", cmd],
            stdin=subprocess.PIPE if in_data else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        stdout, stderr = p.communicate(input=in_data)
        return p.returncode, stdout, stderr

    def put_file(self, in_path, out_path):
        super().put_file(in_path, out_path)
        vm = self._play_context.remote_addr
        tmp_win = f"/mnt/c/Users/Hardik/AppData/Local/Temp/ans_{os.path.basename(in_path)}"
        win_path = f"C:\\Users\\Hardik\\AppData\\Local\\Temp\\ans_{os.path.basename(in_path)}"
        with open(in_path, "rb") as src, open(tmp_win, "wb") as dst:
            dst.write(src.read())
        try:
            res = subprocess.run(
                ["multipass.exe", "transfer", win_path, f"{vm}:{out_path}"],
                capture_output=True, text=True
            )
            if res.returncode != 0:
                raise AnsibleError(f"multipass transfer failed: {res.stderr}")
        finally:
            if os.path.exists(tmp_win):
                os.remove(tmp_win)

    def fetch_file(self, in_path, out_path):
        super().fetch_file(in_path, out_path)
        vm = self._play_context.remote_addr
        win_path = f"C:\\Users\\Hardik\\AppData\\Local\\Temp\\ans_fetch_{os.path.basename(out_path)}"
        tmp_wsl = f"/mnt/c/Users/Hardik/AppData/Local/Temp/ans_fetch_{os.path.basename(out_path)}"
        res = subprocess.run(
            ["multipass.exe", "transfer", f"{vm}:{in_path}", win_path],
            capture_output=True, text=True
        )
        if res.returncode != 0:
            raise AnsibleError(f"multipass fetch failed: {res.stderr}")
        with open(tmp_wsl, "rb") as src, open(out_path, "wb") as dst:
            dst.write(src.read())
        os.remove(tmp_wsl)

    def reset(self):
        self.close()
        self._connect()

    def close(self):
        self._connected = False

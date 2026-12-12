from __future__ import annotations
import os
import uuid
import subprocess
from ansible.errors import AnsibleError
from ansible.plugins.connection import ConnectionBase

DOCUMENTATION = """
    name: multipass
    short_description: Run tasks in Multipass VMs via multipass.exe
    description:
        - Executes commands via script transfer and multipass.exe exec.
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
        uid = uuid.uuid4().hex
        local_script = f"/tmp/ans_cmd_{uid}.sh"
        remote_script = f"/tmp/ans_cmd_{uid}.sh"
        remote_in = f"/tmp/ans_in_{uid}"

        script_body = f"#!/bin/sh\nrm -f {remote_script}\n"
        if in_data:
            local_in = f"/tmp/ans_in_{uid}"
            with open(local_in, "wb") as f:
                f.write(in_data)
            try:
                self.put_file(local_in, remote_in)
            finally:
                if os.path.exists(local_in):
                    os.remove(local_in)
            script_body += f"{cmd} < {remote_in}\nrc=$?\nrm -f {remote_in}\nexit $rc\n"
        else:
            script_body += f"{cmd}\n"

        with open(local_script, "w", encoding="utf-8", newline="\n") as f:
            f.write(script_body)
        try:
            self.put_file(local_script, remote_script)
        finally:
            if os.path.exists(local_script):
                os.remove(local_script)

        p = subprocess.Popen(
            ["multipass.exe", "exec", "-n", vm, "--", "sh", remote_script],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        stdout, stderr = p.communicate()
        return p.returncode, stdout, stderr

    def put_file(self, in_path, out_path):
        super().put_file(in_path, out_path)
        vm = self._play_context.remote_addr
        uid = uuid.uuid4().hex
        tmp_win = f"/mnt/c/Users/Hardik/AppData/Local/Temp/ans_{uid}"
        win_path = f"C:\\Users\\Hardik\\AppData\\Local\\Temp\\ans_{uid}"
        with open(in_path, "rb") as src, open(tmp_win, "wb") as dst:
            dst.write(src.read())
        try:
            res = subprocess.run(
                ["multipass.exe", "transfer", win_path, f"{vm}:{out_path}"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
            )
            if res.returncode != 0:
                raise AnsibleError(f"multipass transfer failed: {res.stderr}")
        finally:
            if os.path.exists(tmp_win):
                os.remove(tmp_win)

    def fetch_file(self, in_path, out_path):
        super().fetch_file(in_path, out_path)
        vm = self._play_context.remote_addr
        uid = uuid.uuid4().hex
        win_path = f"C:\\Users\\Hardik\\AppData\\Local\\Temp\\ans_fetch_{uid}"
        tmp_wsl = f"/mnt/c/Users/Hardik/AppData/Local/Temp/ans_fetch_{uid}"
        try:
            res = subprocess.run(
                ["multipass.exe", "transfer", f"{vm}:{in_path}", win_path],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
            )
            if res.returncode != 0:
                raise AnsibleError(f"multipass fetch failed: {res.stderr}")
            with open(tmp_wsl, "rb") as src, open(out_path, "wb") as dst:
                dst.write(src.read())
        finally:
            if os.path.exists(tmp_wsl):
                os.remove(tmp_wsl)

    def reset(self):
        self.close()
        self._connect()

    def close(self):
        self._connected = False

#!/usr/bin/env python3
"""SSH 连接 - 执行指定命令"""

import paramiko
import sys

HOST = "124.220.81.32"
USERNAME = "root"
PASSWORD = "LLCAL13@80601245"

def ssh_exec(command):
    """执行 SSH 命令并返回结果"""
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    try:
        client.connect(HOST, username=USERNAME, password=PASSWORD, timeout=10)
        stdin, stdout, stderr = client.exec_command(command)

        output = stdout.read().decode('utf-8')
        error = stderr.read().decode('utf-8')

        return output, error
    except Exception as e:
        return "", f"连接失败：{e}"
    finally:
        client.close()

if __name__ == "__main__":
    cmd = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "whoami"
    output, error = ssh_exec(cmd)
    if output:
        print(output)
    if error:
        print(error, file=sys.stderr)

#!/usr/bin/env python3
"""SSH 连接脚本 - 连接到远程服务器并执行命令"""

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

        if output:
            print(output)
        if error:
            print("错误:", error, file=sys.stderr)

    except Exception as e:
        print(f"连接失败：{e}", file=sys.stderr)
    finally:
        client.close()

if __name__ == "__main__":
    # 测试连接
    ssh_exec("whoami && hostname && uname -a")

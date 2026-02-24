#!/usr/bin/env python3
"""SSH 连接 - 在后台启动后端服务"""

import paramiko
import time

HOST = "124.220.81.32"
USERNAME = "root"
PASSWORD = "LLCAL13@80601245"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

client.connect(HOST, username=USERNAME, password=PASSWORD, timeout=10)

# 使用 nohup 后台启动服务
command = "cd /www/wwwroot/gamenews && nohup python3 backend_api.py > backend.log 2>&1 &"
print(f"执行命令：{command}")

stdin, stdout, stderr = client.exec_command(command)
print("启动命令已发送")

time.sleep(2)

# 检查进程是否启动
check_cmd = "ps aux | grep backend_api | grep -v grep"
stdin, stdout, stderr = client.exec_command(check_cmd)
output = stdout.read().decode('utf-8')

if output:
    print("\n服务已成功启动:")
    print(output)
else:
    print("\n服务可能未启动，检查日志:")
    stdin, stdout, stderr = client.exec_command("tail -20 /www/wwwroot/gamenews/backend.log")
    print(stdout.read().decode('utf-8'))

client.close()

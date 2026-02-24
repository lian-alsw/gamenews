#!/usr/bin/env python3
"""SSH 连接 - 启动后端服务并验证"""

import paramiko
import time

HOST = "124.220.81.32"
USERNAME = "root"
PASSWORD = "LLCAL13@80601245"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(HOST, username=USERNAME, password=PASSWORD, timeout=10)

def exec_cmd(cmd):
    stdin, stdout, stderr = client.exec_command(cmd)
    return stdout.read().decode('utf-8'), stderr.read().decode('utf-8')

# 1. 先杀掉旧进程
print("1. 停止旧进程...")
exec_cmd("pkill -f 'python3 backend_api.py' || true")
time.sleep(1)

# 2. 启动新服务
print("2. 启动后端服务...")
cmd = "cd /www/wwwroot/gamenews && nohup uvicorn backend_api:app --host 0.0.0.0 --port 8000 > backend.log 2>&1 &"
exec_cmd(cmd)

# 3. 等待启动
print("3. 等待服务启动...")
time.sleep(3)

# 4. 检查进程
print("\n4. 检查进程状态:")
output, _ = exec_cmd("ps aux | grep -E 'uvicorn|backend_api' | grep -v grep")
print(output if output else "无进程")

# 5. 检查端口
print("\n5. 检查端口监听:")
output, _ = exec_cmd("ss -tlnp | grep 8000 || netstat -tlnp | grep 8000 || echo '端口未监听'")
print(output)

# 6. 测试 API
print("\n6. 测试 API:")
output, _ = exec_cmd("curl -s http://127.0.0.1:8000/api/articles?page_size=2 | head -100")
print(output if output else "API 无响应")

client.close()

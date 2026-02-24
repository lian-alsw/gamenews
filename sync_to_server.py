#!/usr/bin/env python3
"""同步本地项目到远程服务器"""

import paramiko
import os

HOST = "124.220.81.32"
USERNAME = "root"
PASSWORD = "LLCAL13@80601245"
REMOTE_DIR = "/www/wwwroot/gamenews"
LOCAL_DIR = os.path.dirname(os.path.abspath(__file__))

# 需要同步的文件和目录
SYNC_ITEMS = [
    "backend_api.py",
    "backend_scraper.py",
    "requirements.txt",
    "heroworld_news.md",
]

SYNC_DIRS = [
    "data",
    "static",
    "templates",
]

def upload_file(sftp, local_path, remote_path):
    """上传单个文件"""
    try:
        sftp.put(local_path, remote_path)
        print(f"  [OK] {local_path} -> {remote_path}")
    except Exception as e:
        print(f"  [FAIL] {local_path}: {e}")

def upload_directory(sftp, local_dir, remote_dir):
    """递归上传目录"""
    if not os.path.exists(local_dir):
        print(f"  ! 目录不存在：{local_dir}")
        return

    # 确保远程目录存在
    try:
        sftp.stat(remote_dir)
    except FileNotFoundError:
        # 创建目录（通过 SSH 命令）
        pass

    for item in os.listdir(local_dir):
        local_path = os.path.join(local_dir, item)
        remote_path = f"{remote_dir}/{item}"

        if os.path.isfile(local_path):
            upload_file(sftp, local_path, remote_path)
        elif os.path.isdir(item) and item not in ["__pycache__", "node_modules", ".git"]:
            upload_directory(sftp, local_path, remote_path)

def main():
    print(f"连接到 {HOST}...")

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, username=USERNAME, password=PASSWORD, timeout=10)

    sftp = client.open_sftp()

    # 确保远程目录存在
    stdin, stdout, stderr = client.exec_command(f"mkdir -p {REMOTE_DIR}")
    stdout.channel.recv_exit_status()

    print("\n上传文件:")
    for item in SYNC_ITEMS:
        local_path = os.path.join(LOCAL_DIR, item)
        remote_path = f"{REMOTE_DIR}/{item}"
        if os.path.exists(local_path):
            upload_file(sftp, local_path, remote_path)
        else:
            print(f"  ! 文件不存在：{item}")

    print("\n上传目录:")
    for dir_name in SYNC_DIRS:
        local_path = os.path.join(LOCAL_DIR, dir_name)
        remote_path = f"{REMOTE_DIR}/{dir_name}"
        print(f"  {dir_name}/:")

        # 先创建远程目录
        stdin, stdout, stderr = client.exec_command(f"mkdir -p {remote_path}")
        stdout.channel.recv_exit_status()

        if os.path.exists(local_path):
            for item in os.listdir(local_path):
                local_item = os.path.join(local_path, item)
                if os.path.isfile(local_item):
                    upload_file(sftp, local_item, f"{remote_path}/{item}")

    sftp.close()
    client.close()

    print("\n同步完成!")

if __name__ == "__main__":
    main()

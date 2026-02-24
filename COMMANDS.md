# GameNews 后端服务管理命令

## 快速管理（使用脚本）

```bash
# 启动服务
./ssh_manage.sh start

# 停止服务
./ssh_manage.sh stop

# 重启服务
./ssh_manage.sh restart

# 查看状态
./ssh_manage.sh status

# 查看日志
./ssh_manage.sh logs

# 实时日志
./ssh_manage.sh logs-f

# 测试 API
./ssh_manage.sh api

# 登录服务器
./ssh_manage.sh shell
```

## 直接 SSH 命令

```bash
# 登录服务器
ssh root@124.220.81.32
# 密码：LLCAL13@80601245

# 启动服务
cd /www/wwwroot/gamenews && nohup uvicorn backend_api:app --host 0.0.0.0 --port 8000 > backend.log 2>&1 &

# 停止服务
pkill -f 'uvicorn backend_api:app'

# 查看进程
ps aux | grep uvicorn

# 查看端口
ss -tlnp | grep 8000

# 查看日志
tail -f /www/wwwroot/gamenews/backend.log

# 测试 API
curl http://127.0.0.1:8000/api/articles?page_size=10
```

## API 端点

| 端点 | 说明 |
|------|------|
| `http://124.220.81.32:8000/docs` | API 文档 (Swagger) |
| `http://124.220.81.32:8000/api/articles` | 文章列表 |
| `http://124.220.81.32:8000/api/articles/{id}` | 文章详情 |
| `http://124.220.81.32:8000/api/h3/categories` | H3 分类 |
| `http://124.220.81.32:8000/api/h3/pages` | H3 资料页列表 |
| `http://124.220.81.32:8000/api/h3/pages/{id}` | H3 资料页详情 |

## 服务信息

- **服务器 IP**: 124.220.81.32
- **端口**: 8000
- **工作目录**: /www/wwwroot/gamenews
- **Python 版本**: 3.11.6

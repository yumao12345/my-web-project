# 七猫 IP 改编一体化平台

这是一个用于 IP 库管理、编剧投稿、编辑审核、协作留言和管理员配置的 Web 平台。

## 本地运行

```bash
python3 server.py
```

打开：

```text
http://127.0.0.1:8765
```

如需指定端口：

```bash
QIMAO_PORT=8875 python3 server.py
```

## Render 部署

本项目已经准备好 Render Blueprint 配置：

- `render.yaml`：Render Web Service 配置
- `runtime.txt`：Python 版本
- `/health`：健康检查接口

部署前需要把仓库推送到 GitHub、GitLab 或 Bitbucket，然后在 Render 创建 Blueprint。

Render 创建时需要填写：

- `QIMAO_ADMIN_PASSWORD`：管理员入口密码
- `QIMAO_DEMO_ACCESS_CODE`：公网演示访问码，可留空表示不启用访问码

更多步骤见 `Render公网部署说明.md`。

## 数据说明

当前服务使用 SQLite。`data/` 下的本地数据库、上传稿件和临时数据不会提交到 Git 仓库。

Render 免费 Web Service 的文件系统不适合作为长期正式数据存储。若要长期使用，应升级为 Render Disk 或迁移到 PostgreSQL 与对象存储。

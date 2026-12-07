# 部署与恢复

采用 Docker Compose：frontend(Nginx)、api、worker、postgres:16、mongo:7、redis:7；migrate 为一次性前置任务；simulator 通过 demo profile 启动。首次启动执行根目录 `python scripts/setup.py`。服务间使用 Compose 网络，宿主端口仅绑定 127.0.0.1。

## 配置

`.env.example` 为格式参考，生成脚本创建随机 PostgreSQL/JWT/模拟器密钥，并设置公开的本地教学密码。`.env` 被 Git 忽略。JWT HS256 有效期一小时，logout 增加数据库 token_version 撤销该用户所有现有 token。模拟器使用独立 X-API-Key。

数据库事实分工不变：PostgreSQL 是结构化业务及 Outbox 的事务来源；Mongo 保存遥测、规则配置副本、告警与诊断；Redis 只作可重建缓存。API 202 表示事件已持久接收，不表示 Mongo/诊断/工单已完成。`/ready` 检查三库，`/health` 只检查进程。

## 运维命令

```sh
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed
docker compose --profile demo up -d simulator
docker compose ps
docker compose logs --tail 100 api worker
docker compose down
```

升级前先备份 `.env`、PostgreSQL 和 Mongo 数据。不要直接覆盖数据卷或运行 `down -v`。PostgreSQL 可通过 `pg_dump` 逻辑备份；Mongo 使用 `mongodump`/`mongorestore`。Redis 可从事实库回源，设备快照由 Worker 或读取请求重建，健康及利用率榜由正常任务/聚合重建。

## 故障恢复

- Redis 不可用：短时熔断，仪表盘/快照回源；预约仍由 SQL 约束保证，缓存错误写日志。
- Mongo 不可用：`ready` 503、历史查询 503；上报在 SQL 中可靠入队 202，Worker 标记 FAILED 并重试，不能把排队状态称为处理完成。
- Worker 重启：未提交的 SQL 事务和行锁自动回滚，事件重新投递；Mongo event_id 和 source_alert_id 保证幂等。
- Outbox 八次失败后 DEAD_LETTER：管理员 `GET /api/v1/admin/outbox` 查看错误，`POST /api/v1/admin/outbox/{id}/replay` 人工重放。
- 工单关闭后若没有其他开放工单，状态为 OFFLINE（等待新遥测）；最新正常遥测再更新健康分和状态。

课程部署尚未配置公网域名、TLS、真实校园身份或供应商集成；这些不被宣称为已经部署完成。

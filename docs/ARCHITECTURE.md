# 系统架构设计

实现补充：[完整关系图源码](diagrams/implemented-er.mmd)、[已实现业务流](diagrams/implemented-flows.mmd)。Outbox 的 aggregate_id 为多种业务聚合的逻辑标识，不伪装成跨库外键；Mongo 告警与 SQL 工单通过 source_alert_id 幂等关联。

## 架构概览
采用分层单体后端 + 独立 Worker/Simulator，避免课程项目引入不必要的微服务复杂度，同时保持模块边界。

![混合数据库架构](diagrams/hybrid-architecture.svg)

## 逻辑组件
- Web UI：React 路由、页面、状态管理、ECharts。
- API：FastAPI 路由、认证、参数校验、统一错误响应。
- Application Services：预约、设备、遥测、告警、维修、仪表盘服务。
- Persistence：SQLAlchemy/PostgreSQL、MongoDB driver、Redis client。
- Worker：Outbox 消费、告警到工单同步、重试、缓存刷新。
- Simulator：多设备遥测生成，支持正常/异常模式。
- Observability：日志、健康检查、缓存统计、任务失败记录。

## 数据流
### 预约
查询可用时段 → API 校验 → Redis 短期辅助锁 → PostgreSQL 事务插入 → 数据库约束兜底 → 返回成功或 409。Redis 锁不承担最终正确性。

### 遥测
Simulator → API ingest → event_id 去重 → MongoDB 写入 → 规则评分/异常判断 → Redis 快照和排行更新 → 事件投递 → Worker 创建 PostgreSQL 工单。

### 仪表盘
前端请求 → Redis 查缓存 → 命中直接返回；未命中则查询 PostgreSQL/MongoDB → 写入 TTL 缓存 → 返回。业务更新后主动失效相关缓存。

## 数据库选择理由
| 数据库 | 数据特征 | 本项目职责 |
|---|---|---|
| PostgreSQL | 强结构、关联、事务、约束 | 用户、设备、预约、工单 |
| MongoDB | 灵活文档、遥测字段可扩展 | 传感器事件、设备配置、异常历史 |
| Redis | 内存访问、Hash、Sorted Set、TTL | 最新快照、缓存、排行、限流 |

单一 PostgreSQL 可保存所有数据，但高频遥测和实时读取会与事务业务争用；单一 MongoDB 不适合本项目预约约束；Redis 不适合关键业务持久化。混合架构让每类负载由合适存储负责。

## 一致性
PostgreSQL 事务负责单库原子性；Outbox 记录可靠事件；Worker 至少一次投递和幂等消费；告警与工单用 source_alert_id 关联；Redis 使用 Cache Aside、TTL、主动失效。明确存在短暂最终一致性窗口，不使用跨库强一致事务。

## 部署
Docker Compose 至少包含 frontend、api、worker、postgres、mongo、redis，simulator 可按 profile 启动。配置健康检查、持久化卷和环境变量。

## 安全
认证 token、密码哈希、RBAC、CORS 白名单、输入校验、限流、密钥环境变量化。模拟器使用独立 API Key。

## 高级模块的数据流
### 维修运营中心
PostgreSQL maintenance_ticket_events + maintenance_tickets → KPI 聚合服务 → Redis 短 TTL 缓存 → React 图表/看板。技术人员档案和状态保存在 PostgreSQL。备件库存、领料、退回和采购申请均由 PostgreSQL 事务及追加式流水管理；不能由 Redis 保存库存余额事实。

### 资产健康分析
MongoDB telemetry_events/sensor_readings → 规则评分器 → diagnostic_events + alert_events → Outbox/Worker 与 PostgreSQL 工单关联 → Redis 最新健康快照 → React 资产健康页面。异常指数与健康分方向相反。根因建议只作为可解释规则提示，需要维修人员确认。

# AGENTS.md — LabPulse 工程总规范

## 开始前必须阅读
依次阅读 CODEX_START_HERE.md、README.md、docs/PROJECT_PROPOSAL.md、docs/REQUIREMENTS.md、docs/ARCHITECTURE.md、docs/DATABASE_DESIGN.md、docs/API_SPEC.md、docs/design/DESIGN_SYSTEM.md、docs/design/UI_REFERENCE_GUIDE.md、docs/TEST_PLAN.md、docs/ACCEPTANCE_CRITERIA.md 和 docs/IMPLEMENTATION_ROADMAP.md。

## 项目目标
交付真正可运行的校园实验室设备共享与运维平台：React 前端、FastAPI 后端、PostgreSQL、MongoDB、Redis、设备模拟器、后台 Worker、自动化测试和完整文档。

## 固定技术栈
- React + TypeScript + Vite + Ant Design + ECharts
- FastAPI + SQLAlchemy 2 + Pydantic + Alembic
- PostgreSQL 16 + MongoDB 7 + Redis 7
- Pytest + Vitest + Playwright + Locust
- Docker Compose + GitHub Actions

未经 ADR 记录，不得更换核心数据库或框架。

## 数据所有权
- PostgreSQL：用户、角色、实验室、设备主档、预约、维修工单、Outbox，是事务型业务事实来源。
- MongoDB：设备遥测、动态配置、异常事件，是遥测/文档数据来源。
- Redis：缓存、最新状态快照、排行榜、限流和短期协调；不得作为关键业务唯一存储。

跨库采用 Outbox/Worker、幂等和重试，不得声称三种数据库之间存在原生 ACID 分布式事务。

## 前端规范
- 以 docs/design/DESIGN_SYSTEM.md 为视觉规范。
- 以 docs/design/UI_REFERENCE_GUIDE.md 和 docs/design/screens/*.svg 为页面参考。
- SVG 是设计原型，不是最终页面；必须开发真实 React 组件。
- 图表必须由 API 数据驱动；禁止用静态截图、硬编码数组或随机数冒充真实业务数据。
- 每页必须实现加载、空数据、错误、无权限和正常状态。
- 所有按钮、筛选、表单、分页、图表时间范围和详情跳转都必须有真实行为。
- 桌面优先，同时支持平板和手机合理重排。

## 后端与安全
- Pydantic 输入校验、统一错误响应、分页和 UTC 时间。
- 密码安全哈希；API 必须做身份认证和 RBAC。
- 密钥只从环境变量读取；提交 .env.example，不提交真实 .env。
- 预约冲突由 PostgreSQL 事务和数据库约束最终保证，Redis 锁仅减少竞争。
- 写操作考虑幂等；跨库事件可重试、可观测、幂等。
- 数据库/缓存故障不得被吞掉并伪报成功。

## 测试和过程
- 每阶段运行测试并记录命令、环境、结果和失败原因。
- 禁止删除失败测试、降低断言或跳过测试来制造通过结果。
- 性能数字只能来自实际运行结果。
- 先检查仓库现状，保留已有有效内容，不执行破坏性清理。
- 每阶段更新 docs/EXECUTION_LOG.md；中断后先读日志、Git 状态和未完成验收项再继续。
- 不要只给计划，必须写代码、运行测试、修复和复测。

## 文档真实性
不得虚构模块完成情况、团队贡献、测试结果、性能数字、线上部署或真实设备数据。模拟数据标记为 DEMO/SIMULATED。

## 最终交付
源码、迁移、Docker Compose、seed、设备模拟器、Worker、自动化测试、架构/模型图、课程报告、测试结果、答辩脚本和 README。

## 高级模块强制规范
Codex 开发前必须阅读 docs/ADVANCED_MODULES.md 和 docs/design/ADVANCED_MODULES_ACCEPTANCE.md。必须实现 /maintenance-center 和 /equipment/:id/health 两个独立业务页面及其后端闭环。不得将其并入旧工单/监控页而省略独立信息架构。库存必须有事务流水且禁止负数；维修人员活动和 KPI 必须由持久化事件计算；诊断建议必须可解释并标注需人工确认。新增页面 SVG 只作视觉参考，禁止图片替代交互。

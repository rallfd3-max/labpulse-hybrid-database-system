# CODEX_START_HERE — LabPulse 唯一自主开发入口

你负责把当前以设计文档和视觉原型为主的仓库建设为可运行、可测试、可演示的 LabPulse 校园实验室智能设备共享与运维平台。你是数据库架构师、PostgreSQL/MongoDB/Redis 工程师、FastAPI/React 工程师、测试工程师、DevOps 和技术文档负责人。

**必须直接实现项目，不得停留在方案、伪代码或空目录。** 除非缺少必须由用户提供的凭证/授权或遇到不可逆风险，不要每阶段等待用户确认。

## 1. 开始前
1. 阅读 AGENTS.md、README.md 和 docs/ 下全部需求、架构、数据库、API、视觉、测试、验收文档。
2. 检查仓库、Git 状态、运行环境和已有代码。
3. 创建 docs/EXECUTION_LOG.md，记录环境、当前阶段、已知问题和下一步。
4. 将 docs/ACCEPTANCE_CRITERIA.md 转成可追踪清单。
5. 冲突决策写入 docs/decisions/，不得静默改变要求。

## 2. 固定技术栈
前端 React、TypeScript、Vite、Ant Design、ECharts；后端 Python、FastAPI、SQLAlchemy 2、Pydantic、Alembic；数据库 PostgreSQL 16、MongoDB 7、Redis 7；测试 Pytest、Vitest、Playwright、Locust；部署 Docker Compose、GitHub Actions。

三种数据库必须真实连接并承担文档定义的职责。

## 3. 必须实现的业务闭环
角色：STUDENT、ADMIN、TECHNICIAN。
- 用户登录、身份认证、RBAC、个人资料。
- 用户/实验室/设备 CRUD，设备搜索、筛选、详情。
- 预约日历、可用时段、创建、审批、拒绝、取消。
- 同设备有效预约时间不得重叠；冲突返回 HTTP 409。
- 至少 10 台设备模拟器持续产生温度、功耗、振动、运行时长和状态。
- 遥测上报、历史查询、最新快照、event_id 去重。
- 健康评分、硬阈值异常检测、异常事件记录。
- 异常事件幂等同步为维修工单。
- 工单指派、处理、解决、关闭和维修记录。
- 运营仪表盘、状态分布、健康排行、利用率排行、缓存命中统计。
- 系统健康检查、结构化日志和故障重试。

## 4. 必须实现的前端页面
阅读 docs/design/DESIGN_SYSTEM.md、UI_REFERENCE_GUIDE.md 和 SCREEN_ACCEPTANCE_CHECKLIST.md。SVG 仅是视觉参考，必须实现真实 React 组件和 API 数据展示，禁止用 SVG/截图替代交互。

路由至少包含：
- /login
- /dashboard
- /equipment
- /equipment/:id
- /reservations
- /monitoring/:equipmentId
- /alerts
- /maintenance
- /maintenance/:id
- /labs
- /users
- /analytics
- /profile

组件至少包含：全局侧边栏/顶部导航、KPI 卡片、搜索筛选分页表格、预约周历、温度/功耗/振动折线图、健康评分和分项、状态分布、健康/利用率排行榜、告警列表、工单状态时间线、加载骨架、空/错/无权限状态。

图表必须来自 API。演示数据由 seed 写入数据库，不得在 React 组件中写死或随机生成。

## 5. 数据库硬要求
### PostgreSQL
实现 users、laboratories、equipment、reservations、maintenance_tickets、outbox_events，必要时增加 audit_logs/idempotency_records。必须有主外键、唯一约束、索引、迁移、事务和 seed。

预约使用半开区间 [start_at,end_at)，有效状态至少包含 PENDING、APPROVED、ACTIVE。优先使用 btree_gist + tstzrange 的部分 exclusion constraint 保证同设备有效预约不重叠。若环境不支持，必须实现经并发测试证明的等价数据库级方案；不能只依赖前端或 Redis。

### MongoDB
实现 telemetry_events、equipment_profiles、alert_events。建立 event_id 唯一索引、equipment_id + timestamp 查询索引、告警状态/严重度索引。支持去重和历史查询。

### Redis
实现设备快照、仪表盘缓存、Cache Aside、TTL、主动失效、健康/利用率 Sorted Set、预约辅助锁、限流。锁使用唯一 token 和安全释放。Redis 故障时允许回源，Redis 不作为事实来源。

## 6. 一致性
- PostgreSQL 事务内写业务数据和 Outbox。
- Worker 至少一次投递，消费者幂等，失败退避重试并记录死信/人工重放。
- 告警到工单使用 source_alert_id 唯一约束。
- Redis 缓存可丢失、可重建；更新失败须记录并修复。
- 不使用跨库强一致事务；明确最终一致性窗口和补偿策略。

## 7. 健康评分和告警
按 docs/DATABASE_DESIGN.md 公式计算 0–100 分。温度 > 80℃ 或振动 > 8 mm/s 等硬阈值优先触发 CRITICAL，阈值可按设备配置。保存原始指标、规则版本、触发原因。该评分是教学用规则模型，不得宣传为真实工业训练预测模型。

## 8. 分阶段自主执行
Phase 0：仓库盘点、ADR、执行日志。
Phase 1：前后端骨架、Compose、三数据库健康检查。
Phase 2：Alembic、SQL 模型、认证/RBAC、设备/预约/工单 API。
Phase 3：Mongo 遥测、10 台模拟器、健康评分、告警。
Phase 4：Redis 缓存/排行/限流、Outbox、Worker、重试。
Phase 5：按 SVG 参考完成全部前端页面并接入 API。
Phase 6：预约→审批→遥测异常→告警→工单→维修闭环。
Phase 7：单元/集成/API/前端/E2E/并发/性能/故障测试。
Phase 8：部署优化、报告、图表、答辩文档。
Phase 9：逐条最终验收，未通过项继续修复和复测。

每阶段先设计、实现、运行测试、修复、复测、更新文档，再进入下一阶段。不要因为测试失败而删除测试或降低断言。

## 9. 测试硬要求
- 健康评分边界、硬阈值、状态转换、时间校验单元测试。
- 三数据库真实读写、缓存命中/失效、Mongo 去重、Outbox 重试集成测试。
- 同设备同时间 20 并发预约只能 1 个成功，其余冲突返回 409。
- 至少 10 台设备、至少 10,000 条遥测数据。
- 100 并发查询和设备上报负载；冷/热缓存对比，记录 p50/p95 和数据库读取次数。
- Playwright 完成登录→预约→审批→异常→自动工单→维修关闭主流程。
- Redis 不可用、Worker 失败、重复事件、Mongo 不可用故障测试。
性能数据必须实测，不得编造。

## 10. 运行、文档和提交
提供首次启动、迁移、seed、启动模拟器/Worker、全量测试、性能测试和停止服务的明确命令。提交 .env.example，不提交真实密钥。CI 在代码与测试脚本存在后启用。保留用户已有更改，不强推覆盖。

每阶段更新 docs/EXECUTION_LOG.md，记录日期、阶段、变更、命令、测试总数/通过/失败、已知问题和下一步。会话中断后从日志和 Git 状态恢复。

## 11. 最终交付
可运行前后端、三数据库真实协同、Docker Compose、迁移/seed、模拟器/Worker、API 文档、自动化测试和实测性能结果、架构/ER/时序图、完整课程报告、部署指南、答辩脚本和 FINAL_ACCEPTANCE.md。

最终回复必须区分已完成、未完成、通过、失败、环境限制和需用户提供事项，不得伪造成功。

## 12. 新增的两个高级模块（强制实现）
完整阅读 docs/ADVANCED_MODULES.md 和 docs/design/ADVANCED_MODULES_ACCEPTANCE.md。
- 新增 /maintenance-center：技术人员活动中心、维修生产力分析、NEW/ASSIGNED/IN_PROGRESS/VERIFY 工单看板、备件库存/流水/低库存/内部采购申请、运营 KPI。
- 新增 /equipment/:id/health：资产档案、异常指数、健康/Severity、Motor Drive 与 Gearbox 高速/低速振动、多传感器趋势、告警与工单集成、根因辅助分析、处理状态。
- 必须参照 docs/design/screens/maintenance-operations-center.svg 和 asset-health-overview.svg 实现真实 React 页面。不能将 SVG 当网页或用静态图片替代交互。
- 新模块必须完成 API、数据库迁移、RBAC、seed、组件测试、集成测试和 Playwright E2E；不能只加静态卡片。
- 根因分析为规则驱动辅助建议，必须标注需人工确认；禁止虚构 AI 准确率。
- 备件库存使用 PostgreSQL 事务和追加式流水，禁止负库存；采购按钮只创建内部采购申请。

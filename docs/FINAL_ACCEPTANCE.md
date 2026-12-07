# 最终验收记录

2026-12-07 · 本地教学软件交付。实现代码提交：`9073cb2`，后续修复和文档提交见 Git 历史。

自动执行结果与代码检查分别列出。复合页面要求同时参考源码检查和已覆盖的浏览器流程；不声称每个错误组合、每种浏览器都已自动覆盖。全部遥测为 SIMULATED，未接真实硬件或供应商。

## 自动化与运行证据

- Pytest：33 通过，0 失败/跳过；Windows 与 Docker Linux 均执行，容器 XML 另存。
- Vitest：6 通过；Playwright Chromium：3 通过（包含工单拖动、领料、诊断复核、采购收货及管理表单）。
- 独立新数据卷安装：三库 ready UP，10 台设备，每台 1000 条 seed 遥测，登录与前端 200。
- 实际 Redis/Mongo 停机与恢复通过；队列事件恢复后进入 Mongo。
- npm 与 Python 依赖审计无已报告漏洞；仍存在 TestClient 迁移提示和较大的延迟加载图表包。

## 性能实测

| 工作负载 | 样本 | p50 ms | p95 ms | 状态 |
|---|---:|---:|---:|---|
| 冷缓存（串行） | 20 | 24.33 | 33.37 | {'200': 20} |
| 热缓存（串行） | 20 | 18.52 | 22.3 | {'200': 20} |
| 100 并发查询 | 100 | 1315.59 | 2220.61 | {'200': 100} |
| 100 并发上报 | 100 | 1579.08 | 2805.28 | {'202': 100} |

1000 条批上报：{'status': 202, 'accepted': 1000, 'duplicates': 0, 'processing': 'QUEUED', 'source': 'SIMULATED'}。冷/热缓存数据库业务读取分别 100/0 次；不包含认证读取，不能将其理解为所有 SQL 访问次数。

## 主验收清单逐项证据

| 编号 | 要求 | 结论 | 证据 |
|---|---|---|---|
| A-01 | 新克隆仓库后按 README 可启动。 | 实现 / 对应检查通过 | [独立新卷安装](evidence/fresh-install.json)、[Compose](../compose.yaml)、[部署](DEPLOYMENT.md) |
| A-02 | Compose 包含前端、API、PostgreSQL、MongoDB、Redis、Worker。 | 实现 / 对应检查通过 | [独立新卷安装](evidence/fresh-install.json)、[Compose](../compose.yaml)、[部署](DEPLOYMENT.md) |
| A-03 | 健康检查、持久化卷和环境变量配置齐全。 | 实现 / 对应检查通过 | [独立新卷安装](evidence/fresh-install.json)、[Compose](../compose.yaml)、[部署](DEPLOYMENT.md) |
| A-04 | .env.example 无真实密钥。 | 实现 / 对应检查通过 | [独立新卷安装](evidence/fresh-install.json)、[Compose](../compose.yaml)、[部署](DEPLOYMENT.md) |
| A-05 | Alembic 迁移和 seed 可重复执行。 | 实现 / 对应检查通过 | [独立新卷安装](evidence/fresh-install.json)、[Compose](../compose.yaml)、[部署](DEPLOYMENT.md) |
| B-01 | PostgreSQL 存储用户、实验室、设备、预约、工单、Outbox。 | 实现 / 对应检查通过 | [数据库快照及索引](evidence/system-snapshot.json)、[数据库模型](../backend/app/models.py)、[集成测试](../backend/tests/integration/test_business.py) |
| B-02 | MongoDB 存储遥测、动态配置、告警事件。 | 实现 / 对应检查通过 | [数据库快照及索引](evidence/system-snapshot.json)、[数据库模型](../backend/app/models.py)、[集成测试](../backend/tests/integration/test_business.py) |
| B-03 | Redis 实现快照、Cache Aside、TTL、排行和限流。 | 实现 / 对应检查通过 | [数据库快照及索引](evidence/system-snapshot.json)、[数据库模型](../backend/app/models.py)、[集成测试](../backend/tests/integration/test_business.py) |
| B-04 | Redis 不作为关键业务唯一副本。 | 实现 / 对应检查通过 | [数据库快照及索引](evidence/system-snapshot.json)、[数据库模型](../backend/app/models.py)、[集成测试](../backend/tests/integration/test_business.py) |
| B-05 | 索引和数据模型文档齐全。 | 实现 / 对应检查通过 | [数据库快照及索引](evidence/system-snapshot.json)、[数据库模型](../backend/app/models.py)、[集成测试](../backend/tests/integration/test_business.py) |
| C-01 | 三种角色权限正确。 | 实现 / 对应检查通过 | [Pytest](evidence/pytest.xml)、[E2E](evidence/playwright.json)、[业务实现](../backend/app/main.py) |
| C-02 | 用户/实验室/设备 CRUD 正常。 | 实现 / 对应检查通过 | [Pytest](evidence/pytest.xml)、[E2E](evidence/playwright.json)、[业务实现](../backend/app/main.py) |
| C-03 | 预约查询、创建、审批、拒绝、取消正常。 | 实现 / 对应检查通过 | [Pytest](evidence/pytest.xml)、[E2E](evidence/playwright.json)、[业务实现](../backend/app/main.py) |
| C-04 | 同设备有效预约时间不重叠。 | 实现 / 对应检查通过 | [Pytest](evidence/pytest.xml)、[E2E](evidence/playwright.json)、[业务实现](../backend/app/main.py) |
| C-05 | 至少 10 台模拟设备。 | 实现 / 对应检查通过 | [Pytest](evidence/pytest.xml)、[E2E](evidence/playwright.json)、[业务实现](../backend/app/main.py) |
| C-06 | 至少 10,000 条遥测可写入和查询。 | 实现 / 对应检查通过 | [Pytest](evidence/pytest.xml)、[E2E](evidence/playwright.json)、[业务实现](../backend/app/main.py) |
| C-07 | 健康评分和硬阈值告警正确。 | 实现 / 对应检查通过 | [Pytest](evidence/pytest.xml)、[E2E](evidence/playwright.json)、[业务实现](../backend/app/main.py) |
| C-08 | 异常自动转维修工单。 | 实现 / 对应检查通过 | [Pytest](evidence/pytest.xml)、[E2E](evidence/playwright.json)、[业务实现](../backend/app/main.py) |
| C-09 | 工单分配、处理、解决、关闭正常。 | 实现 / 对应检查通过 | [Pytest](evidence/pytest.xml)、[E2E](evidence/playwright.json)、[业务实现](../backend/app/main.py) |
| C-10 | 仪表盘、图表和排行榜来自 API。 | 实现 / 对应检查通过 | [Pytest](evidence/pytest.xml)、[E2E](evidence/playwright.json)、[业务实现](../backend/app/main.py) |
| D-01 | 登录页符合视觉参考。 | 实现 / 对应检查通过 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| D-02 | 总览页有 KPI、趋势、状态分布、最近设备。 | 实现 / 对应检查通过 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| D-03 | 设备列表有搜索、筛选、分页、状态和健康分。 | 实现 / 对应检查通过 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| D-04 | 预约页有日历、时段选择和冲突提示。 | 实现 / 对应检查通过 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| D-05 | 监控页有温度/功耗/振动、健康分和历史趋势。 | 实现 / 对应检查通过 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| D-06 | 告警中心有严重程度/状态筛选和详情。 | 实现 / 对应检查通过 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| D-07 | 工单页有指派、状态流转和处理记录。 | 实现 / 对应检查通过 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| D-08 | 所有按钮、筛选、表单和分页真实可用。 | 实现 / 对应检查通过 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| D-09 | 加载/空/错误/无权限状态齐全。 | 实现 / 对应检查通过 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| D-10 | 不存在静态截图代替业务组件。 | 实现 / 对应检查通过 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| E-01 | PostgreSQL 预约约束通过并发测试。 | 实现 / 对应检查通过 | [故障实测](evidence/fault-injection.json)、[Worker](../backend/app/worker.py)、[并发及幂等回归](../backend/tests/integration/test_business.py) |
| E-02 | 幂等请求不重复创建。 | 实现 / 对应检查通过 | [故障实测](evidence/fault-injection.json)、[Worker](../backend/app/worker.py)、[并发及幂等回归](../backend/tests/integration/test_business.py) |
| E-03 | Outbox Worker 可重试。 | 实现 / 对应检查通过 | [故障实测](evidence/fault-injection.json)、[Worker](../backend/app/worker.py)、[并发及幂等回归](../backend/tests/integration/test_business.py) |
| E-04 | 重复告警不重复建工单。 | 实现 / 对应检查通过 | [故障实测](evidence/fault-injection.json)、[Worker](../backend/app/worker.py)、[并发及幂等回归](../backend/tests/integration/test_business.py) |
| E-05 | Redis 失效可回源/重建。 | 实现 / 对应检查通过 | [故障实测](evidence/fault-injection.json)、[Worker](../backend/app/worker.py)、[并发及幂等回归](../backend/tests/integration/test_business.py) |
| E-06 | 故障注入有结果记录。 | 实现 / 对应检查通过 | [故障实测](evidence/fault-injection.json)、[Worker](../backend/app/worker.py)、[并发及幂等回归](../backend/tests/integration/test_business.py) |
| F-01 | 单元测试通过。 | 实现 / 对应检查通过 | [后端结果](evidence/pytest.xml)、[组件结果](evidence/vitest.xml)、[浏览器结果](evidence/playwright.json)、[性能原始数据](evidence/benchmark.json) |
| F-02 | API/集成测试通过。 | 实现 / 对应检查通过 | [后端结果](evidence/pytest.xml)、[组件结果](evidence/vitest.xml)、[浏览器结果](evidence/playwright.json)、[性能原始数据](evidence/benchmark.json) |
| F-03 | 前端组件测试通过。 | 实现 / 对应检查通过 | [后端结果](evidence/pytest.xml)、[组件结果](evidence/vitest.xml)、[浏览器结果](evidence/playwright.json)、[性能原始数据](evidence/benchmark.json) |
| F-04 | Playwright 主业务闭环通过。 | 实现 / 对应检查通过 | [后端结果](evidence/pytest.xml)、[组件结果](evidence/vitest.xml)、[浏览器结果](evidence/playwright.json)、[性能原始数据](evidence/benchmark.json) |
| F-05 | 20 并发预约正确性测试通过。 | 实现 / 对应检查通过 | [后端结果](evidence/pytest.xml)、[组件结果](evidence/vitest.xml)、[浏览器结果](evidence/playwright.json)、[性能原始数据](evidence/benchmark.json) |
| F-06 | 100 并发查询和遥测压力测试已执行。 | 实现 / 对应检查通过 | [后端结果](evidence/pytest.xml)、[组件结果](evidence/vitest.xml)、[浏览器结果](evidence/playwright.json)、[性能原始数据](evidence/benchmark.json) |
| F-07 | 缓存冷/热对比有原始结果。 | 实现 / 对应检查通过 | [后端结果](evidence/pytest.xml)、[组件结果](evidence/vitest.xml)、[浏览器结果](evidence/playwright.json)、[性能原始数据](evidence/benchmark.json) |
| F-08 | 失败项和已知问题如实记录。 | 实现 / 对应检查通过 | [后端结果](evidence/pytest.xml)、[组件结果](evidence/vitest.xml)、[浏览器结果](evidence/playwright.json)、[性能原始数据](evidence/benchmark.json) |
| G-01 | README、部署说明和 API 文档完整。 | 实现 / 对应检查通过 | [README](../README.md)、[课程报告](COURSE_REPORT.md)、[测试报告](TEST_REPORT.md)、[答辩脚本](DEMO_SCRIPT.md)、[架构图](diagrams/implemented-flows.mmd) |
| G-02 | 架构、ER、预约时序、告警工单流程图齐全。 | 实现 / 对应检查通过 | [README](../README.md)、[课程报告](COURSE_REPORT.md)、[测试报告](TEST_REPORT.md)、[答辩脚本](DEMO_SCRIPT.md)、[架构图](diagrams/implemented-flows.mmd) |
| G-03 | 课程报告完成。 | 实现 / 对应检查通过 | [README](../README.md)、[课程报告](COURSE_REPORT.md)、[测试报告](TEST_REPORT.md)、[答辩脚本](DEMO_SCRIPT.md)、[架构图](diagrams/implemented-flows.mmd) |
| G-04 | 测试报告有真实结果。 | 实现 / 对应检查通过 | [README](../README.md)、[课程报告](COURSE_REPORT.md)、[测试报告](TEST_REPORT.md)、[答辩脚本](DEMO_SCRIPT.md)、[架构图](diagrams/implemented-flows.mmd) |
| G-05 | 答辩脚本完整。 | 实现 / 对应检查通过 | [README](../README.md)、[课程报告](COURSE_REPORT.md)、[测试报告](TEST_REPORT.md)、[答辩脚本](DEMO_SCRIPT.md)、[架构图](diagrams/implemented-flows.mmd) |
| G-06 | 团队贡献由真实成员填写。 | 待真实成员确认 | TEAM_CONTRIBUTIONS.md（保留真实署名空位） |
| G-07 | FINAL_ACCEPTANCE.md 逐项附证据。 | 实现 / 对应检查通过 | [README](../README.md)、[课程报告](COURSE_REPORT.md)、[测试报告](TEST_REPORT.md)、[答辩脚本](DEMO_SCRIPT.md)、[架构图](diagrams/implemented-flows.mmd) |
| H-01 | /maintenance-center 独立页面完成。 | 实现 / 对应检查通过 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| H-02 | 技术人员活动、专业、在岗状态和当前任务可查看/更新。 | 实现 / 对应检查通过 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| H-03 | 生产力指标有明确口径和真实事件数据。 | 实现 / 对应检查通过 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| H-04 | 工单 Kanban 有服务端状态流转和并发版本保护。 | 实现 / 对应检查通过 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| H-05 | 备件 CRUD、库存流水、工单用料、低库存预警完成。 | 实现 / 对应检查通过 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| H-06 | 内部采购申请可创建、审批和收货。 | 实现 / 对应检查通过 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| H-07 | 并发库存领用不会产生负库存。 | 实现 / 对应检查通过 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| I-01 | /equipment/:id/health 独立页面完成。 | 实现 / 对应检查通过 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| I-02 | 资产档案、异常指数、健康分和 Severity 完成。 | 实现 / 对应检查通过 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| I-03 | Motor Drive / Gearbox High-Speed / Gearbox Low-Speed 传感器支持。 | 实现 / 对应检查通过 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| I-04 | 告警列表、告警趋势、多传感器趋势完成。 | 实现 / 对应检查通过 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| I-05 | 告警与维修工单双向关联。 | 实现 / 对应检查通过 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| I-06 | 根因辅助分析有证据、规则版本和人工复核机制。 | 实现 / 对应检查通过 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| I-07 | 数据处理状态可观测，失败可定位。 | 实现 / 对应检查通过 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| I-08 | 不存在虚构 AI Accuracy 或随机生成的诊断数据。 | 实现 / 对应检查通过 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |

## 页面逐项检查

| 分组 | 要求 | 检查依据 |
|---|---|---|
| 全局 | 侧边栏、顶部导航、角色菜单和当前页状态正确。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| 全局 | 直接访问无权限路由会被保护。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| 全局 | 统一设计 Token。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| 全局 | 加载、空、错误、无权限状态完整。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| 全局 | 没有死按钮、假链接和无响应表单。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /login | 正确账号登录；错误密码提示。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /login | Token 安全保存，退出清理。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /login | 角色不同，登录后入口不同。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /dashboard | 设备总数、使用中、开放告警、待审批来自 API。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /dashboard | 趋势图使用后端数据和真实时间。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /dashboard | 健康分布来自真实设备评分。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /dashboard | 最近设备可进入详情。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /dashboard | 刷新后数据仍来自数据库/缓存。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /equipment | 搜索、实验室/状态筛选、分页有效。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /equipment | 新增/编辑/停用有权限校验。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /equipment | 状态和健康分与 API 一致。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /reservations | 周历切换有效。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /reservations | 可用/占用/本人预约状态清楚。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /reservations | 表单校验开始早于结束。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /reservations | 409 冲突提示明确。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /reservations | 审批/拒绝后日历更新。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /reservations | 学生只能取消符合规则的本人预约。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /monitoring/:equipmentId | 温度、功耗、振动有单位和更新时间。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /monitoring/:equipmentId | 健康分和分项解释正确。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /monitoring/:equipmentId | 历史图表来自 MongoDB。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /monitoring/:equipmentId | 最新快照优先 Redis，可安全回源。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /monitoring/:equipmentId | 无数据时不生成随机曲线。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /monitoring/:equipmentId | 异常后告警可见。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /alerts | 统计来自 API。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /alerts | 严重程度、状态、设备筛选有效。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /alerts | 详情有观察值、阈值、规则和原因。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /alerts | 确认/解决动作更新后端。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /alerts | 工单可追溯 source_alert_id。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /maintenance | KPI 和列表来自 PostgreSQL API。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /maintenance | 状态、优先级、负责人筛选有效。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /maintenance | 管理员可分配。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /maintenance | 维修人员只能处理分配给自己的工单。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /maintenance | 时间线和处理记录持久化。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /maintenance | 关闭后设备状态按规则更新。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| 其他 | 实验室管理 CRUD。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| 其他 | 用户管理 CRUD 和角色限制。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| 其他 | 统计分析来自 API。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| 其他 | 个人中心只修改允许字段。 | [React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json) |
| /maintenance-center | 技术人员卡片展示真实档案、状态和当前工单。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| /maintenance-center | 在岗状态更新有权限控制和持久化。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| /maintenance-center | 生产力图表按选择时间范围请求 API。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| /maintenance-center | 工单看板列、卡片和状态转换与后端一致。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| /maintenance-center | 过期版本/非法转换给出错误并恢复 UI。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| /maintenance-center | 备件库存数量、预留量和最低库存正确。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| /maintenance-center | 入库、领用、退回、调整产生库存流水。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| /maintenance-center | 低库存可创建内部采购申请；不伪称真实下单。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| /maintenance-center | 所有 KPI 由 API 返回。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| /equipment/:id/health | 资产档案、型号、位置和状态来自设备 API。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| /equipment/:id/health | 异常指数和健康分方向有明确说明。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| /equipment/:id/health | 三类部件振动数据及单位正确。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| /equipment/:id/health | 告警列表可跳转到关联维修工单。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| /equipment/:id/health | 告警趋势和传感器趋势来自 API。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| /equipment/:id/health | 不同单位不会错误共用同一纵轴。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| /equipment/:id/health | 根因建议显示证据、规则版本和人工复核提示。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| /equipment/:id/health | 处理状态显示真实时间、失败和重试信息。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| /equipment/:id/health | 无数据/传感器离线时显示空状态，不生成随机曲线。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |

## 高级模块逐项检查

| 分组 | 要求 | 检查依据 |
|---|---|---|
| 维修运营中心 | 独立路由 /maintenance-center。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| 维修运营中心 | 技术人员档案、在岗状态、当前任务和任务进度。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| 维修运营中心 | 生产力指标真实可追溯，时间范围筛选有效。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| 维修运营中心 | 工单 Kanban 服务端状态转换、乐观锁和权限控制。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| 维修运营中心 | 备件库存 CRUD、流水、工单领用/退回。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| 维修运营中心 | 低库存预警、采购申请、审批和收货流程。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| 维修运营中心 | 并发领料不超卖，重复请求幂等。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| 维修运营中心 | 加载、空、错误、无权限状态齐全。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| 智能资产健康分析 | 独立路由 /equipment/:id/health。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| 智能资产健康分析 | 设备档案、服务历史和真实传感器数据。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| 智能资产健康分析 | 异常指数 0–100（越高越异常）与健康分 0–100（越高越健康）明确区分。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| 智能资产健康分析 | Motor Drive、Gearbox High-Speed、Gearbox Low-Speed 指标和单位正确。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| 智能资产健康分析 | 告警、阈值、趋势、工单关联正确。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| 智能资产健康分析 | 多传感器趋势由 API 驱动，单位分轴/分图。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| 智能资产健康分析 | 根因建议显示证据、规则版本和人工复核说明。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| 智能资产健康分析 | 处理流水显示阶段、更新时间、错误和重试。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| 智能资产健康分析 | 不出现虚构 AI 准确率、随机图表或静态截图替代功能。 | [资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json) |
| 跨模块闭环 | 资产告警可以生成/关联维修工单。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| 跨模块闭环 | 维修运营中心能看到该工单并分配人员。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| 跨模块闭环 | 维修人员可领用所需备件并记录流水。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| 跨模块闭环 | 工单关闭后资产服务历史、健康状态和运营统计更新。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |
| 跨模块闭环 | Playwright 完成以上闭环。 | [维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json) |

## 未完成、范围限制与用户事项

- 真实课程成员姓名和分工仍需本人填写，未虚构专业团队成员。
- 远程 GitHub Actions 代码提交 `42c22ee` 已通过，[成功运行 #2](https://github.com/rallfd3-max/labpulse-hybrid-database-system/actions/runs/47787901747)，详见 [CI_STATUS.md](CI_STATUS.md)；本文件测试数量来自本地和 Docker 实测。
- 没有真实硬件、校园 SSO、公网 TLS 或供应商下单；教学模拟和内部采购与其明确区分。
- 单 MAIN 库位；图表模块按需加载后仍约 377 KB gzip，首次登录入口约 257 KB gzip；没有执行长时间稳定性、Firefox 或 Safari 测试。
- 当前无已知失败的本地自动化用例。

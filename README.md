# LabPulse — 校园实验室智能设备共享与运维平台

> 基于 PostgreSQL + MongoDB + Redis 的混合数据库课程设计项目。

LabPulse 面向高校实验室，提供设备档案、共享预约、设备遥测监控、异常预警、维修工单和运营分析。项目重点展示三种数据库在事务型数据、文档型遥测数据和实时缓存场景中的协同。

## 当前仓库状态

已实现 React/TypeScript 前端、FastAPI API、Alembic 迁移、PostgreSQL/MongoDB/Redis、Outbox Worker、教学模拟器及测试。实现与验收证据见 [最终验收](docs/FINAL_ACCEPTANCE.md)，原始 SVG 继续作为设计依据。

V2 增加工单/预约双拖拽、持久化停用反馈、独立数据分析工作台、学生教学设备目录。改进内容和验收见 [V2 改进文档](docs/IMPROVEMENT_PLAN_V2.md)。新增 28 台 DEMO 教学设备，覆盖 3D 打印、车床/数控、激光、电子、测量及机器人；历史预约和遥测明确标记为模拟样本。

## 首次运行

需要 Docker Desktop Linux 引擎、Docker Compose；启动脚本需要 Python 3.12 或 PowerShell 7。端口仅绑定本机。

```powershell
git clone https://github.com/rallfd3-max/labpulse-hybrid-database-system.git
cd labpulse-hybrid-database-system
python scripts/setup.py
# 或 PowerShell 7：./scripts/setup.ps1
docker compose --profile demo up -d simulator
```

脚本仅在 `.env` 不存在时生成本地密钥；不会重置已有凭据或数据卷。前端 [localhost:5173](http://localhost:5173)，OpenAPI [localhost:8000/docs](http://localhost:8000/docs)，依赖状态 [ready](http://localhost:8000/api/v1/ready)。

本地教学账号 `admin` / `technician` / `student`；首次启动脚本的公开演示密码为 `LabPulse-Demo-2026!`，实际取 `.env` 的 `DEMO_PASSWORD`。另有 `technician2`、`technician3`。这些均为合成测试身份，不能用作真实账户。seed 可重复执行，已有密码不会自动覆盖。

```powershell
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed
docker compose exec api python -m app.catalog_seed
docker compose logs -f api worker simulator
docker compose down
```

`down` 保留三个数据卷；不要添加 `-v`，除非有意清空本地数据。

## 开发与测试

```powershell
uv python install 3.12
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe --require-hashes -r backend/requirements.lock
docker compose up -d postgres mongo redis
./scripts/dev-backend.ps1 migrate
./scripts/dev-backend.ps1 seed
# 独立终端：./scripts/dev-backend.ps1 api / worker
cd frontend
npm ci
npm run dev
```

```powershell
# 仓库根目录；pytest 为每轮创建独立 PostgreSQL/Mongo 数据库和 Redis DB 15
./scripts/dev-backend.ps1 test
# 已运行的 Docker API 内执行隔离测试
docker compose exec -e TEST_DB_HOST=postgres -e TEST_MONGO_URL=mongodb://mongo:27017 -e TEST_REDIS_URL=redis://redis:6379/15 api python -m pytest -q
cd frontend
npm test
npm run build
npx playwright install chromium
# 为确定性异常闭环测试，先在根目录 docker compose stop simulator
npm run e2e
cd ..
./.venv/Scripts/python.exe scripts/benchmark.py
./.venv/Scripts/python.exe scripts/fault_injection.py
```

故障脚本会短暂停止并恢复本项目 Redis/Mongo 容器，只在本地教学部署执行；勿与 E2E 同时运行。压力脚本实际创建 SIMULATED 遥测，原始结果写入 `docs/evidence/`。测试和 E2E 会使用、撤销演示账户 token，运行测试时请勿同时使用同一账户操作。

E2E 结束后可 `docker compose --profile demo up -d simulator` 恢复连续模拟，避免连续模拟器的正常数据覆盖测试中注入的单点异常。

## 功能与边界

- 资产、实验室和用户管理；JWT、服务端 RBAC、退出撤销、软停用和追加式审计。
- 预约周/月历、审批/拒绝/取消；PostgreSQL GiST 排斥约束保障有效预约无重叠，幂等键防重复。
- 遥测可靠接收返回 202；Worker 完成 Mongo 遥测、规则诊断、告警去重、自动工单和 Redis 快照/排行榜。八次失败进入死信，管理员可重放。
- `/maintenance-center`：人员活动、生产力、六列状态看板、版本校验、事务库存/领退料/预留、内部采购审批和收货。
- `/equipment/:id/health`：相反方向的健康分与异常指数、三类部件、分单位曲线、告警关联、诊断证据、人工复核和处理状态。
- 关闭工单不重写历史健康分。必须接收正常新遥测，设备才恢复为可用；有其他开放工单则仍保留维修状态。
- 所有遥测均为 SIMULATED；诊断为教学规则，无硬件连接、训练模型或外部供应商下单。库存当前为 MAIN 单库位。

详细说明：[部署](docs/DEPLOYMENT.md)、[测试报告](docs/TEST_REPORT.md)、[课程报告](docs/COURSE_REPORT.md)、[答辩脚本](docs/DEMO_SCRIPT.md)。

## Codex 开发入口

1. [CODEX_START_HERE.md](CODEX_START_HERE.md)
2. [AGENTS.md](AGENTS.md)
3. [需求规格](docs/REQUIREMENTS.md)
4. [系统架构](docs/ARCHITECTURE.md)
5. [数据库设计](docs/DATABASE_DESIGN.md)
6. [UI 视觉参考](docs/design/UI_REFERENCE_GUIDE.md)
7. [测试计划](docs/TEST_PLAN.md)
8. [最终验收标准](docs/ACCEPTANCE_CRITERIA.md)

## 目标技术栈

React、TypeScript、Vite、Ant Design、ECharts；Python、FastAPI、SQLAlchemy 2、Alembic；PostgreSQL 16、MongoDB 7、Redis 7；Pytest、Vitest、Playwright、Locust；Docker Compose、GitHub Actions。

## 原创 UI 视觉参考

下列 SVG 是为 LabPulse 定制的矢量页面原型，不是运行截图。Codex 必须据此实现真实 React 页面，使用 API 数据驱动图表，不能用图片替代交互。

![登录页](docs/design/screens/login.svg)
![运营总览](docs/design/screens/dashboard-overview.svg)
![设备管理](docs/design/screens/equipment-management.svg)
![预约日历](docs/design/screens/booking-calendar.svg)
![设备监控](docs/design/screens/equipment-monitoring.svg)
![异常预警](docs/design/screens/alerts-center.svg)
![维修工单](docs/design/screens/maintenance-workorders.svg)

## 架构和业务图

- [混合数据库架构](docs/diagrams/hybrid-architecture.svg)
- [核心实体关系](docs/diagrams/er-overview.svg)
- [预约并发时序](docs/diagrams/reservation-sequence.svg)
- [遥测到维修工单流程](docs/diagrams/alert-to-maintenance.svg)

## 课程设计边界

遥测由模拟器生成；健康评分为可解释规则模型，不声称经过真实工业数据训练；不连接真实校园设备。最终报告和测试结果必须来自实际运行，不能将设计原型写成系统截图。

## 高级运维与设备健康模块（新增，必做）

- [维修运营中心 SVG](docs/design/screens/maintenance-operations-center.svg)：技术人员活动、生产力分析、工单 Kanban、备件库存。
- [资产健康分析 SVG](docs/design/screens/asset-health-overview.svg)：异常指数、设备健康、部件振动、告警趋势、传感器趋势、根因辅助分析。
- [高级模块完整规格](docs/ADVANCED_MODULES.md)
- [高级模块验收清单](docs/design/ADVANCED_MODULES_ACCEPTANCE.md)

这两页是正式必做模块，不是可选扩展。使用 LabPulse 自有品牌和视觉，不复制第三方品牌；数据和图表必须来自后端。

### 高级模块页面预览

![智能维修运营中心](docs/design/screens/maintenance-operations-center.svg)

![智能设备资产健康分析](docs/design/screens/asset-health-overview.svg)

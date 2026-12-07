# LabPulse — 校园实验室智能设备共享与运维平台

> 基于 PostgreSQL + MongoDB + Redis 的混合数据库课程设计项目。

LabPulse 面向高校实验室，提供设备档案、共享预约、设备遥测监控、异常预警、维修工单和运营分析。项目重点展示三种数据库在事务型数据、文档型遥测数据和实时缓存场景中的协同。

## 当前仓库状态

本仓库先提供项目需求、技术决策、原创 SVG 界面原型、架构图、数据模型图、测试计划和 Codex 自主开发说明。**这些设计文件不代表前后端已经开发完成。**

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

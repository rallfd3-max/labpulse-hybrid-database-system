# 设计资产清单

## 原创 UI 矢量参考
| 文件 | 内容 | 页面 |
|---|---|---|
| screens/login.svg | 双栏登录页 | /login |
| screens/dashboard-overview.svg | 运营总览、KPI、趋势和设备表 | /dashboard |
| screens/equipment-management.svg | 设备搜索、筛选、资产表 | /equipment |
| screens/booking-calendar.svg | 周预约日历和预约表单 | /reservations |
| screens/equipment-monitoring.svg | 设备指标、健康评分和趋势 | /monitoring/:equipmentId |
| screens/alerts-center.svg | 告警 KPI、告警队列和工单入口 | /alerts |
| screens/maintenance-workorders.svg | 工单 KPI 和工单队列 | /maintenance |

## 架构/业务图
- ../diagrams/hybrid-architecture.svg：React、FastAPI、Worker 和三数据库职责。
- ../diagrams/er-overview.svg：PostgreSQL 核心实体关系。
- ../diagrams/reservation-sequence.svg：预约并发保护流程。
- ../diagrams/alert-to-maintenance.svg：遥测到工单的最终一致性流程。

## 使用约束
SVG 是原创设计参考资产，可在项目中展示和修改；不能作为最终页面或运行截图。实际页面必须用 React/CSS 组件、ECharts 和真实 API。最终报告中的系统截图必须在实际运行后重新截取。

## 新增高级页面原型
| 文件 | 内容 | 页面 |
|---|---|---|
| screens/maintenance-operations-center.svg | 技术人员活动、维修生产力、工单看板、备件库存 | /maintenance-center |
| screens/asset-health-overview.svg | 资产档案、异常指数、健康度、部件振动、告警趋势、根因分析 | /equipment/:id/health |

这两张原型基于用户提供的两张参考截图重新绘制，使用 LabPulse 品牌；不复制第三方品牌或商标。

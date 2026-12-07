# UI 视觉参考与页面实现映射

## 重要说明
docs/design/screens/ 中 SVG 是为 LabPulse 定制的原创矢量 UI 原型，不是运行截图。Codex 必须将其转化为真实 React 组件、表格、表单、路由、图表和 API 数据展示。禁止把 SVG 当背景或用图片替代交互。

## 页面映射
| 参考图 | 路由 | 必须实现 | 数据来源 |
|---|---|---|---|
| login.svg | /login | 登录表单、错误提示、品牌介绍 | auth API |
| dashboard-overview.svg | /dashboard | KPI、趋势、健康分布、最近设备 | dashboard API + Redis |
| equipment-management.svg | /equipment | 搜索、筛选、分页、状态、健康分 | equipment API |
| booking-calendar.svg | /reservations | 周历、设备选择、日期时间、冲突反馈 | reservation/availability API |
| equipment-monitoring.svg | /monitoring/:equipmentId | 最新指标、健康分、历史曲线、阈值 | Mongo telemetry + Redis snapshot |
| alerts-center.svg | /alerts | 告警 KPI、严重程度、告警队列、工单入口 | alert API |
| maintenance-workorders.svg | /maintenance | 工单 KPI、队列、优先级、负责人、状态 | PostgreSQL API |

## 登录页
左侧品牌介绍，右侧用户名/邮箱、密码、登录按钮、错误提示和加载状态。未实现密码重置时不得显示假链接。登录后按角色导航。

## 运营总览
KPI：设备总数、当前使用、开放告警、待审批预约。图表：24 小时遥测/使用趋势、设备健康状态分布。表格：资产编号、实验室、状态、健康分、更新时间。数值全部来自 API；点击设备进入详情。

## 设备管理
搜索名称/资产编号/实验室；按实验室、状态、健康分筛选；新增/编辑表单；表格列含资产编号、设备名、实验室、状态、健康分、下次预约、操作；分页和详情跳转。停用需确认和权限校验。

## 预约日历
周视图和日期切换；设备选择、日期、起止时间；区分可用、已预约和本人预约；提交前可查询 availability，但最终由数据库约束冲突；409 显示明确提示；支持我的预约和取消规则。

## 设备监控
显示设备档案、运行状态、更新时间；健康评分及解释；温度/功耗/振动当前值和单位；历史折线图和时间范围；告警及阈值。首版每 5 秒轮询，离页停止轮询。Mongo 存历史，Redis 提供快照，Redis 故障允许 API 回源。

## 告警中心
开放/严重/警告/今日解决统计；按严重程度、状态、设备和时间筛选；详情显示 rule_code、版本、观察值、阈值、原因和时间；支持确认/解决；可追溯来源工单。

## 维修工单
Open/In Progress/Resolved 等 KPI；表格含工单号、设备、问题、负责人、优先级、状态、更新时间；管理员分配，维修人员记录处理和解决说明；详情显示状态时间线和来源告警；后端校验角色和状态转换。

## 通用要求
所有页面有加载、空、错误和无权限状态；图表 API 驱动；按钮有真实行为；关键交互有组件测试和 Playwright 测试；页面完成情况写入 EXECUTION_LOG.md。

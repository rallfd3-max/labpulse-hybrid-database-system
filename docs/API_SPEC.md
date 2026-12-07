# REST API 规范

Base path：/api/v1。JSON 请求/响应；时间使用 ISO-8601 UTC；认证接口外使用 Bearer Token。分页默认 page=1、page_size=20，最大 100。

## 实现补充

运行时完整 OpenAPI：`http://localhost:8000/docs`（导出见 `docs/evidence/openapi.json`）。遥测入口使用独立 X-API-Key，返回 202/QUEUED，accepted 与 duplicates 为实际计数；批大小 1–1000。历史趋势 page_size 最大1000，列表通常最大100；部分小型字典/团队/库存接口返回带 pagination 的完整集合。

新增：PUT `/equipment/{id}/rules`（管理员，含 sensors/硬阈值配置，Outbox 同步 Mongo）；POST `/admin/simulator/{id}/normal|anomaly`（管理员）；GET `/admin/outbox` 和 POST `/admin/outbox/{id}/replay`。公开注册默认关闭，由管理员创建角色。

工单统一使用 POST `/maintenance/tickets/{id}/transition`，请求含 target_status、expected_version、可选 assignee_id、note、fault_cause。ASSIGNED/RESOLVED/CLOSED 需要管理员；VERIFY 要求维修结果与故障原因。库存写入必须 Idempotency-Key；RESERVE/RELEASE/ISSUE/RETURN 要关联工单。采购 approve/receive 仅内部流程，重复收货返回409。

示例（TOKEN、KEY 为占位符）：

```http
POST /api/v1/maintenance/tickets/TICKET_ID/transition
Authorization: Bearer TOKEN
Content-Type: application/json

{"target_status":"ASSIGNED","expected_version":1,"assignee_id":"TECHNICIAN_ID","note":"检查冷却系统"}
```

## 统一响应
列表：{ "data": [], "pagination": { "page": 1, "page_size": 20, "total": 0 } }
错误：{ "error": { "code": "RESERVATION_CONFLICT", "message": "Selected time slot is unavailable", "details": {} }, "request_id": "..." }
状态码：200、201、204、400、401、403、404、409、422、429、500、503。

## 身份认证
- POST /auth/login
- POST /auth/logout
- GET /auth/me
- POST /auth/register（若启用，公开注册默认仅 STUDENT；管理角色只能由 ADMIN 创建）

## 用户与实验室
- GET/POST /users（列表/创建，ADMIN）
- GET/PATCH/DELETE /users/{id}（本人或 ADMIN；删除建议软停用）
- GET/POST /labs
- GET/PATCH/DELETE /labs/{id}

## 设备
- GET /equipment（支持 q、lab_id、status、min_health、page、page_size）
- POST /equipment（ADMIN）
- GET/PATCH/DELETE /equipment/{id}
- GET /equipment/{id}/availability?from=&to=
- GET /equipment/{id}/snapshot

## 预约
- GET /reservations（学生仅本人，ADMIN 可筛选全量）
- POST /reservations（支持 Idempotency-Key 请求头）
- GET /reservations/{id}
- POST /reservations/{id}/approve（ADMIN）
- POST /reservations/{id}/reject（ADMIN）
- POST /reservations/{id}/cancel
- POST /reservations/{id}/complete
冲突必须返回 HTTP 409。

## 遥测和异常
- POST /telemetry/ingest（模拟器/API Key 授权，支持单条/批量）
- GET /equipment/{id}/telemetry/latest
- GET /equipment/{id}/telemetry/history?from=&to=&interval=
- GET /alerts（severity、status、equipment_id、时间筛选）
- GET /alerts/{id}
- POST /alerts/{id}/acknowledge
- POST /alerts/{id}/resolve

## 维修工单
- GET/POST /maintenance/tickets
- GET /maintenance/tickets/{id}
- POST /maintenance/tickets/{id}/assign
- POST /maintenance/tickets/{id}/start
- POST /maintenance/tickets/{id}/resolve
- POST /maintenance/tickets/{id}/close
- GET /maintenance/tickets/{id}/history

## 仪表盘
- GET /dashboard/summary
- GET /dashboard/telemetry-trends?range=
- GET /dashboard/status-distribution
- GET /dashboard/rankings/health
- GET /dashboard/rankings/utilization
- GET /dashboard/cache-stats（ADMIN）

## 运维
- GET /health（进程存活）
- GET /ready（分别检查 PostgreSQL、MongoDB、Redis）
- POST /admin/simulator/mode（ADMIN，切换指定设备正常/异常模式）

所有写接口必须校验身份、权限、输入、状态转换和幂等规则。生成 OpenAPI 文档和可复现请求示例。

## 高级维修运营中心
- GET /maintenance/operations/summary?range=7d|30d|90d
- GET /maintenance/technicians?availability=
- GET /maintenance/technicians/{id}/activity
- PATCH /maintenance/technicians/{id}/presence
- GET /maintenance/board
- POST /maintenance/tickets/{id}/transition（含 target_status、expected_version）

## 备件库存
- GET/POST /inventory/parts
- GET/PATCH /inventory/parts/{id}
- GET /inventory/low-stock
- GET /inventory/transactions?part_id=&ticket_id=
- POST /inventory/transactions（RECEIPT/ISSUE/RETURN/ADJUSTMENT）
- POST /inventory/purchase-requests；GET /inventory/purchase-requests
- POST /inventory/purchase-requests/{id}/approve
- POST /inventory/purchase-requests/{id}/receive

## 资产健康与诊断
- GET /equipment/{id}/health-overview
- GET /equipment/{id}/diagnostics
- GET /equipment/{id}/sensor-trends?from=&to=&interval=
- GET /equipment/{id}/service-history
- GET /equipment/{id}/alarms
- POST /diagnostics/{id}/review

所有接口必须有 RBAC、输入校验、分页、UTC 时间、统一错误响应和审计。库存写接口必须防重复提交；状态转换需 expected_version 防止并发覆盖。内部采购申请不代表真实供应商订单。

## V2 教学资源、预约改期与分析

- GET /equipment：新增 category、bookable、student_only；学生只能查看 student_access=true 的设备，搜索覆盖名称/编号/分类。
- EquipmentInput：student_access（默认 true）、usage_notes（最多 2000 字）。停用按钮与编辑为 DISABLED 均校验尚未结束的有效预约，冲突返回 409 和中文原因。
- GET /catalog/metadata：已认证用户；开放资源、可预约数量、实验室和分类统计。
- GET /equipment/{id}/availability：本人/管理员得到可编辑预约的 id、version、purpose；其他人仅看到匿名占用时段。
- PATCH /reservations/{id}：Booking 字段加 expected_version；仅管理员或预约本人学生。设备不可变，仅未来 PENDING/APPROVED 预约可改；学生改期重回 PENDING。设备行锁协调停用与申请，预约行锁和版本防覆盖；PostgreSQL 排斥约束阻止重叠，409 后原预约保留。
- GET /analytics/overview?range=7d|30d|90d&lab_id=&include_test=false：仅 ADMIN。返回 summary/previous/deltas、每日预约、热力图、实验室对比、设备排行、健康/异常/维修趋势、遥测与估算能耗及统计口径。默认排除 E2E-/UI- 资产，所有图表来自持久数据。

Reservation 增加 version（默认 1）和 source（USER/DEMO）。迁移版本 004；catalog_seed 幂等添加教学设备和 DEMO 历史，不覆盖已有名称、状态或配置。

# REST API 规范

Base path：/api/v1。JSON 请求/响应；时间使用 ISO-8601 UTC；认证接口外使用 Bearer Token。分页默认 page=1、page_size=20，最大 100。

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

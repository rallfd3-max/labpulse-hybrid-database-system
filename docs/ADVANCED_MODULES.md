# LabPulse 高级运维与设备健康模块规范

本文件是两张新增参考图的正式功能规格。两张截图来自不同风格的工业管理产品，LabPulse 只借鉴信息架构和交互思路，不复制 MultiQoS、Cumulocity 等第三方品牌、商标或专有界面。新增页面使用 LabPulse 品牌，并采用深色工业运维主题；与原有浅色管理页面共用 API、权限、数据模型和全局导航。

## 为什么要独立成模块
维修工单列表不能替代维修团队运营中心；普通设备监控也不能替代设备健康诊断。必须新增两个独立页面，不能缩减成旧页面的几张小卡片。

## A. 智能维修运营中心
- 路由：`/maintenance-center`；参考：`docs/design/screens/maintenance-operations-center.svg`。
- Technician Activity Center：维修人员姓名/首字母头像、专业、ON_SITE/AVAILABLE/BUSY/OFF_SHIFT 状态、当前工单、响应时间、任务进度。状态由用户主动更新或由工单推导；禁止未经授权 GPS 追踪。
- Maintenance Productivity：平均首次响应时间、平均修复时长、完成工单数、紧急 SLA 达成率、返修率；支持 7/30/90 天筛选，统计来自持久化工单事件并说明口径。
- Live Work Order Flow：NEW、ASSIGNED、IN_PROGRESS、VERIFY、RESOLVED/CLOSED Kanban；拖动/操作调用服务端状态转换，带 expected_version，失败回滚 UI。
- Inventory & Spare Parts：SKU、名称、类别、可用/预留数量、最低库存、低库存提示；支持入库、领用、退回、盘点调整和工单用料。
- Order 按钮只创建内部采购申请，不声称已向外部供应商下单。
- 底部 KPI：活动工单、可用维修人员、维修中设备、紧急告警、平均响应、低库存备件数。
- 禁止展示未经真实训练和校准的 AI Accuracy 百分比。
- ADMIN 可管理团队、工单、备件、库存、采购审批；TECHNICIAN 可更新本人状态、处理分配给自己的工单和按权限领退料；STUDENT 不可访问。

## B. 智能设备资产健康分析
- 路由：`/equipment/:id/health`；参考：`docs/design/screens/asset-health-overview.svg`。
- Asset Profile：设备名称、资产编号、型号、序列号、实验室/位置、设备照片/中性占位图、状态；Overview、Service History、Metrics、Reports、Location、Smart Rules、Alarms 标签必须有真实行为。
- General Anomaly Index：0–100，越高越异常；与 Health Score（0–100，越高越健康）明确区分。
- Device Health & Severity：展示健康分、严重程度、更新时间、分项扣分和触发证据；硬阈值优先。
- Component Vibration：Motor Drive、Gearbox High-Speed Shaft、Gearbox Low-Speed Shaft，展示读数、单位、阈值、状态和趋势。Hz 与 mm/s 不可混淆。
- Ticketing Integration Alarms：严重程度、部件/传感器、观察值、阈值、时间、确认/解决状态、关联工单号。
- Alarm Trend：按时间统计 NORMAL/WARNING/CRITICAL 事件；显示聚合粒度和数据缺口。
- Sensor Trend：多传感器图表、单位、图例、时间范围、缩放和 tooltip；不同单位默认分轴或分图。
- Root Cause Analysis：可解释规则建议、证据、触发规则、建议检查步骤；必须标记“规则驱动辅助诊断，需维修人员确认”，不得声称是训练完成的 AI 模型或展示虚构置信度。
- Processing Status：遥测接收、信号标准化、异常评估、告警同步状态、最后处理时间、失败原因和重试。
- ADMIN/TECHNICIAN 可查看内部诊断；STUDENT 仅可查看授权的基础设备状态，不显示内部维修记录和根因。

## 异常指数口径
对每个传感器根据 direction、baseline、warning_threshold、critical_threshold 和 weight 计算归一化偏离度 d_i∈[0,1]：
- 高值异常：低于 warning 为 0；warning 到 critical 线性增长；达到/超过 critical 为 1。
- 低值异常按方向反向计算。
- anomaly_index = round(100 × Σ(weight_i × d_i) / Σ(weight_i))。
- 无有效传感器或总权重为 0 时返回“暂无足够数据”，不得伪造 0 分。
- 严重程度分段由配置决定；硬阈值 CRITICAL 直接触发严重告警。
- 这是可解释规则指数，不是机器学习模型输出。

## 数据库扩展
### PostgreSQL
- technician_profiles：user_id PK/FK、specialties JSONB、certifications JSONB、availability_status、shift_start/end、site_label。
- maintenance_ticket_events：ticket_id、actor_id、event_type、from_status、to_status、note、created_at；追加式审计。
- maintenance_tickets 增加 first_response_at、verify_at、sla_due_at、version；状态增加 VERIFY。
- spare_parts：sku UNIQUE、name、category、unit、minimum_stock、reorder_quantity、active。
- spare_part_stock：spare_part_id、location_code、quantity_on_hand、reserved_quantity；同备件/库位唯一且数量非负。
- spare_part_transactions：spare_part_id、ticket_id、actor_id、RECEIPT/ISSUE/RETURN/ADJUSTMENT、quantity、note、created_at；只追加。
- maintenance_ticket_parts：ticket_id、spare_part_id、quantity、unit_cost_snapshot、RESERVED/ISSUED/RETURNED。
- purchase_requests：spare_part_id、quantity、requested_by、approved_by、DRAFT/PENDING/APPROVED/ORDERED/RECEIVED/CANCELLED 和时间字段。
库存余额更新与流水插入必须同一事务；并发领料需行锁或原子条件更新，禁止负库存。

### MongoDB
- equipment_profiles 增加 components/sensors 配置：sensor_code、component、metric、unit、direction、baseline、warning_threshold、critical_threshold、weight、sample_rate。
- telemetry_events 增加 sensor_readings 数组：sensor_code、component、metric、value、unit、timestamp、quality。
- 新增 diagnostic_events：diagnostic_id、equipment_id、telemetry_window、anomaly_index、health_score、severity、findings、suggested_causes、rule_version、generated_at、review_status、reviewed_by。
- alert_events 增加 component、sensor_code、ticket_id、acknowledged_at、resolved_at、sync_status。

### Redis
- maintenance:operations:summary:{range}、maintenance:board、asset:{id}:health-snapshot、inventory:low-stock。
- 全部需 TTL、主动失效和事实库回源；Redis 不是库存或工单事实来源。

## API 增补
- GET /maintenance/operations/summary?range=7d|30d|90d
- GET /maintenance/technicians?availability=
- GET /maintenance/technicians/{id}/activity
- PATCH /maintenance/technicians/{id}/presence
- GET /maintenance/board
- POST /maintenance/tickets/{id}/transition（含 target_status、expected_version）
- GET/POST /inventory/parts；GET/PATCH /inventory/parts/{id}
- GET /inventory/low-stock；GET /inventory/transactions
- POST /inventory/transactions（RECEIPT/ISSUE/RETURN/ADJUSTMENT）
- POST /inventory/purchase-requests；GET /inventory/purchase-requests
- POST /inventory/purchase-requests/{id}/approve；POST /inventory/purchase-requests/{id}/receive
- GET /equipment/{id}/health-overview
- GET /equipment/{id}/diagnostics
- GET /equipment/{id}/sensor-trends?from=&to=&interval=
- GET /equipment/{id}/service-history；GET /equipment/{id}/alarms
- POST /diagnostics/{id}/review

所有接口需认证、RBAC、分页、参数校验、审计和统一错误响应。库存写操作防重；状态转换需 expected_version。

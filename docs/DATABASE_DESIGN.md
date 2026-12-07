# 混合数据库设计

## 1. 数据所有权
- PostgreSQL：业务事实来源。
- MongoDB：遥测、动态设备配置、异常事件事实来源。
- Redis：可重建缓存和实时索引，不是关键业务唯一副本。

## 2. PostgreSQL 核心表
### users
id UUID PK；username UNIQUE；email UNIQUE；password_hash；role（STUDENT/ADMIN/TECHNICIAN）；display_name；is_active；created_at；updated_at。

### laboratories
id UUID PK；name；building；room；description；opening_hours JSONB；is_active；timestamps。

### equipment
id UUID PK；lab_id FK；asset_code UNIQUE；name；category；manufacturer；model；status（AVAILABLE/IN_USE/MAINTENANCE/OFFLINE）；rated_power；health_score；threshold_config JSONB；timestamps。

### reservations
id UUID PK；equipment_id FK；user_id FK；start_at/end_at TIMESTAMPTZ；status（PENDING/APPROVED/REJECTED/CANCELLED/ACTIVE/COMPLETED）；idempotency_key；purpose；timestamps。
- CHECK(start_at < end_at)。
- 幂等键按用户/业务范围唯一。
- 时间区间使用半开区间 [start_at,end_at)。
- 优先启用 btree_gist 扩展，并对有效状态 PENDING、APPROVED、ACTIVE 建立部分 exclusion constraint：同一 equipment_id 的 tstzrange(start_at,end_at,'[)') 不得重叠。
- 若环境不支持该约束，必须实现经并发测试证明的等价数据库级方案；不能只靠前端校验或 Redis 锁。

### maintenance_tickets
id UUID PK；equipment_id FK；source_alert_id UNIQUE NULL；assignee_id FK users NULL；title；description；severity；status（OPEN/ASSIGNED/IN_PROGRESS/RESOLVED/CLOSED）；resolution；created_at；assigned_at；resolved_at；closed_at。

### outbox_events
id UUID PK；event_type；aggregate_type；aggregate_id；payload JSONB；status（PENDING/PROCESSING/DELIVERED/FAILED/DEAD_LETTER）；attempts；next_attempt_at；last_error；created_at；delivered_at。

可增加 audit_logs、idempotency_records。所有时间以 UTC 存储。

## 3. MongoDB 集合

### telemetry_events
{
  event_id: string,
  equipment_id: string,
  timestamp: ISODate,
  metrics: { temperature: number, power: number, vibration: number, runtime_hours: number },
  health_score: number,
  anomaly_level: NORMAL | WARNING | CRITICAL,
  rule_version: string,
  source: simulator | api,
  ingested_at: ISODate
}
索引：event_id 唯一；equipment_id + timestamp 降序；timestamp。

### equipment_profiles
按 equipment_id 唯一索引，保存设备特有传感器、量程、额定值、动态配置和阈值。

### alert_events
字段包括 alert_id、event_id、equipment_id、severity、status、rule_code、rule_version、metric_name、observed_value、threshold_value、reason、created_at、synced_ticket_id、sync_status。
索引：alert_id 唯一；equipment_id + created_at；status + severity + created_at。

## 4. Redis 数据结构

| Key | 类型 | 用途 | TTL/策略 |
|---|---|---|---|
| equipment:{id}:snapshot | HASH | 最新指标、状态、更新时间 | 60–120 秒 |
| dashboard:summary | STRING/JSON | KPI 汇总 | 30 秒 |
| dashboard:status-distribution | STRING/JSON | 状态分布 | 30 秒 |
| ranking:health | ZSET | equipment_id → health_score | 定时重建 |
| ranking:utilization | ZSET | equipment_id → utilization | 定时重建 |
| lock:reservation:{equipment_id}:{slot_hash} | STRING | 短期辅助锁 | 短 TTL、唯一 token |
| rate-limit:{identity}:{window} | STRING | 请求计数 | 窗口 TTL |

锁使用 SET NX EX 和唯一 token；释放时 Lua 比较 token 后删除。锁超时不能破坏预约正确性，数据库约束才是最终保障。

## 5. 健康评分
H = max(0, 100 - P_t - P_v - P_p)
P_t = max(0, T - 55) × 1.2
P_v = max(0, V - 2) × 5
P_p = max(0, W / W_max - 0.85) × 40

T 为温度℃，V 为振动 mm/s，W 为当前功耗，W_max 为额定功耗。分数限制 0–100。
等级：90–100 优秀；75–89 良好；60–74 注意；40–59 异常；0–39 危险。
硬阈值优先：例如 T > 80℃ 或 V > 8 mm/s 直接触发 CRITICAL。阈值按设备配置；默认值仅用于教学演示。保存规则版本、原始指标和触发原因。

## 6. 索引与性能
PostgreSQL 为 reservations(equipment_id,start_at,end_at,status)、equipment(lab_id,status)、maintenance_tickets(status,severity,created_at)、outbox_events(status,next_attempt_at) 建索引。MongoDB 遥测按设备和时间检索。Redis 排行榜使用 ZSET，避免每次请求扫描全表。

## 7. 一致性边界
预约由 PostgreSQL 单库事务保证；告警到工单由 Worker 幂等写入；Outbox 至少一次投递；Redis 缓存可丢失并重建。每个失败窗口都必须有日志、重试次数、最后错误和人工重放方式。

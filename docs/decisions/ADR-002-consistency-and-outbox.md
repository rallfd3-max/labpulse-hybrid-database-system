# ADR-002：跨数据库采用 Outbox + 幂等 Worker

- 状态：Accepted
- 决策：业务事务内写 Outbox；Worker 可靠投递并执行 MongoDB/Redis 侧后续动作。告警到工单使用 source_alert_id 唯一约束。

## 原因
不引入复杂分布式事务框架，同时可靠处理跨库事件并清楚解释最终一致性。

## 后果
系统存在短暂一致性窗口；必须监控待投递事件、失败次数、最后错误和死信。Worker 至少一次执行，消费者必须幂等。

import React, { useState, useMemo } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Avatar,
  Button,
  Card,
  Select,
  Space,
  Table,
  Progress,
  Tag,
  Tabs,
  Descriptions,
  Empty,
  Alert,
  Timeline,
} from "antd";
import { useAuth } from "./main";
import { api, patch, post, date, fmt } from "./api";
import {
  useResource,
  State,
  Heading,
  Metric,
  Status,
  Chart,
  ActionForm,
  Field,
  options,
  useAction,
} from "./components";

const states = [
  "NEW",
  "ASSIGNED",
  "IN_PROGRESS",
  "VERIFY",
  "RESOLVED",
  "CLOSED",
];
const partFields: Field[] = [
  { name: "sku", label: "SKU" },
  { name: "name", label: "备件名称" },
  { name: "category", label: "类别", initial: "General" },
  { name: "unit", label: "单位", initial: "pcs" },
  { name: "minimum_stock", label: "最低库存", type: "number", initial: 5 },
  { name: "reorder_quantity", label: "补货数量", type: "number", initial: 20 },
  {
    name: "active",
    label: "启用备件",
    type: "boolean",
    initial: true,
    required: false,
  },
];
export function MaintenanceCenter() {
  const { user } = useAuth();
  const [range, setRange] = useState("30d"),
    [partTab, setPartTab] = useState("parts");
  const people = useResource("/maintenance/technicians", 5000),
    summary = useResource(
      "/maintenance/operations/summary?range=" + range,
      5000,
    ),
    board = useResource("/maintenance/board", 5000),
    inventory = useResource("/inventory/parts"),
    purchases = useResource("/inventory/purchase-requests"),
    transactions = useResource("/inventory/transactions");
  const reload = () => {
    people.reload();
    summary.reload();
    board.reload();
    inventory.reload();
    purchases.reload();
    transactions.reload();
  };
  const action = useAction(reload);
  const transition = async (t: any, target: string, values: any = {}) => {
    await post(`/maintenance/tickets/${t.id}/transition`, {
      target_status: target,
      expected_version: t.version,
      ...values,
    });
    reload();
  };
  const assignFields: Field[] = [
    {
      name: "assignee_id",
      label: "维修人员",
      type: "select",
      options: people.data?.data.map((p: any) => ({
        label: p.display_name,
        value: p.user_id,
      })),
    },
    { name: "note", label: "指派说明", required: false },
  ];
  return (
    <>
      <Heading
        eyebrow="OPERATIONS / MAINTENANCE INTELLIGENCE"
        title="智能维修运营中心"
        description="团队活动、维修生产力与备件协同，连接完整运维闭环。"
        extra={
          <>
            <Tag color="green">事件驱动 · 实时刷新</Tag>
            <Button onClick={reload}>刷新工作空间</Button>
          </>
        }
      />
      <section className="section-head">
        <h2>
          Technician Activity Center <span>维修团队活动</span>
        </h2>
        <span className="muted">主动更新在岗状态 · 无位置追踪</span>
      </section>
      <State resource={people}>
        <div className="technicians">
          {!people.data?.data.length ? (
            <Empty />
          ) : (
            people.data?.data.map((p: any) => (
              <Card key={p.user_id} className="technician">
                <div className="person">
                  <Avatar
                    size={42}
                    style={{ background: "#204a50", color: "#76e4c5" }}
                  >
                    {p.display_name[0]}
                  </Avatar>
                  <div>
                    <b>{p.display_name}</b>
                    <p className="muted small">{p.specialties.join(" / ")}</p>
                  </div>
                </div>
                <div className="presence">
                  <Status value={p.availability_status} />
                  {(user.role === "ADMIN" || user.id === p.user_id) && (
                    <Select
                      size="small"
                      value={p.availability_status}
                      options={options([
                        "AVAILABLE",
                        "ON_SITE",
                        "BUSY",
                        "OFF_SHIFT",
                      ])}
                      onChange={(v) =>
                        action(() =>
                          patch(
                            `/maintenance/technicians/${p.user_id}/presence`,
                            { availability_status: v },
                          ),
                        )
                      }
                    />
                  )}
                </div>
                <div className="person-stats">
                  <div>
                    <small>当前任务</small>
                    <strong>{p.workload}</strong>
                  </div>
                  <div>
                    <small>平均首次响应</small>
                    <strong>
                      {fmt(p.response_minutes)} <em>min</em>
                    </strong>
                  </div>
                </div>
                {user.role === "ADMIN" && (
                  <ActionForm
                    title="编辑人员档案"
                    fields={[
                      { name: "specialties", label: "专业（逗号分隔）" },
                      {
                        name: "certifications",
                        label: "认证（逗号分隔）",
                        required: false,
                      },
                      { name: "site_label", label: "所属场所" },
                    ]}
                    initial={{
                      specialties: p.specialties.join(","),
                      certifications: p.certifications?.join(",") || "",
                      site_label: p.site_label,
                    }}
                    onSubmit={async (v) => {
                      await patch("/maintenance/technicians/" + p.user_id, {
                        specialties: v.specialties
                          .split(/[,，]/)
                          .map((x: string) => x.trim())
                          .filter(Boolean),
                        certifications: (v.certifications || "")
                          .split(/[,，]/)
                          .map((x: string) => x.trim())
                          .filter(Boolean),
                        site_label: v.site_label,
                      });
                      reload();
                    }}
                  />
                )}
                <Progress percent={p.progress} strokeColor="#27c99a" />
                <p className="muted small">
                  {p.tasks.length
                    ? p.tasks.map((t: any) => (
                        <Link key={t.id} to={"/maintenance/" + t.id}>
                          {t.title}　
                        </Link>
                      ))
                    : "当前无维修任务 · Ready for assignment"}
                </p>
              </Card>
            ))
          )}
        </div>
      </State>
      <State resource={summary}>
        {summary.data && (
          <>
            <Card
              className="productivity"
              title="Maintenance Productivity Analysis · 维修生产力"
              extra={
                <Select
                  value={range}
                  options={[
                    { label: "最近 7 天", value: "7d" },
                    { label: "最近 30 天", value: "30d" },
                    { label: "最近 90 天", value: "90d" },
                  ]}
                  onChange={setRange}
                />
              }
            >
              <div className="productivity-layout">
                <div className="productivity-stats">
                  <div>
                    <small>平均首次响应</small>
                    <strong>
                      {fmt(summary.data.mean_response_minutes)} <em>min</em>
                    </strong>
                  </div>
                  <div>
                    <small>平均维修时长</small>
                    <strong>
                      {fmt(summary.data.mean_repair_hours)} <em>h</em>
                    </strong>
                  </div>
                  <div>
                    <small>已完成维修</small>
                    <strong>{summary.data.completed}</strong>
                  </div>
                  <div>
                    <small>紧急 SLA 达成率</small>
                    <strong>
                      {fmt(summary.data.urgent_sla_rate)} <em>%</em>
                    </strong>
                  </div>
                  <div>
                    <small>返修率 · 验证退回 / 范围内工单</small>
                    <strong>
                      {fmt(summary.data.rework_rate)} <em>%</em>
                    </strong>
                  </div>
                </div>
                <Chart
                  title="维修完成趋势 · 按日"
                  rows={summary.data.trend}
                  series={[{ key: "completed", name: "已完成工单" }]}
                  dark
                  height={180}
                />
              </div>
              <p className="muted small">{summary.data.definition}</p>
            </Card>
          </>
        )}
      </State>
      <section className="section-head">
        <h2>
          Live Work Order Flow <span>工单实时看板</span>
        </h2>
        <span className="muted">支持拖动至下一状态 · 版本冲突会拒绝并提示</span>
      </section>
      <State resource={board}>
        <div className="kanban">
          {states.map((status, i) => (
            <div
              key={status}
              className={"lane lane-" + status}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                const t = board.data?.data.find(
                  (x: any) => x.id === e.dataTransfer.getData("ticket"),
                );
                if (!t) return;
                if (["ASSIGNED", "VERIFY"].includes(status)) {
                  action(async () => {
                    throw new Error("此状态需要指派或维修记录，请使用卡片操作");
                  });
                  return;
                }
                action(() => transition(t, status));
              }}
            >
              <div className="lane-title">
                <i />
                {status}
                <span>
                  {board.data?.data.filter((t: any) => t.status === status)
                    .length || 0}
                </span>
              </div>
              {board.data?.data
                .filter((t: any) => t.status === status)
                .map((t: any) => (
                  <article
                    className="work-card"
                    draggable
                    key={t.id}
                    onDragStart={(e) => e.dataTransfer.setData("ticket", t.id)}
                  >
                    <div className="work-card-top">
                      <small>WO-{t.id.slice(0, 8)}</small>
                      <Status value={t.severity} />
                    </div>
                    <Link to={"/maintenance/" + t.id}>
                      <h3>{t.title}</h3>
                    </Link>
                    <p className="muted small">
                      {t.description || "手动维修任务"}
                    </p>
                    <div className="muted small">
                      {date(t.created_at)} · v{t.version}
                    </div>
                    <div className="work-actions">
                      {status === "NEW" && user.role === "ADMIN" ? (
                        <ActionForm
                          title="指派任务"
                          fields={assignFields}
                          onSubmit={(v) => transition(t, "ASSIGNED", v)}
                        />
                      ) : status === "IN_PROGRESS" ? (
                        <ActionForm
                          title="提交维修验证"
                          fields={[
                            {
                              name: "note",
                              label: "维修结果与解决方案",
                              type: "textarea",
                            },
                            { name: "fault_cause", label: "故障原因" },
                          ]}
                          onSubmit={(v) => transition(t, "VERIFY", v)}
                        />
                      ) : (
                        status !== "CLOSED" &&
                        (user.role === "ADMIN" ||
                          !["VERIFY", "RESOLVED"].includes(status)) && (
                          <Button
                            size="small"
                            onClick={() =>
                              action(() => transition(t, states[i + 1]))
                            }
                          >
                            {status === "VERIFY"
                              ? "审核解决"
                              : status === "RESOLVED"
                                ? "审核关闭"
                                : "开始维修"}{" "}
                            →
                          </Button>
                        )
                      )}
                    </div>
                  </article>
                ))}
              {!board.data?.data.some((t: any) => t.status === status) && (
                <div className="lane-empty">暂无工单</div>
              )}
            </div>
          ))}
        </div>
      </State>
      <Card
        title="Inventory & Spare Parts · 备件与内部采购"
        extra={
          user.role === "ADMIN" && (
            <ActionForm
              title="新增备件"
              fields={partFields}
              onSubmit={async (v) => {
                await post("/inventory/parts", v);
                reload();
              }}
            />
          )
        }
      >
        <Tabs
          activeKey={partTab}
          onChange={setPartTab}
          items={[
            {
              key: "parts",
              label: "备件库存",
              children: (
                <State resource={inventory}>
                  <Table
                    rowKey="id"
                    scroll={{ x: 1000 }}
                    pagination={{ pageSize: 5 }}
                    dataSource={inventory.data?.data}
                    columns={[
                      {
                        title: "备件 / SKU",
                        render: (_: any, p: any) => (
                          <>
                            <b>{p.name}</b>
                            <div className="muted small">
                              {p.sku} · {p.category}
                            </div>
                          </>
                        ),
                      },
                      {
                        title: "可用 / 预留",
                        render: (_: any, p: any) => (
                          <span
                            className={
                              p.available < p.minimum_stock ? "warning" : ""
                            }
                          >
                            {p.available} / {p.reserved_quantity} {p.unit}
                          </span>
                        ),
                      },
                      { title: "最低库存", dataIndex: "minimum_stock" },
                      {
                        title: "库存状态",
                        render: (_: any, p: any) => (
                          <Tag
                            color={
                              p.available < p.minimum_stock ? "gold" : "green"
                            }
                          >
                            {p.available < p.minimum_stock ? "低库存" : "充足"}
                          </Tag>
                        ),
                      },
                      {
                        title: "操作",
                        render: (_: any, p: any) => (
                          <Space wrap>
                            {user.role === "ADMIN" && (
                              <>
                                <ActionForm
                                  title="编辑备件"
                                  label="编辑"
                                  fields={partFields}
                                  initial={p}
                                  onSubmit={async (v) => {
                                    await patch("/inventory/parts/" + p.id, v);
                                    reload();
                                  }}
                                />
                                <ActionForm
                                  title="入库 / 盘点"
                                  fields={[
                                    {
                                      name: "kind",
                                      label: "类型",
                                      type: "select",
                                      options: options([
                                        "RECEIPT",
                                        "ADJUSTMENT",
                                      ]),
                                      initial: "RECEIPT",
                                    },
                                    {
                                      name: "quantity",
                                      label: "数量（盘点为增减差额）",
                                      type: "number",
                                      initial: 1,
                                    },
                                    { name: "note", label: "原因" },
                                  ]}
                                  onSubmit={async (v) => {
                                    await post(
                                      "/inventory/transactions",
                                      { ...v, spare_part_id: p.id },
                                      true,
                                    );
                                    reload();
                                  }}
                                />
                              </>
                            )}
                            <ActionForm
                              title="领用 / 退回"
                              fields={[
                                {
                                  name: "ticket_id",
                                  label: "关联工单",
                                  type: "select",
                                  options: board.data?.data
                                    .filter(
                                      (t: any) =>
                                        !["CLOSED", "RESOLVED"].includes(
                                          t.status,
                                        ),
                                    )
                                    .map((t: any) => ({
                                      label: t.title,
                                      value: t.id,
                                    })),
                                },
                                {
                                  name: "kind",
                                  label: "类型",
                                  type: "select",
                                  options: options([
                                    "ISSUE",
                                    "RETURN",
                                    "RESERVE",
                                    "RELEASE",
                                  ]),
                                  initial: "ISSUE",
                                },
                                {
                                  name: "quantity",
                                  label: "数量",
                                  type: "number",
                                  initial: 1,
                                },
                                { name: "note", label: "用料说明" },
                              ]}
                              onSubmit={async (v) => {
                                await post(
                                  "/inventory/transactions",
                                  { ...v, spare_part_id: p.id },
                                  true,
                                );
                                reload();
                              }}
                            />
                            <ActionForm
                              title="内部采购申请"
                              fields={[
                                {
                                  name: "quantity",
                                  label: "申请数量",
                                  type: "number",
                                  initial: p.reorder_quantity,
                                },
                              ]}
                              onSubmit={async (v) => {
                                await post("/inventory/purchase-requests", {
                                  ...v,
                                  spare_part_id: p.id,
                                });
                                reload();
                              }}
                            />
                          </Space>
                        ),
                      },
                    ]}
                  />
                </State>
              ),
            },
            {
              key: "purchase",
              label: "内部采购申请（非供应商订单）",
              children: (
                <State resource={purchases}>
                  <Table
                    rowKey="id"
                    dataSource={purchases.data?.data}
                    columns={[
                      {
                        title: "备件",
                        dataIndex: "spare_part_id",
                        render: (id: string) =>
                          inventory.data?.data.find((p: any) => p.id === id)
                            ?.name || id,
                      },
                      { title: "数量", dataIndex: "quantity" },
                      {
                        title: "状态",
                        dataIndex: "status",
                        render: (s: string) => <Status value={s} />,
                      },
                      {
                        title: "操作",
                        render: (_: any, p: any) =>
                          user.role === "ADMIN" &&
                          p.status !== "RECEIVED" && (
                            <Button
                              onClick={() =>
                                action(() =>
                                  post(
                                    `/inventory/purchase-requests/${p.id}/${p.status === "PENDING" ? "approve" : "receive"}`,
                                  ),
                                )
                              }
                            >
                              {p.status === "PENDING" ? "审批" : "确认实际收货"}
                            </Button>
                          ),
                      },
                    ]}
                  />
                </State>
              ),
            },
            {
              key: "ledger",
              label: "追加式库存流水",
              children: (
                <State resource={transactions}>
                  <Table
                    rowKey="id"
                    dataSource={transactions.data?.data}
                    columns={[
                      { title: "时间", dataIndex: "created_at", render: date },
                      { title: "类型", dataIndex: "kind" },
                      { title: "数量", dataIndex: "quantity" },
                      { title: "说明", dataIndex: "note" },
                      {
                        title: "工单",
                        dataIndex: "ticket_id",
                        render: (id: string) =>
                          id ? (
                            <Link to={"/maintenance/" + id}>
                              {id.slice(0, 8)}
                            </Link>
                          ) : (
                            "—"
                          ),
                      },
                    ]}
                  />
                </State>
              ),
            },
          ]}
        />
      </Card>
      {summary.data && (
        <div className="metrics six">
          {[
            ["活动工单", "active_orders"],
            ["可用维修人员", "available_technicians"],
            ["维修中设备", "equipment_under_repair"],
            ["紧急告警", "critical_alerts"],
            ["平均响应 min", "mean_response_minutes"],
            ["低库存备件", "low_stock"],
          ].map(([label, key]) => (
            <Metric key={key} label={label} value={summary.data[key]} />
          ))}
        </div>
      )}
    </>
  );
}

export function AssetHealth() {
  const { id } = useParams(),
    { user } = useAuth();
  const [range, setRange] = useState("24"),
    [tab, setTab] = useState("overview");
  const from = useMemo(
    () => new Date(Date.now() - Number(range) * 3600000).toISOString(),
    [range],
  );
  const r = useResource(
      `/equipment/${id}/health-overview?from=${encodeURIComponent(from)}`,
      5000,
    ),
    alarms = useResource(`/equipment/${id}/alarms`, 5000),
    service = useResource(`/equipment/${id}/service-history`),
    history = useResource(
      `/equipment/${id}/sensor-trends?from=${encodeURIComponent(from)}&page_size=1000`,
      5000,
    );
  const action = useAction(() => {
    r.reload();
    alarms.reload();
    service.reload();
  });
  const data = r.data,
    eq = data?.equipment,
    last = data?.latest,
    diag = data?.diagnostic;
  const rows = [...(history.data?.data || [])].reverse();
  const alarmRows = Object.values(
    (data?.alarm_trend || []).reduce((acc: any, a: any) => {
      const key = a._id.hour;
      acc[key] ||= { timestamp: key };
      acc[key][a._id.severity] = a.count;
      return acc;
    }, {}),
  );
  const alarmTable = (
    <State resource={alarms}>
      <Table
        rowKey="alert_id"
        size="small"
        pagination={{ pageSize: 4 }}
        dataSource={alarms.data?.data}
        columns={[
          {
            title: "告警 / 证据",
            render: (_: any, a: any) => (
              <>
                <Status value={a.severity} />
                <b>
                  {a.component || "Device"} · {a.metric_name}
                </b>
                <p className="muted small">
                  {fmt(a.observed_value)} / 阈值 {fmt(a.threshold_value)}{" "}
                  {a.unit} · {date(a.created_at)}
                </p>
              </>
            ),
          },
          {
            title: "状态",
            dataIndex: "status",
            render: (s: string) => <Status value={s} />,
          },
          {
            title: "工单 / 操作",
            render: (_: any, a: any) => (
              <Space direction="vertical">
                {a.ticket_id ? (
                  <Link to={"/maintenance/" + a.ticket_id}>
                    WO-{a.ticket_id.slice(0, 8)} →
                  </Link>
                ) : (
                  <span>等待同步</span>
                )}
                {a.status === "OPEN" && (
                  <Button
                    size="small"
                    onClick={() =>
                      action(() =>
                        post(
                          `/alerts/${encodeURIComponent(a.alert_id)}/acknowledge`,
                        ),
                      )
                    }
                  >
                    确认告警
                  </Button>
                )}
              </Space>
            ),
          },
        ]}
      />
    </State>
  );
  const sensorCharts = (
    <State resource={history}>
      <div className="grid three">
        {[
          ["temperature", "温度", "℃"],
          ["power", "功耗", "W"],
          ["vibration", "设备振动", "mm/s"],
        ].map(([key, name, unit]) => (
          <Chart
            key={key}
            title={name + " · " + unit}
            rows={rows}
            series={[{ key, name }]}
            unit={unit}
            dark
          />
        ))}
      </div>
    </State>
  );
  const component = (code: string) => {
    const config = data?.profile?.sensors?.find(
        (s: any) => s.sensor_code === code,
      ),
      reading = last?.sensor_readings?.find((s: any) => s.sensor_code === code);
    return (
      <Card
        key={code}
        title={config?.component || code}
        className="component-vibration"
      >
        <div className="sensor-value">
          {fmt(reading?.value)} <small>{reading?.unit || config?.unit}</small>
        </div>
        <p className="muted small">
          正常范围 {config?.direction === "low" ? "≥" : "≤"}{" "}
          {config?.warning_threshold} · 严重阈值 {config?.critical_threshold}{" "}
          {config?.unit}
        </p>
        <Status
          value={
            !reading
              ? "NO_DATA"
              : (
                    config?.direction === "low"
                      ? reading.value <= config.critical_threshold
                      : reading.value >= config?.critical_threshold
                  )
                ? "CRITICAL"
                : (
                      config?.direction === "low"
                        ? reading.value <= config.warning_threshold
                        : reading.value >= config?.warning_threshold
                    )
                  ? "WARNING"
                  : "NORMAL"
          }
        />
        <Chart
          title="部件振动趋势"
          dark
          unit={reading?.unit || config?.unit}
          height={130}
          rows={rows.map((row) => ({
            ...row,
            value: row.sensor_readings?.find(
              (s: any) =>
                s.sensor_code === code &&
                s.unit === (reading?.unit || config?.unit),
            )?.value,
          }))}
          series={[{ key: "value", name: config?.component || code }]}
        />
      </Card>
    );
  };
  return (
    <>
      <Heading
        eyebrow="ASSET INTELLIGENCE / CONDITION DIAGNOSTICS"
        title={eq ? eq.name + " · 资产健康分析" : "资产健康分析"}
        description="可解释规则分析 · 教学模拟数据 SIMULATED · 需维修人员确认"
        extra={
          <Space>
            <Select
              value={range}
              onChange={setRange}
              options={[
                { label: "最近 1 小时", value: "1" },
                { label: "最近 24 小时", value: "24" },
                { label: "最近 7 天", value: "168" },
              ]}
            />
            {user.role === "ADMIN" && (
              <Select
                placeholder="模拟器模式"
                style={{ width: 140 }}
                options={[
                  { label: "正常模拟", value: "normal" },
                  { label: "异常模拟", value: "anomaly" },
                ]}
                onChange={(v) =>
                  action(() => post(`/admin/simulator/${id}/${v}`))
                }
              />
            )}
          </Space>
        }
      />
      <State resource={r}>
        {data && (
          <>
            <div className="asset-navigation">
              <b>ASSET OVERVIEW / {eq.asset_code}</b>
              <Tabs
                activeKey={tab}
                onChange={setTab}
                items={[
                  "overview",
                  "history",
                  "metrics",
                  "reports",
                  "location",
                  "rules",
                  "alarms",
                ].map((key, i) => ({
                  key,
                  label: [
                    "Overview",
                    "Service History",
                    "Metrics",
                    "Reports",
                    "Location",
                    "Smart Rules",
                    "Alarms",
                  ][i],
                }))}
              />
            </div>
            {tab === "overview" && (
              <>
                <div className="asset-top">
                  <Card title="ASSET PROFILE">
                    <div className="asset-placeholder">
                      <span>◈</span>
                      <small>设备中性示意</small>
                    </div>
                    <b>{eq.name}</b>
                    <p className="muted small">
                      {eq.asset_code} · {eq.model}
                      <br />
                      序列号：{eq.serial_number || "未登记"}
                      <br />
                      {data.lab.name} / {data.lab.room}
                    </p>
                    <Status value={eq.status} />
                  </Card>
                  <Card title="GENERAL ANOMALY INDEX">
                    <div className="gauge amber">
                      <Progress
                        type="dashboard"
                        percent={last?.anomaly_index ?? 0}
                        format={() =>
                          last?.anomaly_index == null
                            ? "暂无数据"
                            : String(last.anomaly_index)
                        }
                        strokeColor="#e6b65d"
                        trailColor="#26354b"
                      />
                    </div>
                    <p className="muted small">0–100 · 越高表示异常越严重</p>
                  </Card>
                  <Card title="DEVICE HEALTH">
                    <div className="gauge">
                      <Progress
                        type="dashboard"
                        percent={last?.health_score ?? 0}
                        format={() => fmt(last?.health_score)}
                        strokeColor="#27c99a"
                        trailColor="#26354b"
                      />
                    </div>
                    <Status value={last?.severity} />
                    <p className="muted small">
                      高分更健康 · {date(last?.timestamp)}
                    </p>
                  </Card>
                  {component("motor")}
                </div>
                <div className="health-mid">
                  <Card title="TICKETING INTEGRATION · 告警联动">
                    {alarmTable}
                  </Card>
                  <Chart
                    title="ALARM TREND · 按小时 / 所选时间范围"
                    rows={alarmRows}
                    series={["NORMAL", "WARNING", "CRITICAL"].map((key) => ({
                      key,
                      name: key,
                    }))}
                    dark
                  />
                  <Chart
                    title="SENSOR TREND · HEALTH SCORE"
                    rows={rows}
                    series={[
                      { key: "health_score", name: "健康分" },
                      { key: "anomaly_index", name: "异常指数" },
                    ]}
                    unit="0–100"
                    dark
                  />
                </div>
                <div className="health-bottom">
                  <div>
                    {component("gear_high")}
                    {component("gear_low")}
                  </div>
                  <Card title="ROOT CAUSE ANALYSIS · 根因辅助分析">
                    <Alert
                      type="warning"
                      message="规则驱动辅助诊断，需维修人员确认"
                      showIcon
                    />
                    {!diag?.suggested_causes?.length ? (
                      <Empty description="当前没有触发异常规则；持续观察新遥测" />
                    ) : (
                      diag.suggested_causes.map((c: any, i: number) => (
                        <div className="finding" key={i}>
                          <h3>{c.possible_cause}</h3>
                          <p>
                            证据：{c.evidence.sensor_code} ={" "}
                            {c.evidence.observed_value} {c.evidence.unit}；阈值{" "}
                            {c.evidence.threshold_value}
                          </p>
                          {c.historical_context && (
                            <p>
                              历史告警{" "}
                              {c.historical_context.historical_alert_count} 条 ·
                              上一窗口温度变化{" "}
                              {fmt(c.historical_context.temperature_change)} ℃ ·
                              振动变化{" "}
                              {fmt(c.historical_context.vibration_change)} mm/s
                              · 处理前状态{" "}
                              {c.historical_context.equipment_status_before}
                            </p>
                          )}
                          <ol>
                            {c.steps.map((s: string) => (
                              <li key={s}>{s}</li>
                            ))}
                          </ol>
                        </div>
                      ))
                    )}
                    <p className="muted small">
                      规则版本 {diag?.rule_version || "—"} ·{" "}
                      <Status value={diag?.review_status} />
                    </p>
                    {diag && (
                      <ActionForm
                        title="提交诊断复核"
                        fields={[
                          { name: "display_name", label: "维修人员复核意见" },
                        ]}
                        onSubmit={async (v) => {
                          await post(
                            `/diagnostics/${encodeURIComponent(diag.diagnostic_id)}/review`,
                            v,
                          );
                          r.reload();
                        }}
                      />
                    )}
                  </Card>
                  <Card title="PROCESSING STATUS">
                    <Timeline
                      items={[
                        "遥测接收",
                        "数据标准化",
                        "异常评估",
                        "告警同步",
                      ].map((label, i) => ({
                        color: !last
                          ? "gray"
                          : i === 3 &&
                              data.processing.some(
                                (e: any) => e.status !== "DELIVERED",
                              )
                            ? "orange"
                            : "green",
                        children: (
                          <>
                            <b>{label}</b>
                            <p className="muted small">
                              {!last
                                ? "等待数据"
                                : i === 3
                                  ? "由 Outbox 投递状态确认"
                                  : "最近完成于 " + date(last.ingested_at)}
                            </p>
                          </>
                        ),
                      }))}
                    />
                    {data.processing.slice(0, 5).map((e: any) => (
                      <div className="processing-event" key={e.id}>
                        <Status value={e.status} />
                        <small>重试 {e.attempts} 次</small>
                        <p className="muted small">
                          {date(e.delivered_at || e.next_attempt_at)}
                        </p>
                        {e.last_error && (
                          <Alert type="error" message={e.last_error} />
                        )}
                      </div>
                    ))}
                    <p className="muted small">
                      维修关闭后须新遥测验证，历史异常不被擦除。
                    </p>
                  </Card>
                </div>
                {sensorCharts}
              </>
            )}
            {tab === "history" && (
              <Card title="维修服务历史">
                <State resource={service}>
                  <Table
                    rowKey="id"
                    dataSource={service.data?.data}
                    columns={[
                      {
                        title: "工单",
                        dataIndex: "title",
                        render: (s: string, t: any) => (
                          <Link to={"/maintenance/" + t.id}>{s}</Link>
                        ),
                      },
                      {
                        title: "状态",
                        dataIndex: "status",
                        render: (s: string) => <Status value={s} />,
                      },
                      { title: "故障原因", dataIndex: "fault_cause" },
                      { title: "解决方案", dataIndex: "resolution" },
                      {
                        title: "关闭时间",
                        dataIndex: "closed_at",
                        render: date,
                      },
                    ]}
                  />
                </State>
              </Card>
            )}
            {tab === "metrics" && sensorCharts}
            {tab === "reports" && (
              <Card title="规则诊断报告">
                <Descriptions
                  column={1}
                  items={[
                    {
                      key: "version",
                      label: "规则版本",
                      children: diag?.rule_version || "暂无诊断",
                    },
                    {
                      key: "score",
                      label: "健康分 / 异常指数",
                      children: `${fmt(diag?.health_score)} / ${fmt(diag?.anomaly_index)}`,
                    },
                    {
                      key: "penalties",
                      label: "扣分原因",
                      children: Object.entries(diag?.penalties || {}).map(
                        ([k, v]) => (
                          <p key={k}>
                            {k}: {fmt(v)}
                          </p>
                        ),
                      ),
                    },
                    {
                      key: "evidence",
                      label: "触发证据",
                      children: JSON.stringify(diag?.findings || []),
                    },
                    {
                      key: "review",
                      label: "人工复核",
                      children: diag?.review_status,
                    },
                  ]}
                />
              </Card>
            )}
            {tab === "location" && (
              <Card title="设备位置">
                <Descriptions
                  items={[
                    { key: "lab", label: "实验室", children: data.lab.name },
                    {
                      key: "building",
                      label: "楼栋",
                      children: data.lab.building,
                    },
                    { key: "room", label: "房间", children: data.lab.room },
                  ]}
                />
              </Card>
            )}
            {tab === "rules" && (
              <Card title="传感器阈值与规则">
                <p className="muted">
                  修改规则以 JSON 配置保存，需管理员权限；规则不是训练模型。
                </p>
                <Table
                  rowKey="sensor_code"
                  dataSource={data.profile.sensors}
                  columns={[
                    "sensor_code",
                    "component",
                    "unit",
                    "baseline",
                    "warning_threshold",
                    "critical_threshold",
                    "weight",
                    "direction",
                  ].map((k) => ({ title: k, dataIndex: k }))}
                />
                {user.role === "ADMIN" && (
                  <ActionForm
                    title="配置规则"
                    fields={[
                      {
                        name: "config",
                        label:
                          "规则 JSON（sensors、temperature_critical、vibration_critical）",
                        type: "textarea",
                        initial: JSON.stringify(
                          {
                            sensors: data.profile.sensors,
                            temperature_critical: 80,
                            vibration_critical: 8,
                          },
                          null,
                          2,
                        ),
                      },
                    ]}
                    onSubmit={async (v) => {
                      await api(`/equipment/${id}/rules`, {
                        method: "PUT",
                        body: JSON.stringify(JSON.parse(v.config)),
                      });
                      r.reload();
                    }}
                  />
                )}
              </Card>
            )}
            {tab === "alarms" && <Card title="全部关联告警">{alarmTable}</Card>}
          </>
        )}
      </State>
    </>
  );
}

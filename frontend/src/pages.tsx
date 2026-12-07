import React, { useState, useMemo } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Alert,
  Button,
  Card,
  Table,
  Input,
  Select,
  Space,
  Popconfirm,
  Calendar,
  Tag,
  Descriptions,
  Progress,
  DatePicker,
  Timeline,
  Tabs,
  Empty,
} from "antd";
import dayjs from "dayjs";
import ReactECharts from "echarts-for-react";
import { api, post, patch, date, fmt } from "./api";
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
import { useAuth } from "./main";

const statusCol = {
  title: "状态",
  dataIndex: "status",
  render: (s: string) => <Status value={s} />,
};
const timeCol = { title: "创建时间", dataIndex: "created_at", render: date };
const labFields: Field[] = [
  { name: "name", label: "实验室名称" },
  { name: "building", label: "楼栋" },
  { name: "room", label: "房间" },
  { name: "description", label: "说明", required: false },
  {
    name: "is_active",
    label: "启用实验室",
    type: "boolean",
    initial: true,
    required: false,
  },
];
const userFields: Field[] = [
  { name: "username", label: "用户名" },
  { name: "email", label: "邮箱" },
  { name: "display_name", label: "显示名称" },
  { name: "password", label: "密码（至少 10 位）", type: "password" },
  {
    name: "role",
    label: "角色",
    type: "select",
    initial: "STUDENT",
    options: options(["STUDENT", "TECHNICIAN", "ADMIN"]),
  },
];
export function Dashboard({ analytics = false }: { analytics?: boolean }) {
  const [range, setRange] = useState("24h");
  const trends = useResource(
    "/dashboard/telemetry-trends?range=" + range,
    15000,
  );
  const r = useResource("/dashboard/summary", 15000),
    devices = useResource("/equipment?page_size=10");
  return (
    <>
      <Heading
        title={analytics ? "数据分析" : "运营总览"}
        description="让设备状态、实验室资源与维修进展一目了然。"
        extra={
          <Button
            onClick={() => {
              r.reload();
              devices.reload();
            }}
          >
            刷新数据
          </Button>
        }
      />
      <State resource={r}>
        {r.data && (
          <>
            <div className="metrics four">
              <Metric
                label="设备资产总数"
                value={r.data.total_equipment}
                note="PostgreSQL · 设备档案"
              />
              <Metric
                label="运行中的设备"
                value={r.data.in_use}
                note="当前业务状态"
              />
              <Metric
                label="开放告警"
                value={r.data.open_alerts}
                note="MongoDB · 活动异常"
              />
              <Metric
                label="待审批预约"
                value={r.data.pending_reservations}
                note={`仪表盘缓存 ${r.data.cache}`}
              />
            </div>
            <Space style={{ marginBottom: 16 }}>
              <span>遥测统计范围</span>
              <Select
                value={range}
                onChange={setRange}
                options={[
                  { label: "24 小时", value: "24h" },
                  { label: "7 天", value: "7d" },
                  { label: "30 天", value: "30d" },
                ]}
              />
            </Space>
            <State resource={trends}>
              <Chart
                title="设备温度趋势 · 小时均值 · SIMULATED"
                rows={trends.data?.data || []}
                series={[{ key: "temperature", name: "温度均值" }]}
                unit="℃"
              />
            </State>
            <div className="grid two">
              <Card title="设备状态分布">
                <ReactECharts
                  option={{
                    tooltip: { trigger: "item" },
                    legend: { bottom: 0 },
                    color: ["#3976e8", "#27c99a", "#e6b65d", "#ed6c7b"],
                    series: [
                      {
                        type: "pie",
                        radius: ["48%", "72%"],
                        label: { formatter: "{b}: {c}" },
                        data: r.data.distribution,
                      },
                    ],
                  }}
                  style={{ height: 270 }}
                />
              </Card>
              <Card title="设备健康排行 · 高分更健康">
                {r.data.health_ranking.length ? (
                  r.data.health_ranking.map((e: any) => (
                    <div className="rank" key={e.id}>
                      <Link to={`/equipment/${e.id}`}>{e.name}</Link>
                      <Progress percent={e.health_score} size="small" />
                    </div>
                  ))
                ) : (
                  <Empty description="暂无评分" />
                )}
              </Card>
            </div>
            {analytics && (
              <Card title="预约利用率排行 · 已批准/进行中/已完成的累计预约时长">
                <Table
                  rowKey="id"
                  dataSource={r.data.utilization_ranking}
                  columns={[
                    { title: "设备", dataIndex: "name" },
                    { title: "累计预约小时", dataIndex: "reserved_hours" },
                  ]}
                  pagination={false}
                />
              </Card>
            )}
            <Card
              title="设备动态"
              extra={<Link to="/equipment">全部资产 →</Link>}
            >
              <State resource={devices}>
                <Table
                  rowKey="id"
                  dataSource={devices.data?.data}
                  pagination={false}
                  columns={[
                    { title: "资产编号", dataIndex: "asset_code" },
                    {
                      title: "设备名称",
                      dataIndex: "name",
                      render: (n: string, e: any) => (
                        <Link to={`/equipment/${e.id}`}>{n}</Link>
                      ),
                    },
                    statusCol,
                    { title: "健康分", dataIndex: "health_score", render: fmt },
                    {
                      title: "最近遥测",
                      dataIndex: "last_telemetry_at",
                      render: date,
                    },
                  ]}
                />
              </State>
            </Card>
          </>
        )}
      </State>
    </>
  );
}
export function EquipmentPage() {
  const { user } = useAuth();
  const [q, setQ] = useState(""),
    [status, setStatus] = useState(""),
    [lab, setLab] = useState(""),
    [page, setPage] = useState(1),
    [minHealth, setMinHealth] = useState("");
  const r = useResource(
      `/equipment?q=${encodeURIComponent(q)}&page=${page}&page_size=10${status ? "&status=" + status : ""}${lab ? "&lab_id=" + lab : ""}${minHealth ? "&min_health=" + minHealth : ""}`,
    ),
    labs = useResource("/labs");
  const action = useAction(r.reload);
  const fields: Field[] = [
    { name: "asset_code", label: "资产编号" },
    { name: "name", label: "设备名称" },
    {
      name: "lab_id",
      label: "实验室",
      type: "select",
      options: labs.data?.data.map((l: any) => ({
        label: l.name,
        value: l.id,
      })),
    },
    { name: "category", label: "分类", initial: "Industrial" },
    { name: "manufacturer", label: "制造商", required: false },
    { name: "model", label: "型号", required: false },
    { name: "serial_number", label: "序列号", required: false },
    { name: "rated_power", label: "额定功率 W", type: "number", initial: 1000 },
    {
      name: "status",
      label: "状态",
      type: "select",
      initial: "AVAILABLE",
      options: options([
        "AVAILABLE",
        "IN_USE",
        "MAINTENANCE",
        "OFFLINE",
        "DISABLED",
      ]),
    },
  ];
  return (
    <>
      <Heading
        title="设备资产"
        description="管理设备全生命周期，连接每一份资产与运行数据。"
        extra={
          user.role === "ADMIN" && (
            <ActionForm
              title="新增设备"
              fields={fields}
              onSubmit={async (v) => {
                await post("/equipment", v);
                r.reload();
              }}
            />
          )
        }
      />
      <Card>
        <div className="filters">
          <Input.Search
            aria-label="搜索设备"
            placeholder="搜索设备名称 / 资产编号"
            allowClear
            onSearch={(v) => {
              setQ(v);
              setPage(1);
            }}
          />
          <Select
            placeholder="全部状态"
            allowClear
            options={options([
              "AVAILABLE",
              "IN_USE",
              "MAINTENANCE",
              "OFFLINE",
              "DISABLED",
            ])}
            onChange={(v) => {
              setStatus(v || "");
              setPage(1);
            }}
          />
          <Select
            placeholder="全部实验室"
            allowClear
            options={labs.data?.data.map((l: any) => ({
              label: l.name,
              value: l.id,
            }))}
            onChange={(v) => {
              setLab(v || "");
              setPage(1);
            }}
          />
          <Select
            placeholder="健康分筛选"
            allowClear
            options={[
              { label: "≥ 60", value: "60" },
              { label: "≥ 90", value: "90" },
            ]}
            onChange={(v) => {
              setMinHealth(v || "");
              setPage(1);
            }}
          />
        </div>
        <State resource={r}>
          <Table
            rowKey="id"
            scroll={{ x: 900 }}
            dataSource={r.data?.data}
            pagination={{
              current: page,
              pageSize: 10,
              total: r.data?.pagination.total,
              onChange: setPage,
            }}
            columns={[
              { title: "资产编号", dataIndex: "asset_code" },
              {
                title: "设备",
                dataIndex: "name",
                render: (n: string, e: any) => (
                  <Link to={`/equipment/${e.id}`}>
                    {n}
                    <div className="muted small">
                      {e.manufacturer} · {e.model}
                    </div>
                  </Link>
                ),
              },
              {
                title: "实验室",
                dataIndex: "lab_id",
                render: (id: string) =>
                  labs.data?.data.find((l: any) => l.id === id)?.name || id,
              },
              statusCol,
              {
                title: "健康分",
                dataIndex: "health_score",
                render: (n: number) => <span className="score">{fmt(n)}</span>,
              },
              {
                title: "操作",
                render: (_: any, e: any) => (
                  <Space wrap>
                    {user.role !== "STUDENT" && (
                      <Link to={`/equipment/${e.id}/health`}>健康分析</Link>
                    )}
                    {user.role === "ADMIN" && (
                      <>
                        <ActionForm
                          title="编辑设备"
                          label="编辑"
                          fields={fields}
                          initial={e}
                          onSubmit={async (v) => {
                            await patch("/equipment/" + e.id, v);
                            r.reload();
                          }}
                        />
                        <Popconfirm
                          title="确认停用设备？"
                          onConfirm={() =>
                            action(() =>
                              api("/equipment/" + e.id, { method: "DELETE" }),
                            )
                          }
                        >
                          <Button danger>停用</Button>
                        </Popconfirm>
                      </>
                    )}
                  </Space>
                ),
              },
            ]}
          />
        </State>
      </Card>
    </>
  );
}
export function EquipmentDetail({
  monitoring = false,
}: {
  monitoring?: boolean;
}) {
  const params = useParams(),
    id = params.id || params.equipmentId;
  const [hours, setHours] = useState("24");
  const from = useMemo(
    () => new Date(Date.now() - Number(hours) * 3600000).toISOString(),
    [hours],
  );
  const r = useResource("/equipment/" + id, 5000),
    last = useResource(`/equipment/${id}/telemetry/latest`, 5000),
    history = useResource(
      `/equipment/${id}/telemetry/history?from=${encodeURIComponent(from)}&page_size=1000`,
      5000,
    );
  const { user } = useAuth();
  const rows = [...(history.data?.data || [])].reverse();
  return (
    <>
      <Heading
        title={r.data?.name || "设备详情"}
        description="SIMULATED · 教学遥测，每 5 秒刷新"
        extra={
          user.role !== "STUDENT" && (
            <Link to={`/equipment/${id}/health`}>
              <Button type="primary">资产健康分析 →</Button>
            </Link>
          )
        }
      />
      <State resource={r}>
        {r.data && (
          <>
            <Card title="资产档案">
              <Descriptions
                items={[
                  "asset_code",
                  "model",
                  "manufacturer",
                  "rated_power",
                  "status",
                  "health_score",
                ].map((key) => ({
                  key,
                  label: (
                    {
                      asset_code: "资产编号",
                      model: "型号",
                      manufacturer: "制造商",
                      rated_power: "额定功率 W",
                      status: "状态",
                      health_score: "健康分",
                    } as any
                  )[key],
                  children: fmt(r.data[key]),
                }))}
              />
              <p className="muted">
                {r.data.lab.name} · {r.data.lab.building} / {r.data.lab.room}
              </p>
              {user.role !== "TECHNICIAN" && (
                <Link to="/reservations">预约此设备 →</Link>
              )}
            </Card>
            <State resource={last}>
              <div className="metrics four">
                <Metric
                  label="温度"
                  value={last.data?.temperature}
                  suffix="℃"
                />
                <Metric label="功耗" value={last.data?.power} suffix="W" />
                <Metric
                  label="振动"
                  value={last.data?.vibration}
                  suffix="mm/s"
                />
                <Metric
                  label="累计运行"
                  value={last.data?.runtime_hours}
                  suffix="h"
                />
              </div>
            </State>
            <Select
              aria-label="历史时间范围"
              value={hours}
              onChange={setHours}
              options={[
                { label: "1 小时", value: "1" },
                { label: "24 小时", value: "24" },
                { label: "7 天", value: "168" },
              ]}
            />
            <State resource={history}>
              <div className="grid three">
                {[
                  ["temperature", "温度", "℃"],
                  ["power", "功耗", "W"],
                  ["vibration", "振动", "mm/s"],
                ].map(([key, title, unit]) => (
                  <Chart
                    key={key}
                    title={title + "趋势"}
                    rows={rows}
                    series={[{ key, name: title }]}
                    unit={unit}
                  />
                ))}
              </div>
            </State>
          </>
        )}
      </State>
    </>
  );
}
export function Reservations() {
  const { user } = useAuth();
  const [eq, setEq] = useState(""),
    [month, setMonth] = useState(dayjs()),
    [view, setView] = useState("week"),
    [page, setPage] = useState(1);
  const devices = useResource("/equipment?page_size=100");
  const r = useResource("/reservations?page=" + page),
    availability = useResource(
      `/equipment/${eq || "none"}/availability?from=${encodeURIComponent(month.startOf(view === "week" ? "week" : "month").toISOString())}&to=${encodeURIComponent(month.endOf(view === "week" ? "week" : "month").toISOString())}`,
    );
  const action = useAction(() => {
    r.reload();
    availability.reload();
  });
  const fields: Field[] = [
    {
      name: "equipment_id",
      label: "设备",
      type: "select",
      options: devices.data?.data.map((e: any) => ({
        label: e.name + " · " + e.asset_code,
        value: e.id,
      })),
    },
    { name: "start_at", label: "开始时间", type: "datetime-local" },
    { name: "end_at", label: "结束时间", type: "datetime-local" },
    { name: "purpose", label: "使用目的", type: "textarea" },
  ];
  return (
    <>
      <Heading
        title="设备预约"
        description="半开区间预约 · 数据库约束保障冲突控制 · 实验室默认开放 08:00–22:00"
        extra={
          <ActionForm
            title="申请预约"
            fields={fields}
            initial={{ equipment_id: eq || undefined }}
            onSubmit={async (v) => {
              await post(
                "/reservations",
                {
                  ...v,
                  start_at: new Date(v.start_at).toISOString(),
                  end_at: new Date(v.end_at).toISOString(),
                },
                true,
              );
              r.reload();
              availability.reload();
            }}
          />
        }
      />
      <Card
        title="设备占用日历"
        extra={
          <Select
            style={{ width: 240 }}
            placeholder="选择设备查看可用时段"
            options={devices.data?.data.map((e: any) => ({
              label: e.name,
              value: e.id,
            }))}
            onChange={setEq}
          />
        }
      >
        {!eq ? (
          <Empty description="选择设备查看占用；空白时段可申请" />
        ) : (
          <State resource={availability}>
            <Space style={{ marginBottom: 20 }}>
              <Button
                onClick={() =>
                  setMonth(
                    month.subtract(1, view === "week" ? "week" : "month"),
                  )
                }
              >
                上一{view === "week" ? "周" : "月"}
              </Button>
              <DatePicker
                value={month}
                onChange={(v) => {
                  if (v) setMonth(v);
                }}
              />
              <Button
                onClick={() =>
                  setMonth(month.add(1, view === "week" ? "week" : "month"))
                }
              >
                下一{view === "week" ? "周" : "月"}
              </Button>
              <Select
                value={view}
                onChange={setView}
                options={[
                  { label: "周视图", value: "week" },
                  { label: "月视图", value: "month" },
                ]}
              />
            </Space>
            {view === "week" ? (
              <div className="week-calendar">
                {Array.from({ length: 7 }, (_, i) =>
                  month.startOf("week").add(i, "day"),
                ).map((d) => (
                  <div className="week-day" key={d.toISOString()}>
                    <b>{d.format("MM-DD ddd")}</b>
                    {availability.data?.occupied
                      .filter((x: any) => dayjs(x.start_at).isSame(d, "day"))
                      .map((x: any) => (
                        <div className="booking-slot" key={x.start_at}>
                          {dayjs(x.start_at).format("HH:mm")}–
                          {dayjs(x.end_at).format("HH:mm")}
                          <Status value={x.status} />
                        </div>
                      ))}
                    {!availability.data?.occupied.some((x: any) =>
                      dayjs(x.start_at).isSame(d, "day"),
                    ) && <p className="muted small">暂无占用 · 可申请</p>}
                  </div>
                ))}
              </div>
            ) : (
              <Calendar
                value={month}
                onChange={setMonth}
                cellRender={(d, info) =>
                  info.type === "date" ? (
                    <div>
                      {availability.data?.occupied
                        .filter((x: any) => dayjs(x.start_at).isSame(d, "day"))
                        .map((x: any) => (
                          <Tag key={x.start_at} color="blue">
                            {dayjs(x.start_at).format("HH:mm")}–
                            {dayjs(x.end_at).format("HH:mm")} 占用
                          </Tag>
                        ))}
                    </div>
                  ) : null
                }
              />
            )}
          </State>
        )}
      </Card>
      <Card title={user.role === "ADMIN" ? "全部预约申请" : "我的预约"}>
        <State resource={r}>
          <Table
            rowKey="id"
            dataSource={r.data?.data}
            pagination={{
              current: page,
              total: r.data?.pagination.total,
              onChange: setPage,
              pageSize: 20,
            }}
            columns={[
              {
                title: "设备",
                dataIndex: "equipment_id",
                render: (id: string) =>
                  devices.data?.data.find((e: any) => e.id === id)?.name || id,
              },
              { title: "开始", dataIndex: "start_at", render: date },
              { title: "结束", dataIndex: "end_at", render: date },
              { title: "目的", dataIndex: "purpose" },
              statusCol,
              {
                title: "操作",
                render: (_: any, x: any) => (
                  <Space>
                    {user.role === "ADMIN" &&
                      x.status === "PENDING" &&
                      ["approve", "reject"].map((a) => (
                        <Button
                          key={a}
                          onClick={() =>
                            action(() => post(`/reservations/${x.id}/${a}`))
                          }
                        >
                          {a === "approve" ? "批准" : "拒绝"}
                        </Button>
                      ))}
                    {["PENDING", "APPROVED"].includes(x.status) && (
                      <Button
                        onClick={() =>
                          action(() => post(`/reservations/${x.id}/cancel`))
                        }
                      >
                        取消
                      </Button>
                    )}
                  </Space>
                ),
              },
            ]}
          />
        </State>
      </Card>
    </>
  );
}
export function Alerts() {
  const [severity, setSeverity] = useState(""),
    [status, setStatus] = useState(""),
    [equipment, setEquipment] = useState(""),
    [times, setTimes] = useState<string[]>([]),
    [page, setPage] = useState(1);
  const devices = useResource("/equipment?page_size=100"),
    summary = useResource("/alerts/summary", 5000);
  const r = useResource(
    `/alerts?page=${page}${severity ? "&severity=" + severity : ""}${status ? "&status=" + status : ""}${equipment ? "&equipment_id=" + equipment : ""}${times.length ? "&from=" + encodeURIComponent(times[0]) + "&to=" + encodeURIComponent(times[1]) : ""}`,
    5000,
  );
  const action = useAction(r.reload);
  return (
    <>
      <Heading
        title="智能预警中心"
        description="每条异常可追溯观测值、阈值、规则和维修工单。"
      />
      <State resource={summary}>
        <div className="metrics four">
          {[
            ["全局开放告警", "open"],
            ["严重异常", "critical"],
            ["预警事件", "warning"],
            ["今日已解决（UTC）", "resolved_today_utc"],
          ].map(([label, key]) => (
            <Metric key={key} label={label} value={summary.data?.[key]} />
          ))}
        </div>
      </State>
      <Card>
        <div className="filters">
          <Select
            placeholder="全部设备"
            allowClear
            options={devices.data?.data.map((e: any) => ({
              label: e.name,
              value: e.id,
            }))}
            onChange={(v) => {
              setEquipment(v || "");
              setPage(1);
            }}
          />
          <DatePicker.RangePicker
            showTime
            onChange={(v) => {
              setTimes(
                v?.[0] && v?.[1]
                  ? [v[0].toISOString(), v[1].toISOString()]
                  : [],
              );
              setPage(1);
            }}
          />
          <Select
            placeholder="全部等级"
            aria-label="告警等级"
            allowClear
            options={options(["WARNING", "CRITICAL"])}
            onChange={(v) => {
              setSeverity(v || "");
              setPage(1);
            }}
          />
          <Select
            placeholder="全部状态"
            allowClear
            options={options(["OPEN", "ACKNOWLEDGED", "RESOLVED"])}
            onChange={(v) => {
              setStatus(v || "");
              setPage(1);
            }}
          />
        </div>
        <State resource={r}>
          <Table
            rowKey="alert_id"
            scroll={{ x: 1000 }}
            dataSource={r.data?.data}
            pagination={{
              current: page,
              total: r.data?.pagination.total,
              onChange: setPage,
              pageSize: 20,
            }}
            columns={[
              {
                title: "等级",
                dataIndex: "severity",
                render: (s: string) => <Status value={s} />,
              },
              {
                title: "异常指标",
                dataIndex: "metric_name",
                render: (s: string, x: any) => (
                  <>
                    <Link to={`/equipment/${x.equipment_id}/health`}>
                      {s} · {x.component}
                    </Link>
                    <div className="muted small">{x.rule_version}</div>
                  </>
                ),
              },
              {
                title: "观测值 / 阈值",
                render: (_: any, x: any) =>
                  `${fmt(x.observed_value)} / ${fmt(x.threshold_value)} ${x.unit}`,
              },
              statusCol,
              timeCol,
              {
                title: "关联工单",
                dataIndex: "ticket_id",
                render: (id: string) =>
                  id ? (
                    <Link to={`/maintenance/${id}`}>
                      工单 {id.slice(0, 8)} →
                    </Link>
                  ) : (
                    "同步中"
                  ),
              },
              {
                title: "操作",
                render: (_: any, x: any) => (
                  <Space>
                    {x.status === "OPEN" && (
                      <Button
                        onClick={() =>
                          action(() =>
                            post(
                              `/alerts/${encodeURIComponent(x.alert_id)}/acknowledge`,
                            ),
                          )
                        }
                      >
                        确认
                      </Button>
                    )}
                    {x.status !== "RESOLVED" && (
                      <Button
                        onClick={() =>
                          action(() =>
                            post(
                              `/alerts/${encodeURIComponent(x.alert_id)}/resolve`,
                            ),
                          )
                        }
                      >
                        解决
                      </Button>
                    )}
                  </Space>
                ),
              },
            ]}
          />
        </State>
      </Card>
    </>
  );
}
export function AdminPage({ type }: { type: "labs" | "users" }) {
  const [page, setPage] = useState(1),
    [q, setQ] = useState("");
  React.useEffect(() => {
    setPage(1);
    setQ("");
  }, [type]);
  const r = useResource(
    type === "users"
      ? `/users?page=${page}&page_size=10&q=${encodeURIComponent(q)}`
      : "/labs",
  );
  const action = useAction(r.reload);
  const fields = type === "labs" ? labFields : userFields;
  return (
    <>
      <Heading
        title={type === "labs" ? "实验室管理" : "用户与权限"}
        description={
          type === "labs"
            ? "组织实验空间与设备资源"
            : "后端 RBAC · ADMIN / TECHNICIAN / STUDENT"
        }
        extra={
          <ActionForm
            title={type === "labs" ? "新增实验室" : "创建用户"}
            fields={fields}
            onSubmit={async (v) => {
              await post("/" + type, v);
              const next = type === "users" ? v.username : v.name;
              if (type === "labs" || (next === q && page === 1))
                await r.reload();
              setQ(next);
              setPage(1);
            }}
          />
        }
      />
      <Card>
        <Input.Search
          aria-label="搜索管理记录"
          placeholder={
            type === "users"
              ? "搜索用户名、邮箱、姓名"
              : "搜索实验室、楼栋、房间"
          }
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setPage(1);
          }}
          onSearch={setQ}
          style={{ maxWidth: 380, marginBottom: 20 }}
        />
        <State resource={r}>
          <Table
            rowKey="id"
            dataSource={
              type === "users"
                ? r.data?.data
                : r.data?.data.filter((l: any) =>
                    [l.name, l.building, l.room]
                      .join(" ")
                      .toLowerCase()
                      .includes(q.toLowerCase()),
                  )
            }
            pagination={
              type === "users"
                ? {
                    current: page,
                    pageSize: 10,
                    total: r.data?.pagination.total,
                    onChange: setPage,
                  }
                : undefined
            }
            columns={[
              ...(type === "labs"
                ? [
                    { title: "实验室", dataIndex: "name" },
                    { title: "楼栋", dataIndex: "building" },
                    { title: "房间", dataIndex: "room" },
                    {
                      title: "开放时间",
                      dataIndex: "opening_hours",
                      render: (x: any) => `${x.start}–${x.end} (${x.timezone})`,
                    },
                  ]
                : [
                    { title: "用户名", dataIndex: "username" },
                    { title: "姓名", dataIndex: "display_name" },
                    { title: "邮箱", dataIndex: "email" },
                    { title: "角色", dataIndex: "role" },
                  ]),
              {
                title: "使用状态",
                dataIndex: "is_active",
                render: (v: boolean) => <Tag>{v ? "启用" : "停用"}</Tag>,
              },
              {
                title: "操作",
                render: (_: any, x: any) => (
                  <Space>
                    {type === "users" && (
                      <ActionForm
                        title="编辑用户"
                        fields={[
                          { name: "display_name", label: "显示名称" },
                          { name: "email", label: "邮箱" },
                          {
                            name: "role",
                            label: "角色",
                            type: "select",
                            options: options([
                              "STUDENT",
                              "TECHNICIAN",
                              "ADMIN",
                            ]),
                          },
                        ]}
                        initial={x}
                        onSubmit={async (v) => {
                          await patch("/users/" + x.id, v);
                          r.reload();
                        }}
                      />
                    )}
                    {type === "labs" && (
                      <ActionForm
                        title="编辑实验室"
                        fields={[
                          ...labFields,
                          {
                            name: "start",
                            label: "开放时间 HH:mm",
                            initial: x.opening_hours.start,
                          },
                          {
                            name: "end",
                            label: "关闭时间 HH:mm",
                            initial: x.opening_hours.end,
                          },
                        ]}
                        initial={x}
                        onSubmit={async (v) => {
                          const { start, end, ...rest } = v;
                          await patch("/labs/" + x.id, {
                            ...rest,
                            opening_hours: {
                              start,
                              end,
                              timezone: x.opening_hours.timezone,
                            },
                          });
                          r.reload();
                        }}
                      />
                    )}
                    <Popconfirm
                      title="确认停用？"
                      onConfirm={() =>
                        action(() =>
                          api("/" + type + "/" + x.id, { method: "DELETE" }),
                        )
                      }
                    >
                      <Button danger>停用</Button>
                    </Popconfirm>
                  </Space>
                ),
              },
            ]}
          />
        </State>
      </Card>
    </>
  );
}
export function Profile() {
  const { user, setUser } = useAuth();
  return (
    <>
      <Heading title="个人中心" />
      <Card title="账户资料">
        <Descriptions
          items={["username", "email", "role"].map((k) => ({
            key: k,
            label: k,
            children: user[k],
          }))}
        />
        <ActionForm
          title="修改显示名称"
          fields={[{ name: "display_name", label: "显示名称" }]}
          initial={user}
          onSubmit={async (v) => {
            const r = await patch("/auth/me", v);
            setUser(r);
          }}
        />
      </Card>
    </>
  );
}
export function MaintenanceList() {
  const [status, setStatus] = useState(""),
    [severity, setSeverity] = useState(""),
    [assignee, setAssignee] = useState(""),
    [page, setPage] = useState(1);
  const people = useResource("/maintenance/technicians");
  const r = useResource(
      `/maintenance/tickets?page=${page}&page_size=20${status ? "&status=" + status : ""}${severity ? "&severity=" + severity : ""}${assignee ? "&assignee_id=" + assignee : ""}`,
      5000,
    ),
    devices = useResource("/equipment?page_size=100");
  const { user } = useAuth();
  return (
    <>
      <Heading
        title="维修工单"
        description="异常来源、人员指派、处理记录与审核闭环。"
        extra={
          <Space>
            <Link to="/maintenance-center">
              <Button type="primary">维修运营中心 →</Button>
            </Link>
            {user.role === "ADMIN" && (
              <ActionForm
                title="手动建单"
                fields={[
                  {
                    name: "equipment_id",
                    label: "设备",
                    type: "select",
                    options: devices.data?.data.map((e: any) => ({
                      label: e.name,
                      value: e.id,
                    })),
                  },
                  { name: "title", label: "问题标题" },
                  { name: "description", label: "问题说明", required: false },
                  {
                    name: "severity",
                    label: "优先级",
                    type: "select",
                    initial: "WARNING",
                    options: options(["WARNING", "CRITICAL"]),
                  },
                ]}
                onSubmit={async (v) => {
                  await post("/maintenance/tickets", v);
                  r.reload();
                }}
              />
            )}
          </Space>
        }
      />
      <Card>
        <div className="filters">
          <Select
            placeholder="全部状态"
            allowClear
            options={options([
              "NEW",
              "ASSIGNED",
              "IN_PROGRESS",
              "VERIFY",
              "RESOLVED",
              "CLOSED",
            ])}
            onChange={(v) => {
              setStatus(v || "");
              setPage(1);
            }}
          />
          <Select
            placeholder="全部优先级"
            allowClear
            options={options(["WARNING", "CRITICAL"])}
            onChange={(v) => {
              setSeverity(v || "");
              setPage(1);
            }}
          />
          <Select
            placeholder="全部负责人"
            allowClear
            options={people.data?.data.map((p: any) => ({
              label: p.display_name,
              value: p.user_id,
            }))}
            onChange={(v) => {
              setAssignee(v || "");
              setPage(1);
            }}
          />
        </div>
        <State resource={r}>
          <Table
            rowKey="id"
            dataSource={r.data?.data}
            pagination={{
              current: page,
              pageSize: 20,
              total: r.data?.pagination.total,
              onChange: setPage,
            }}
            columns={[
              {
                title: "工单",
                dataIndex: "title",
                render: (s: string, t: any) => (
                  <Link to={"/maintenance/" + t.id}>{s}</Link>
                ),
              },
              {
                title: "优先级",
                dataIndex: "severity",
                render: (s: string) => <Status value={s} />,
              },
              statusCol,
              { title: "版本", dataIndex: "version" },
              timeCol,
            ]}
          />
        </State>
      </Card>
    </>
  );
}
export function TicketDetail() {
  const { id } = useParams(),
    r = useResource("/maintenance/tickets/" + id, 5000),
    people = useResource("/maintenance/technicians"),
    parts = useResource("/inventory/parts");
  const { user } = useAuth();
  const t = r.data;
  const targets: any = {
    NEW: "ASSIGNED",
    ASSIGNED: "IN_PROGRESS",
    IN_PROGRESS: "VERIFY",
    VERIFY: "RESOLVED",
    RESOLVED: "CLOSED",
  };
  return (
    <>
      <Heading title={t?.title || "维修工单详情"} description={`工单 ${id}`} />
      <State resource={r}>
        {t && (
          <>
            <Card title="工单处理">
              <Space wrap>
                <Status value={t.status} />
                <Status value={t.severity} />
                <span>版本 {t.version}</span>
                {targets[t.status] &&
                  (user.role === "ADMIN" ||
                    !["ASSIGNED", "RESOLVED", "CLOSED"].includes(
                      targets[t.status],
                    )) && (
                    <ActionForm
                      title={"流转至 " + targets[t.status]}
                      fields={[
                        ...(t.status === "NEW"
                          ? [
                              {
                                name: "assignee_id",
                                label: "指派维修员",
                                type: "select" as const,
                                options: people.data?.data.map((p: any) => ({
                                  label: p.display_name,
                                  value: p.user_id,
                                })),
                              },
                            ]
                          : []),
                        {
                          name: "note",
                          label: "处理说明 / 维修结果",
                          type: "textarea",
                        },
                        {
                          name: "fault_cause",
                          label: "故障原因",
                          required: t.status === "IN_PROGRESS",
                        },
                      ]}
                      onSubmit={async (v) => {
                        await post(`/maintenance/tickets/${id}/transition`, {
                          ...v,
                          target_status: targets[t.status],
                          expected_version: t.version,
                        });
                        r.reload();
                      }}
                    />
                  )}
                <Link to={`/equipment/${t.equipment_id}/health`}>
                  设备健康 →
                </Link>
              </Space>
              <p>{t.description}</p>
              <p>
                故障原因：{t.fault_cause || "待记录"} · 解决方案：
                {t.resolution || "待记录"}
              </p>
            </Card>
            <div className="grid two">
              <Card title="维修事件时间线">
                <Timeline
                  items={t.events?.map((e: any) => ({
                    children: (
                      <>
                        <Status value={e.to_status} />
                        <span>{date(e.created_at)}</span>
                        <p>{e.note}</p>
                      </>
                    ),
                  }))}
                />
              </Card>
              <Card title="工单备件">
                <ActionForm
                  title="领用 / 退回 / 预留"
                  fields={[
                    {
                      name: "spare_part_id",
                      label: "备件",
                      type: "select",
                      options: parts.data?.data.map((p: any) => ({
                        label: `${p.name} · 可用 ${p.available}`,
                        value: p.id,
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
                    },
                    {
                      name: "quantity",
                      label: "数量",
                      type: "number",
                      initial: 1,
                    },
                    { name: "note", label: "用途说明" },
                  ]}
                  onSubmit={async (v) => {
                    await post(
                      "/inventory/transactions",
                      { ...v, ticket_id: id },
                      true,
                    );
                    r.reload();
                    parts.reload();
                  }}
                />
                <Table
                  rowKey="id"
                  dataSource={t.parts}
                  columns={[
                    {
                      title: "备件",
                      dataIndex: "spare_part_id",
                      render: (id: string) =>
                        parts.data?.data.find((p: any) => p.id === id)?.name ||
                        id,
                    },
                    { title: "净领用量", dataIndex: "quantity" },
                  ]}
                  pagination={false}
                />
              </Card>
            </div>
          </>
        )}
      </State>
    </>
  );
}

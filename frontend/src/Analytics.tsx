import React, { useState } from "react";
import {
  Alert,
  Button,
  Card,
  Empty,
  Select,
  Space,
  Table,
  Tag,
  Tabs,
  Collapse,
} from "antd";
import {
  DownloadOutlined,
  LineChartOutlined,
  ExperimentOutlined,
  ThunderboltOutlined,
  ArrowUpOutlined,
  ArrowDownOutlined,
  ReloadOutlined,
  ClockCircleOutlined,
  CheckCircleOutlined,
} from "@ant-design/icons";
import ReactECharts from "echarts-for-react";
import { Link } from "react-router-dom";
import {
  Chart,
  Heading,
  Metric,
  State,
  Status,
  useResource,
} from "./components";
import { date, fmt } from "./api";

function Delta({
  value,
  unit = "",
}: {
  value: number | null | undefined;
  unit?: string;
}) {
  return (
    <span
      className={`analytic-delta ${value && value > 0 ? "positive" : value && value < 0 ? "negative" : ""}`}
    >
      {value == null ? (
        "无可比数据"
      ) : value === 0 ? (
        "与上期持平"
      ) : (
        <>
          {value > 0 ? <ArrowUpOutlined /> : <ArrowDownOutlined />}{" "}
          {Math.abs(value).toFixed(2).replace(/\.00$/, "")}
          {unit} <small>较上一等长周期</small>
        </>
      )}
    </span>
  );
}
function csvCell(v: any) {
  let text = String(v ?? "");
  if (/^[=+\-@]/.test(text)) text = "'" + text;
  return '"' + text.replace(/"/g, '""') + '"';
}
function download(data: any) {
  const rows = [
    ["LabPulse 教学资源分析", data.range, "生成时间", data.generated_at],
    ["时间范围", data.from, data.to],
    ["数据说明", "DEMO 为教学样本；能耗为 SIMULATED 遥测估算"],
    [],
    ["资产编号", "设备", "分类", "实验室", "预约小时", "预约数", "当前健康分"],
    ...data.equipment_ranking.map((e: any) => [
      e.asset_code,
      e.name,
      e.category,
      e.lab,
      e.booked_hours,
      e.reservations,
      e.health_score,
    ]),
  ];
  const blob = new Blob(
    ["\ufeff" + rows.map((r) => r.map(csvCell).join(",")).join("\r\n")],
    { type: "text/csv;charset=utf-8" },
  );
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `LabPulse-资源分析-${data.range}.csv`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const COLORS = [
  "#3976e8",
  "#27b792",
  "#e5a23c",
  "#8e6cff",
  "#ed6c7b",
  "#a4b2c5",
];
function Donut({ rows, title }: { rows: any[]; title: string }) {
  return (
    <Card title={title}>
      {rows.length ? (
        <ReactECharts
          style={{ height: 270 }}
          option={{
            color: COLORS,
            tooltip: { trigger: "item" },
            legend: { bottom: 0, textStyle: { color: "#718097" } },
            series: [
              {
                type: "pie",
                radius: ["45%", "68%"],
                center: ["50%", "43%"],
                label: { show: false },
                data: rows,
              },
            ],
          }}
        />
      ) : (
        <Empty description="所选范围暂无数据" />
      )}
    </Card>
  );
}

export default function Analytics() {
  const [range, setRange] = useState("30d"),
    [lab, setLab] = useState(""),
    [tab, setTab] = useState("resources");
  const labs = useResource("/labs"),
    r = useResource(
      `/analytics/overview?range=${range}${lab ? "&lab_id=" + lab : ""}`,
    );
  const d = r.data,
    s = d?.summary;
  return (
    <>
      <div className="analytics-hero">
        <div>
          <span className="eyebrow">
            LABPULSE INTELLIGENCE / DECISION WORKSPACE
          </span>
          <h1>让数据，成为下一步行动。</h1>
          <p>教学资源效率、资产风险与运维表现，汇聚到同一张决策视图。</p>
          <Space>
            <Tag>教学资源运营</Tag>
            <Tag color="blue">可解释统计 · 非预测模型</Tag>
          </Space>
        </div>
        <LineChartOutlined className="analytics-hero-icon" />
      </div>
      <div className="analytics-toolbar">
        <Space wrap>
          <div className="filter-caption">分析范围</div>
          <Select
            aria-label="分析时间范围"
            value={range}
            onChange={setRange}
            options={[
              { label: "最近 7 天", value: "7d" },
              { label: "最近 30 天", value: "30d" },
              { label: "最近 90 天", value: "90d" },
            ]}
          />
          <Select
            aria-label="分析实验室"
            placeholder="全部实验室"
            allowClear
            value={lab || undefined}
            style={{ minWidth: 210 }}
            options={labs.data?.data.map((l: any) => ({
              label: l.name,
              value: l.id,
            }))}
            onChange={(v) => setLab(v || "")}
          />
        </Space>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={r.reload}>
            刷新分析
          </Button>
          <Button
            type="primary"
            icon={<DownloadOutlined />}
            disabled={!d || r.loading || !!r.error}
            onClick={() => download(d)}
          >
            导出分析 CSV
          </Button>
        </Space>
      </div>
      <State resource={r}>
        {d && (
          <>
            <div className="analytics-provenance">
              <ExperimentOutlined />
              <span>
                统计包含 <b>{s.demo_reservations}</b> 条 DEMO
                教学预约，用户操作与教学样本均来自持久化记录。遥测为
                SIMULATED；不代表真实硬件或电费计量。
              </span>
              <small>更新于 {date(d.generated_at)}</small>
            </div>
            <div className="analytics-kpis">
              <Card>
                <span className="kpi-overline">资源使用效率</span>
                <strong>
                  {fmt(s.utilization)}
                  <small>%</small>
                </strong>
                <Delta value={d.deltas.utilization} unit=" 个百分点" />
                <p>
                  {fmt(s.booked_hours)} h 已预约 / {fmt(s.capacity_hours)} h
                  可开放
                </p>
              </Card>
              <Card>
                <span className="kpi-overline">已完成教学预约</span>
                <strong>
                  {s.completed}
                  <small>次</small>
                </strong>
                <Delta value={d.deltas.completed} />
                <p>
                  {s.reservations} 条范围内预约 · {s.active_students} 位使用者
                </p>
              </Card>
              <Card>
                <span className="kpi-overline">当前资产风险</span>
                <strong>
                  {s.open_alerts}
                  <small>项</small>
                </strong>
                <span className="analytic-delta">当前快照</span>
                <p>
                  {s.alert_events} 次范围内异常 · {s.equipment} 台纳入分析
                </p>
              </Card>
              <Card>
                <span className="kpi-overline">平均首次响应</span>
                <strong>
                  {fmt(s.mean_response_minutes)}
                  <small>min</small>
                </strong>
                <span className="analytic-delta">按范围内创建工单统计</span>
                <p>
                  {s.resolved_orders} 项已解决 / {s.work_orders} 项工单
                </p>
              </Card>
            </div>
            <Tabs
              className="analysis-tabs"
              activeKey={tab}
              onChange={setTab}
              items={[
                { key: "resources", label: "资源与教学效率" },
                { key: "reliability", label: "资产可靠性与运维" },
                { key: "energy", label: "遥测与估算能耗" },
              ]}
            />
            {tab === "resources" && (
              <>
                <div className="analysis-wide-grid">
                  <Chart
                    title="预约投入趋势 · 按日累计有效预约小时"
                    rows={d.reservation_trend}
                    series={[{ key: "booked_hours", name: "有效预约小时" }]}
                    unit="h"
                    height={300}
                  />
                  <Donut title="预约状态结构" rows={d.reservation_status} />
                </div>
                <div className="analysis-wide-grid reverse">
                  <Card
                    title="实验室资源利用对比"
                    extra={
                      <span className="muted small">基于当前开放时间口径</span>
                    }
                  >
                    <Table
                      rowKey="id"
                      size="small"
                      dataSource={d.lab_comparison}
                      pagination={{ pageSize: 6 }}
                      columns={[
                        { title: "实践空间", dataIndex: "name" },
                        { title: "设备", dataIndex: "equipment" },
                        {
                          title: "预约 h",
                          dataIndex: "booked_hours",
                          render: fmt,
                        },
                        {
                          title: "利用率",
                          dataIndex: "utilization",
                          render: (v: number) => (
                            <div className="utilization-cell">
                              <span
                                style={{ width: Math.min(v || 0, 100) + "%" }}
                              />
                              <b>{fmt(v)}%</b>
                            </div>
                          ),
                        },
                      ]}
                    />
                  </Card>
                  <Card
                    title="预约时段热力图"
                    extra={
                      <span className="muted small">
                        北京时间 · 累计预约小时
                      </span>
                    }
                  >
                    {d.heatmap.length ? (
                      <ReactECharts
                        style={{ height: 310 }}
                        option={{
                          tooltip: {
                            formatter: (p: any) =>
                              `${["周一", "周二", "周三", "周四", "周五", "周六", "周日"][p.data[1]]} ${p.data[0]}:00 · ${p.data[2]} h`,
                          },
                          grid: { left: 45, right: 12, top: 15, bottom: 65 },
                          xAxis: {
                            type: "category",
                            data: Array.from({ length: 24 }, (_, i) => `${i}`),
                            axisLabel: { color: "#718097" },
                          },
                          yAxis: {
                            type: "category",
                            data: [
                              "周一",
                              "周二",
                              "周三",
                              "周四",
                              "周五",
                              "周六",
                              "周日",
                            ],
                            axisLabel: { color: "#718097" },
                          },
                          visualMap: {
                            min: 0,
                            max: Math.max(
                              1,
                              ...d.heatmap.map((r: any) => r[2]),
                            ),
                            calculable: true,
                            orient: "horizontal",
                            left: "center",
                            bottom: 0,
                            itemWidth: 10,
                            itemHeight: 100,
                            inRange: {
                              color: [
                                "#eff4ff",
                                "#a6c4ff",
                                "#3976e8",
                                "#173c83",
                              ],
                            },
                          },
                          series: [
                            {
                              type: "heatmap",
                              data: d.heatmap,
                              emphasis: {
                                itemStyle: {
                                  borderColor: "#132541",
                                  borderWidth: 1,
                                },
                              },
                            },
                          ],
                        }}
                      />
                    ) : (
                      <Empty description="暂无有效预约时段" />
                    )}
                  </Card>
                </div>
                <Card
                  title="教学设备使用排行"
                  extra={
                    <span className="muted small">
                      可排序 · 按有效预约小时统计
                    </span>
                  }
                >
                  <Table
                    rowKey="id"
                    dataSource={d.equipment_ranking}
                    scroll={{ x: 900 }}
                    pagination={{ pageSize: 8 }}
                    columns={[
                      {
                        title: "设备 / 资产编号",
                        render: (_: any, e: any) => (
                          <Link to={"/equipment/" + e.id}>
                            <b>{e.name}</b>
                            <div className="muted small">{e.asset_code}</div>
                          </Link>
                        ),
                      },
                      { title: "分类", dataIndex: "category" },
                      { title: "实验室", dataIndex: "lab" },
                      {
                        title: "预约小时",
                        dataIndex: "booked_hours",
                        sorter: (a: any, b: any) =>
                          a.booked_hours - b.booked_hours,
                      },
                      { title: "预约次数", dataIndex: "reservations" },
                      {
                        title: "当前健康分",
                        dataIndex: "health_score",
                        render: fmt,
                      },
                      {
                        title: "当前状态",
                        dataIndex: "status",
                        render: (v: string) => <Status value={v} />,
                      },
                    ]}
                  />
                </Card>
              </>
            )}
            {tab === "reliability" && (
              <>
                <div className="analysis-wide-grid">
                  <Chart
                    title="异常事件趋势 · 发生日"
                    rows={d.alarm_trend}
                    series={[
                      { key: "WARNING", name: "预警" },
                      { key: "CRITICAL", name: "严重异常" },
                    ]}
                    unit="次"
                    height={300}
                  />
                  <Donut
                    title="当前资产健康分布"
                    rows={d.health_distribution}
                  />
                </div>
                <div className="grid two">
                  <Chart
                    title="维修工单流入与解决"
                    rows={d.maintenance_trend}
                    series={[
                      { key: "created", name: "创建工单" },
                      { key: "resolved", name: "已解决工单" },
                    ]}
                    unit="项"
                  />
                  <Card title="维修效率与资源压力">
                    <div className="reliability-stats">
                      <div>
                        <ClockCircleOutlined />
                        <b>{fmt(s.mean_repair_hours)} h</b>
                        <span>平均维修时长</span>
                      </div>
                      <div>
                        <CheckCircleOutlined />
                        <b>
                          {s.resolved_orders} / {s.work_orders}
                        </b>
                        <span>范围内队列已解决</span>
                      </div>
                    </div>
                    <p className="muted">
                      维修时长从首次开始至解决；无完整样本时显示“—”。
                    </p>
                    <h4>低库存关注</h4>
                    {d.insights.low_stock.length ? (
                      d.insights.low_stock.map((p: any) => (
                        <div className="stock-insight" key={p.name}>
                          <span>{p.name}</span>
                          <Tag color="gold">
                            可用 {p.available} / 最低 {p.minimum}
                          </Tag>
                        </div>
                      ))
                    ) : (
                      <Empty description="暂无低库存备件" />
                    )}
                    <Link to="/maintenance-center">进入维修运营中心 →</Link>
                  </Card>
                </div>
              </>
            )}
            {tab === "energy" && (
              <>
                <div className="metrics three">
                  <Metric
                    label="采样估算能耗"
                    value={d.energy.estimated_kwh}
                    suffix="kWh"
                    note="SIMULATED · 非电费计量"
                  />
                  <Metric
                    label="有效采样覆盖"
                    value={d.energy.coverage_device_hours}
                    suffix="设备小时"
                    note="仅积分间隔不超过 5 分钟的相邻读数"
                  />
                  <Metric
                    label="剔除的数据缺口"
                    value={d.energy.excluded_gaps}
                    suffix="段"
                    note={
                      d.energy.truncated
                        ? "数据过多，请缩小范围以获取完整积分"
                        : "超过 5 分钟间隔不进行推算"
                    }
                  />
                </div>
                <div className="grid two">
                  <Chart
                    title="功率采样积分 · 估算能耗"
                    rows={d.energy.trend}
                    series={[{ key: "kwh", name: "采样估算能耗" }]}
                    unit="kWh"
                  />
                  <Chart
                    title="遥测接收量 · 按日"
                    rows={d.telemetry_trend}
                    series={[{ key: "samples", name: "持久化样本" }]}
                    unit="条"
                  />
                </div>
                <Chart
                  title="设备温度均值 · 独立温度轴"
                  rows={d.telemetry_trend}
                  series={[{ key: "temperature", name: "平均温度" }]}
                  unit="℃"
                />
              </>
            )}
            <div className="insight-strip">
              <div>
                <span className="insight-label">
                  规则洞察 / RESOURCE SIGNALS
                </span>
                <h3>
                  {d.insights.top_asset
                    ? `使用热点：${d.insights.top_asset.name}`
                    : "本期暂无已生效预约，先从资源开放和课程排期开始"}
                </h3>
                <p>
                  {d.insights.top_asset
                    ? `累计有效预约 ${d.insights.top_asset.booked_hours} 小时，可结合课程需求检查相邻时段资源分配。`
                    : "待审批、已取消与未来预约不计入本期有效预约小时。"}
                </p>
              </div>
              <div>
                <b>{d.insights.idle_equipment}</b>
                <span>本期无有效预约的设备</span>
              </div>
              <div>
                <b>{d.insights.excluded_test_assets}</b>
                <span>已排除的自动化测试资产</span>
              </div>
            </div>
            <Collapse
              ghost
              items={[
                {
                  key: "method",
                  label: "查看统计口径与数据边界",
                  children: (
                    <ol className="methodology">
                      {d.methodology.map((text: string) => (
                        <li key={text}>{text}</li>
                      ))}
                    </ol>
                  ),
                },
              ]}
            />
          </>
        )}
      </State>
    </>
  );
}

import React, { useEffect, useState, useCallback } from "react";
import {
  Alert,
  Button,
  Card,
  Empty,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Switch,
  Skeleton,
  Tag,
  App as AntApp,
} from "antd";
const ReactECharts = React.lazy(() => import("echarts-for-react"));
import { api, ApiError, fmt } from "./api";

export function useResource(path: string, refreshMs = 0) {
  const [data, setData] = useState<any>(null),
    [error, setError] = useState<any>(null),
    [loading, setLoading] = useState(true);
  const reload = useCallback(async () => {
    try {
      setError(null);
      setData(await api(path));
    } catch (e) {
      setError(e);
    } finally {
      setLoading(false);
    }
  }, [path]);
  useEffect(() => {
    setLoading(true);
    setData(null);
    let active = true;
    const load = async () => {
      try {
        const v = await api(path);
        if (active) {
          setData(v);
          setError(null);
        }
      } catch (e) {
        if (active) setError(e);
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    const t = refreshMs ? setInterval(load, refreshMs) : undefined;
    return () => {
      active = false;
      if (t) clearInterval(t);
    };
  }, [path, refreshMs]);
  return { data, error, loading, reload };
}
export function State({
  resource,
  children,
}: {
  resource: ReturnType<typeof useResource>;
  children: React.ReactNode;
}) {
  if (resource.loading) return <Skeleton active paragraph={{ rows: 8 }} />;
  if (resource.error)
    return (
      <Alert
        type="error"
        showIcon
        message={
          resource.error.status === 403
            ? "无权限访问"
            : resource.error.status === 401
              ? "登录已失效，请退出后重新登录"
              : "数据加载失败"
        }
        description={resource.error.message}
        action={<Button onClick={resource.reload}>重试</Button>}
      />
    );
  return <>{children}</>;
}
const green = [
  "AVAILABLE",
  "NORMAL",
  "CLOSED",
  "RESOLVED",
  "RECEIVED",
  "REVIEWED",
  "APPROVED",
];
export function Status({ value }: { value?: string }) {
  return (
    <Tag
      color={
        green.includes(value || "")
          ? "green"
          : ["CRITICAL", "OFFLINE", "FAILED", "DEAD_LETTER"].includes(
                value || "",
              )
            ? "red"
            : ["WARNING", "VERIFY", "PENDING", "MAINTENANCE"].includes(
                  value || "",
                )
              ? "gold"
              : "blue"
      }
    >
      {value || "暂无数据"}
    </Tag>
  );
}
export function Heading({
  eyebrow,
  title,
  description,
  extra,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  extra?: React.ReactNode;
}) {
  return (
    <div className="heading">
      <div>
        <div className="eyebrow">{eyebrow || "LABPULSE / WORKSPACE"}</div>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      <div className="toolbar">{extra}</div>
    </div>
  );
}
export function Metric({
  label,
  value,
  suffix,
  note,
}: {
  label: string;
  value: any;
  suffix?: string;
  note?: string;
}) {
  return (
    <Card className="metric">
      <span className="muted">{label}</span>
      <div className="metric-value">
        {fmt(value)}
        <small>{suffix}</small>
      </div>
      {note && <span className="muted small">{note}</span>}
    </Card>
  );
}
export function Chart({
  title,
  rows,
  series,
  unit = "",
  dark = false,
  height = 260,
}: {
  title: string;
  rows: any[];
  series: { key: string; name: string; color?: string }[];
  unit?: string;
  dark?: boolean;
  height?: number;
}) {
  const color = dark ? "#8195ad" : "#718097";
  return (
    <Card title={title} className="chart-card">
      {!rows?.length ||
      !rows.some((r) => series.some((s) => r[s.key] != null)) ? (
        <Empty description="所选时段暂无数据" />
      ) : (
        <React.Suspense fallback={<Skeleton active />}>
          <ReactECharts
            style={{ height }}
            option={{
              backgroundColor: "transparent",
              color: ["#27c99a", "#e6b65d", "#8e6cff", "#ed6c7b"],
              tooltip: { trigger: "axis" },
              legend: { textStyle: { color }, bottom: 0 },
              grid: { left: 45, right: 20, top: 25, bottom: 60 },
              dataZoom: [{ type: "inside" }],
              xAxis: {
                type: "category",
                data: rows.map((r) => r.label || r.timestamp || r.date),
                axisLabel: {
                  color,
                  hideOverlap: true,
                  formatter: (v: string) =>
                    v.includes("T")
                      ? new Date(v).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })
                      : v,
                },
                axisLine: { lineStyle: { color } },
              },
              yAxis: {
                type: "value",
                name: unit,
                nameTextStyle: { color },
                axisLabel: { color },
                splitLine: {
                  lineStyle: { color: dark ? "#26354b" : "#e5eaf2" },
                },
              },
              series: series.map((s) => ({
                name: s.name,
                type: "line",
                showSymbol: rows.length <= 1,
                smooth: 0.2,
                connectNulls: false,
                data: rows.map((r) => r[s.key] ?? null),
                lineStyle: { width: 2, color: s.color },
                itemStyle: { color: s.color },
              })),
            }}
          />
        </React.Suspense>
      )}
    </Card>
  );
}
export type Field = {
  name: string;
  label: string;
  type?:
    | "text"
    | "number"
    | "password"
    | "select"
    | "datetime-local"
    | "textarea"
    | "boolean";
  options?: { label: string; value: any }[];
  required?: boolean;
  initial?: any;
};
export function ActionForm({
  title,
  fields,
  onSubmit,
  label,
  initial = {},
  danger = false,
}: {
  title: string;
  fields: Field[];
  onSubmit: (v: any) => Promise<any>;
  label?: string;
  initial?: any;
  danger?: boolean;
}) {
  const [open, setOpen] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [form] = Form.useForm();
  const { message } = AntApp.useApp();
  return (
    <>
      <Button
        danger={danger}
        onClick={() => {
          setOpen(true);
          setError("");
          form.setFieldsValue({
            ...Object.fromEntries(fields.map((f) => [f.name, f.initial])),
            ...initial,
          });
        }}
      >
        {label || title}
      </Button>
      <Modal
        title={title}
        open={open}
        onCancel={() => setOpen(false)}
        onOk={() => form.submit()}
        confirmLoading={busy}
        okText="保存"
        cancelText="取消"
        destroyOnHidden
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={async (v) => {
            setBusy(true);
            setError("");
            try {
              await onSubmit(v);
              message.success("操作成功");
              setOpen(false);
            } catch (e) {
              setError(e instanceof Error ? e.message : "操作失败");
            } finally {
              setBusy(false);
            }
          }}
        >
          {error && <Alert role="alert" type="error" message={error} />}{" "}
          {fields.map((f) => (
            <Form.Item
              key={f.name}
              name={f.name}
              label={f.label}
              valuePropName={f.type === "boolean" ? "checked" : "value"}
              rules={[
                { required: f.required !== false, message: `请输入${f.label}` },
              ]}
            >
              {f.type === "boolean" ? (
                <Switch />
              ) : f.type === "select" ? (
                <Select
                  showSearch
                  optionFilterProp="label"
                  options={f.options}
                />
              ) : f.type === "number" ? (
                <InputNumber style={{ width: "100%" }} />
              ) : f.type === "textarea" ? (
                <Input.TextArea rows={3} />
              ) : (
                <Input type={f.type || "text"} />
              )}
            </Form.Item>
          ))}
        </Form>
      </Modal>
    </>
  );
}
export function useAction(reload: () => unknown) {
  const { message } = AntApp.useApp();
  return async (fn: () => Promise<unknown>) => {
    try {
      await fn();
      message.success("操作成功");
      await reload();
    } catch (e) {
      message.error(e instanceof ApiError ? e.message : "操作失败");
    }
  };
}
export const options = (values: string[]) =>
  values.map((value) => ({ value, label: value }));

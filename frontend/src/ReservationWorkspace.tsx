import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Alert,
  Button,
  Card,
  DatePicker,
  Select,
  Space,
  Table,
  Tag,
  Empty,
} from "antd";
import {
  CalendarOutlined,
  LeftOutlined,
  RightOutlined,
  HolderOutlined,
  PlusOutlined,
} from "@ant-design/icons";
import { useSearchParams, Link } from "react-router-dom";
import dayjs from "dayjs";
import utc from "dayjs/plugin/utc";
import timezone from "dayjs/plugin/timezone";
import isoWeek from "dayjs/plugin/isoWeek";
import { useAuth } from "./main";
import {
  ActionForm,
  Field,
  Heading,
  State,
  Status,
  useAction,
  useResource,
} from "./components";
import { api, date, patch, post } from "./api";
dayjs.extend(utc);
dayjs.extend(timezone);
dayjs.extend(isoWeek);
const VALID = ["PENDING", "APPROVED", "ACTIVE"];

export default function ReservationWorkspace() {
  const { user } = useAuth(),
    [params] = useSearchParams();
  const [eq, setEq] = useState(params.get("equipment") || ""),
    [anchor, setAnchor] = useState(dayjs().tz("Asia/Shanghai")),
    [page, setPage] = useState(1),
    [dialog, setDialog] = useState<any>(null),
    [selection, setSelection] = useState<any>(null),
    [moving, setMoving] = useState<string | null>(null),
    [error, setError] = useState("");
  const devices = useResource("/equipment?bookable=true&page_size=100"),
    detail = useResource(eq ? "/equipment/" + eq : null),
    r = useResource("/reservations?page=" + page);
  const tz = detail.data?.lab.opening_hours.timezone || "Asia/Shanghai";
  const week = anchor.tz(tz).startOf("isoWeek"),
    from = week.toISOString(),
    to = week.add(7, "day").toISOString();
  const availability = useResource(
    eq
      ? `/equipment/${eq}/availability?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`
      : null,
    5000,
  );
  const days = Array.from({ length: 7 }, (_, i) => week.add(i, "day"));
  const h = detail.data?.lab.opening_hours || { start: "08:00", end: "22:00" };
  const minutes = (s: string) =>
    Number(s.slice(0, 2)) * 60 + Number(s.slice(3));
  const first = minutes(h.start),
    last = minutes(h.end),
    slots = Array.from(
      { length: Math.ceil((last - first) / 30) },
      (_, i) => first + i * 30,
    );
  const time = (m: number) =>
    `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
  const instant = (d: string, m: number) => dayjs.tz(`${d}T${time(m)}:00`, tz);
  const refresh = async () => {
    await Promise.all([r.reload(), availability.reload()]);
  };
  const action = useAction(refresh);
  const pointer = useRef<any>(null),
    native = useRef<any>(null),
    callbacks = useRef<any>({});
  const openCreate = (d: string, a: number, b: number) => {
    if (!eq) return;
    setDialog({
      mode: "create",
      initial: {
        equipment_id: eq,
        start_at: instant(d, a).format("YYYY-MM-DDTHH:mm"),
        end_at: instant(d, b).format("YYYY-MM-DDTHH:mm"),
        purpose: "",
      },
    });
  };
  const openMove = (booking: any, d: string, min: number) => {
    const duration = dayjs(booking.end_at).diff(
      dayjs(booking.start_at),
      "minute",
    );
    setDialog({
      mode: "move",
      booking,
      initial: {
        equipment_id: eq,
        start_at: instant(d, min).format("YYYY-MM-DDTHH:mm"),
        end_at: instant(d, min)
          .add(duration, "minute")
          .format("YYYY-MM-DDTHH:mm"),
        purpose: booking.purpose,
      },
    });
  };
  callbacks.current = { openCreate, openMove };
  useEffect(() => {
    const hit = (e: PointerEvent) =>
      document
        .elementFromPoint(e.clientX, e.clientY)
        ?.closest<HTMLElement>("[data-slot-minute]");
    const move = (e: PointerEvent) => {
      const p = pointer.current;
      if (!p) return;
      const cell = hit(e);
      if (p.kind === "select" && cell && cell.dataset.slotDate === p.day) {
        p.end = Number(cell.dataset.slotMinute);
        setSelection({ ...p });
      } else if (
        p.kind === "move" &&
        Math.hypot(e.clientX - p.x, e.clientY - p.y) > 7
      ) {
        p.moved = true;
        setMoving(p.booking.id);
      }
    };
    const finish = (e: PointerEvent) => {
      const p = pointer.current;
      if (!p) return;
      pointer.current = null;
      setSelection(null);
      setMoving(null);
      const cell = hit(e);
      if (!cell) return;
      const d = cell.dataset.slotDate!,
        m = Number(cell.dataset.slotMinute);
      if (p.kind === "select" && d === p.day)
        callbacks.current.openCreate(
          d,
          Math.min(p.start, p.end),
          Math.max(p.start, p.end) + 30,
        );
      if (p.kind === "move" && p.moved)
        callbacks.current.openMove(p.booking, d, m);
    };
    const cancel = () => {
      pointer.current = null;
      setSelection(null);
      setMoving(null);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", finish);
    window.addEventListener("pointercancel", cancel);
    return () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", finish);
      window.removeEventListener("pointercancel", cancel);
    };
  }, []);
  const deviceOptions =
    devices.data?.data.map((e: any) => ({
      label: e.name + " · " + e.asset_code,
      value: e.id,
    })) || [];
  if (eq && detail.data && !deviceOptions.some((o: any) => o.value === eq))
    deviceOptions.push({ label: detail.data.name, value: eq });
  const fields: Field[] = [
    ...(dialog?.mode === "move"
      ? []
      : [
          {
            name: "equipment_id",
            label: "设备",
            type: "select" as const,
            options: deviceOptions,
          },
        ]),
    { name: "start_at", label: "开始时间", type: "datetime-local" },
    { name: "end_at", label: "结束时间", type: "datetime-local" },
    { name: "purpose", label: "使用目的", type: "textarea" },
  ];
  const records = availability.data?.occupied || [];
  return (
    <>
      <Heading
        eyebrow="RESOURCE BOOKING / CAMPUS MAKERSPACE"
        title="预约你的下一次创造"
        description="从课程实训到个人项目，让每一段实验时间有序发生。"
        extra={
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() =>
              setDialog({
                mode: "create",
                initial: { equipment_id: eq || undefined },
              })
            }
          >
            申请预约
          </Button>
        }
      />
      <div className="booking-intro">
        <div>
          <CalendarOutlined />
          <strong>可视化排期</strong>
          <span>在同一天内拖选时间，或拖动本人预约进行改期</span>
        </div>
        <Space wrap>
          <Tag color="blue">蓝色 · 本人/可管理预约</Tag>
          <Tag>灰色 · 已占用</Tag>
          <Tag color="gold">学生改期后重新审批</Tag>
        </Space>
      </div>
      {error && (
        <Alert
          type="error"
          closable
          onClose={() => setError("")}
          message={error}
          style={{ marginBottom: 16 }}
        />
      )}
      <Card
        title="设备预约周历"
        extra={
          <Select
            aria-label="选择预约设备"
            showSearch
            optionFilterProp="label"
            style={{ width: 280, maxWidth: "100%" }}
            placeholder="选择设备查看可用时段"
            value={eq || undefined}
            options={deviceOptions}
            onChange={(id) => {
              setEq(id);
              setError("");
            }}
          />
        }
      >
        <State resource={devices}>
          {!eq ? (
            <div className="booking-empty">
              <CalendarOutlined />
              <h3>先选择一台设备</h3>
              <p>可查看开放时段、拖选申请，并管理自己的预约。</p>
              <Link to="/equipment">浏览学生设备资源 →</Link>
            </div>
          ) : (
            <>
              <div className="calendar-toolbar">
                <Space>
                  <Button
                    aria-label="上一周"
                    icon={<LeftOutlined />}
                    onClick={() => setAnchor(anchor.subtract(1, "week"))}
                  />
                  <Button onClick={() => setAnchor(dayjs().tz(tz))}>
                    本周
                  </Button>
                  <Button
                    aria-label="下一周"
                    icon={<RightOutlined />}
                    onClick={() => setAnchor(anchor.add(1, "week"))}
                  />
                  <DatePicker
                    value={anchor}
                    onChange={(v) => {
                      if (v) setAnchor(v);
                    }}
                  />
                </Space>
                <span className="muted small">
                  {detail.data?.lab.name} · {h.start}–{h.end} · {tz}
                </span>
              </div>
              <State resource={detail}>
                <State resource={availability}>
                  <div className="booking-scroll">
                    <div
                      className="booking-grid"
                      style={{
                        gridTemplateRows: `44px repeat(${slots.length},28px)`,
                      }}
                      onDragOver={(e) => e.preventDefault()}
                      onDrop={(e) => {
                        e.preventDefault();
                        const target = (
                          e.target as HTMLElement
                        ).closest<HTMLElement>("[data-slot-minute]");
                        const b =
                          native.current ||
                          records.find(
                            (r: any) =>
                              r.id === e.dataTransfer.getData("reservation"),
                          );
                        if (target && b?.can_edit)
                          openMove(
                            b,
                            target.dataset.slotDate!,
                            Number(target.dataset.slotMinute),
                          );
                        setMoving(null);
                      }}
                    >
                      <div className="calendar-corner">
                        {tz === "Asia/Shanghai" ? "北京时间" : tz}
                      </div>
                      {days.map((d, i) => (
                        <div
                          className={`calendar-day ${d.isSame(dayjs().tz(tz), "day") ? "today" : ""}`}
                          style={{ gridColumn: i + 2, gridRow: 1 }}
                          key={d.format("YYYY-MM-DD")}
                        >
                          <small>
                            {
                              [
                                "周一",
                                "周二",
                                "周三",
                                "周四",
                                "周五",
                                "周六",
                                "周日",
                              ][i]
                            }
                          </small>
                          <strong>{d.format("MM / DD")}</strong>
                        </div>
                      ))}
                      {slots.map((minute, row) => (
                        <React.Fragment key={minute}>
                          <div
                            className="calendar-time"
                            style={{ gridRow: row + 2, gridColumn: 1 }}
                          >
                            {minute % 60 === 0 ? time(minute) : ""}
                          </div>
                          {days.map((d, col) => {
                            const day = d.format("YYYY-MM-DD");
                            const selected =
                              selection?.day === day &&
                              minute >=
                                Math.min(selection.start, selection.end) &&
                              minute <=
                                Math.max(selection.start, selection.end);
                            return (
                              <div
                                key={day}
                                data-slot-date={day}
                                data-slot-minute={minute}
                                role="button"
                                tabIndex={0}
                                aria-label={`${day} ${time(minute)} 选择预约时间`}
                                className={`booking-cell ${minute % 60 === 0 ? "hour-start" : ""} ${selected ? "cell-selected" : ""}`}
                                style={{
                                  gridRow: row + 2,
                                  gridColumn: col + 2,
                                }}
                                onPointerDown={(e) => {
                                  if (e.button !== 0) return;
                                  e.preventDefault();
                                  pointer.current = {
                                    kind: "select",
                                    day,
                                    start: minute,
                                    end: minute,
                                  };
                                  setSelection({ ...pointer.current });
                                  e.currentTarget.setPointerCapture(
                                    e.pointerId,
                                  );
                                }}
                                onKeyDown={(e) => {
                                  if (e.key === "Enter" || e.key === " ") {
                                    e.preventDefault();
                                    openCreate(day, minute, minute + 30);
                                  }
                                }}
                              />
                            );
                          })}
                        </React.Fragment>
                      ))}
                      {records.map((b: any) => {
                        const a = dayjs(b.start_at).tz(tz),
                          end = dayjs(b.end_at).tz(tz),
                          col = days.findIndex((d) => d.isSame(a, "day"));
                        if (col < 0) return null;
                        const min = a.hour() * 60 + a.minute(),
                          duration = end.diff(a, "minute"),
                          can =
                            b.can_edit &&
                            a.isAfter(dayjs()) &&
                            ["PENDING", "APPROVED"].includes(b.status);
                        return (
                          <article
                            key={b.id || b.start_at + b.end_at}
                            data-slot-date={a.format("YYYY-MM-DD")}
                            data-slot-minute={min}
                            data-booking-id={b.id}
                            aria-label={"预约 " + (b.purpose || "已占用时段")}
                            className={`reservation-block ${b.can_edit ? "own-booking" : "other-booking"} ${moving === b.id ? "booking-moving" : ""}`}
                            style={{
                              gridColumn: col + 2,
                              gridRow: `${Math.floor((min - first) / 30) + 2}/span ${Math.max(1, Math.ceil(duration / 30))}`,
                            }}
                            draggable={can}
                            onDragStart={(e) => {
                              native.current = b;
                              e.dataTransfer.setData("reservation", b.id);
                              e.dataTransfer.setData("text/plain", b.id);
                              e.dataTransfer.effectAllowed = "move";
                              setMoving(b.id);
                            }}
                            onDragEnd={() => {
                              native.current = null;
                              setMoving(null);
                            }}
                          >
                            <div className="reservation-block-top">
                              {can && (
                                <button
                                  className="reservation-handle"
                                  aria-label={"拖动预约 " + b.purpose}
                                  onPointerDown={(e) => {
                                    e.preventDefault();
                                    e.stopPropagation();
                                    pointer.current = {
                                      kind: "move",
                                      booking: b,
                                      x: e.clientX,
                                      y: e.clientY,
                                      moved: false,
                                    };
                                    e.currentTarget.setPointerCapture(
                                      e.pointerId,
                                    );
                                  }}
                                >
                                  <HolderOutlined />
                                </button>
                              )}
                              <b>
                                {a.format("HH:mm")}–{end.format("HH:mm")}
                              </b>
                            </div>
                            <span>
                              {b.can_edit ? b.purpose : "其他用户预约"}
                            </span>
                            <small>
                              {b.status === "PENDING"
                                ? "待审批"
                                : b.status === "APPROVED"
                                  ? "已批准"
                                  : "使用中"}
                            </small>
                          </article>
                        );
                      })}
                    </div>
                  </div>
                  <p className="muted small calendar-tip">
                    拖选空白格提交申请；拖动预约卡片或手柄调整时间。操作需确认后保存，冲突时原预约保持不变。
                  </p>
                </State>
              </State>
            </>
          )}
        </State>
      </Card>
      <Card
        title={user.role === "ADMIN" ? "预约申请与审批" : "我的预约记录"}
        extra={<Button onClick={refresh}>刷新记录</Button>}
      >
        <State resource={r}>
          <Table
            rowKey="id"
            scroll={{ x: 850 }}
            dataSource={r.data?.data}
            pagination={{
              current: page,
              pageSize: 20,
              total: r.data?.pagination.total,
              onChange: setPage,
            }}
            columns={[
              {
                title: "设备",
                dataIndex: "equipment_id",
                render: (id: string) =>
                  devices.data?.data.find((e: any) => e.id === id)?.name ||
                  (detail.data?.id === id && detail.data.name) ||
                  "设备档案",
              },
              {
                title: "时间",
                render: (_: any, b: any) => (
                  <>
                    {date(b.start_at)}
                    <div className="muted small">至 {date(b.end_at)}</div>
                  </>
                ),
              },
              { title: "使用目的", dataIndex: "purpose" },
              {
                title: "状态",
                dataIndex: "status",
                render: (s: string) => <Status value={s} />,
              },
              {
                title: "来源",
                dataIndex: "source",
                render: (s: string) => (
                  <Tag>{s === "DEMO" ? "DEMO 教学样本" : "用户申请"}</Tag>
                ),
              },
              {
                title: "操作",
                render: (_: any, b: any) => (
                  <Space wrap>
                    {user.role === "ADMIN" &&
                      b.status === "PENDING" &&
                      ["approve", "reject"].map((a) => (
                        <Button
                          key={a}
                          onClick={() =>
                            action(() => post(`/reservations/${b.id}/${a}`))
                          }
                        >
                          {a === "approve" ? "批准" : "拒绝"}
                        </Button>
                      ))}
                    {["PENDING", "APPROVED"].includes(b.status) && (
                      <>
                        <Button
                          onClick={() => {
                            setEq(b.equipment_id);
                            setDialog({
                              mode: "move",
                              booking: b,
                              initial: {
                                start_at: dayjs(b.start_at)
                                  .tz(tz)
                                  .format("YYYY-MM-DDTHH:mm"),
                                end_at: dayjs(b.end_at)
                                  .tz(tz)
                                  .format("YYYY-MM-DDTHH:mm"),
                                purpose: b.purpose,
                              },
                            });
                          }}
                        >
                          改期
                        </Button>
                        <Button
                          danger
                          onClick={() =>
                            action(() => post(`/reservations/${b.id}/cancel`))
                          }
                        >
                          取消
                        </Button>
                      </>
                    )}
                  </Space>
                ),
              },
            ]}
          />
        </State>
      </Card>
      {dialog && (
        <ActionForm
          key={dialog.mode + (dialog.booking?.id || "new")}
          trigger={false}
          open
          onOpenChange={(open) => {
            if (!open) setDialog(null);
          }}
          title={dialog.mode === "move" ? "调整预约时间" : "申请预约"}
          description={
            dialog.mode === "move"
              ? "确认新的起止时间后保存。学生调整已批准预约后，将重新进入待审批状态。"
              : `时间按 ${tz} 解释，请在实验室开放时间内提交。`
          }
          fields={fields}
          initial={dialog.initial}
          onSubmit={async (v) => {
            const body = {
              ...v,
              equipment_id:
                dialog.mode === "move"
                  ? dialog.booking.equipment_id
                  : v.equipment_id,
              start_at: dayjs.tz(v.start_at, tz).toISOString(),
              end_at: dayjs.tz(v.end_at, tz).toISOString(),
            };
            if (dialog.mode === "move")
              await patch("/reservations/" + dialog.booking.id, {
                ...body,
                expected_version: dialog.booking.version,
              });
            else await post("/reservations", body, true);
            setEq(body.equipment_id);
            setAnchor(dayjs(body.start_at).tz(tz));
            await refresh();
          }}
        />
      )}
    </>
  );
}

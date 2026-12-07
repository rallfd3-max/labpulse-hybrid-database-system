import React, { useEffect, useRef, useState } from "react";
import { Alert, Button, Select, Space, Tag } from "antd";
import { HolderOutlined, ArrowRightOutlined } from "@ant-design/icons";
import { Link } from "react-router-dom";
import { ActionForm, State, Status, options } from "./components";
import { post, date } from "./api";

const STATES = [
  "NEW",
  "ASSIGNED",
  "IN_PROGRESS",
  "VERIFY",
  "RESOLVED",
  "CLOSED",
];
const NAMES: Record<string, string> = {
  NEW: "新工单",
  ASSIGNED: "已指派",
  IN_PROGRESS: "维修中",
  VERIFY: "待验证",
  RESOLVED: "已解决",
  CLOSED: "已关闭",
};
const FLOW: Record<string, string[]> = {
  NEW: ["ASSIGNED"],
  ASSIGNED: ["IN_PROGRESS"],
  IN_PROGRESS: ["VERIFY"],
  VERIFY: ["IN_PROGRESS", "RESOLVED"],
  RESOLVED: ["CLOSED"],
  CLOSED: [],
};
export function targets(ticket: any, role: string) {
  return (FLOW[ticket.status] || []).filter(
    (s) => role === "ADMIN" || !["ASSIGNED", "RESOLVED", "CLOSED"].includes(s),
  );
}

export default function WorkOrderBoard({
  resource,
  people,
  user,
  onChanged,
}: {
  resource: any;
  people: any[];
  user: any;
  onChanged: () => unknown;
}) {
  const [active, setActive] = useState<string | null>(null),
    [hover, setHover] = useState<string | null>(null),
    [prompt, setPrompt] = useState<any>(null),
    [busy, setBusy] = useState<string | null>(null),
    [error, setError] = useState<any>(null);
  const native = useRef<any>(null),
    pointer = useRef<any>(null),
    suppressClick = useRef(false),
    moveRef = useRef<(t: any, s: string) => void>(() => {});
  const perform = async (t: any, target: string, values: any = {}) => {
    setBusy(t.id);
    setError(null);
    try {
      await post(`/maintenance/tickets/${t.id}/transition`, {
        target_status: target,
        expected_version: t.version,
        note: "看板状态调整",
        ...values,
      });
      await onChanged();
    } catch (e) {
      await resource.reload();
      const message = e instanceof Error ? e.message : "移动失败";
      setError({ message, ticket: t });
      throw e;
    } finally {
      setBusy(null);
    }
  };
  const requestMove = (t: any, target: string) => {
    if (t.status === target) return;
    if (!targets(t, user.role).includes(target)) {
      setError({
        message: `不能从“${NAMES[t.status]}”直接移至“${NAMES[target]}”，请按照维修流程及当前角色权限操作。`,
        ticket: t,
      });
      return;
    }
    if (["ASSIGNED", "VERIFY"].includes(target)) {
      setPrompt({ ticket: t, target });
      return;
    }
    perform(t, target).catch(() => {});
  };
  moveRef.current = requestMove;
  useEffect(() => {
    const move = (e: PointerEvent) => {
      const p = pointer.current;
      if (!p) return;
      if (Math.hypot(e.clientX - p.x, e.clientY - p.y) > 7) {
        p.moved = true;
        setActive(p.ticket.id);
        setHover(
          document
            .elementFromPoint(e.clientX, e.clientY)
            ?.closest<HTMLElement>("[data-ticket-status]")?.dataset
            .ticketStatus || null,
        );
      }
    };
    const finish = (e: PointerEvent) => {
      const p = pointer.current;
      if (!p) return;
      pointer.current = null;
      setActive(null);
      setHover(null);
      if (p.moved) {
        suppressClick.current = true;
        const status = document
          .elementFromPoint(e.clientX, e.clientY)
          ?.closest<HTMLElement>("[data-ticket-status]")?.dataset.ticketStatus;
        if (status) moveRef.current(p.ticket, status);
      }
    };
    const cancel = () => {
      pointer.current = null;
      setActive(null);
      setHover(null);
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
  const activeTicket = resource.data?.data.find((t: any) => t.id === active);
  return (
    <>
      {error && (
        <Alert
          type="error"
          showIcon
          closable
          onClose={() => setError(null)}
          message="工单未移动，原状态已保留"
          description={error.message}
          action={
            <Link to={"/maintenance/" + error.ticket.id}>打开工单 →</Link>
          }
          style={{ marginBottom: 16 }}
        />
      )}
      <div className="board-help">
        <HolderOutlined />{" "}
        拖动卡片左上角手柄至高亮列，也可用“移动到”操作。指派与验证会自动打开补充表单。
      </div>
      <State resource={resource}>
        <div className="kanban">
          {STATES.map((status) => {
            const allowed =
              activeTicket && targets(activeTicket, user.role).includes(status);
            return (
              <div
                key={status}
                data-ticket-status={status}
                className={`lane lane-${status} ${active ? (allowed ? "drop-allowed" : "drop-blocked") : ""} ${hover === status ? "drop-hover" : ""}`}
                onDragOver={(e) => {
                  e.preventDefault();
                  setHover(status);
                  e.dataTransfer.dropEffect = allowed ? "move" : "none";
                }}
                onDrop={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  const t =
                    native.current ||
                    resource.data?.data.find(
                      (t: any) => t.id === e.dataTransfer.getData("text/plain"),
                    );
                  setActive(null);
                  setHover(null);
                  if (t) requestMove(t, status);
                }}
              >
                <div className="lane-title">
                  <i />
                  <span className="lane-name">
                    {NAMES[status]}
                    <small>{status}</small>
                  </span>
                  <span>
                    {resource.data?.data.filter((t: any) => t.status === status)
                      .length || 0}
                  </span>
                </div>
                {resource.data?.data
                  .filter((t: any) => t.status === status)
                  .map((t: any) => (
                    <article
                      key={t.id}
                      className={`work-card ${active === t.id ? "card-dragging" : ""}`}
                      draggable={!busy && targets(t, user.role).length > 0}
                      onPointerDown={(e) => {
                        suppressClick.current = false;
                        if (
                          e.button !== 0 ||
                          busy ||
                          !targets(t, user.role).length ||
                          (e.target as HTMLElement).closest(
                            "button,input,.ant-select",
                          )
                        )
                          return;
                        e.preventDefault();
                        pointer.current = {
                          ticket: t,
                          x: e.clientX,
                          y: e.clientY,
                          moved: false,
                        };
                        e.currentTarget.setPointerCapture(e.pointerId);
                        setError(null);
                      }}
                      onClickCapture={(e) => {
                        if (suppressClick.current) {
                          e.preventDefault();
                          e.stopPropagation();
                          suppressClick.current = false;
                        }
                      }}
                      onDragStart={(e) => {
                        native.current = t;
                        e.dataTransfer.setData("text/plain", t.id);
                        e.dataTransfer.setData("ticket", t.id);
                        e.dataTransfer.effectAllowed = "move";
                        setActive(t.id);
                        setError(null);
                      }}
                      onDragEnd={() => {
                        native.current = null;
                        setActive(null);
                        setHover(null);
                      }}
                    >
                      <div className="work-card-top">
                        <button
                          className="drag-handle"
                          aria-label={"拖动工单 " + t.title}
                          title="按住并拖动工单"
                          draggable={false}
                          disabled={!!busy || !targets(t, user.role).length}
                          onPointerDown={(e) => {
                            if (e.button !== 0) return;
                            e.preventDefault();
                            e.stopPropagation();
                            pointer.current = {
                              ticket: t,
                              x: e.clientX,
                              y: e.clientY,
                              moved: false,
                            };
                            e.currentTarget.setPointerCapture(e.pointerId);
                            setError(null);
                          }}
                        >
                          <HolderOutlined />
                        </button>
                        <small>WO-{t.id.slice(0, 8)}</small>
                        <Status value={t.severity} />
                      </div>
                      <Link draggable={false} to={"/maintenance/" + t.id}>
                        <h3>{t.title}</h3>
                      </Link>
                      <p className="muted small">
                        {t.description || "手动维修任务"}
                      </p>
                      <div className="muted small">
                        {date(t.created_at)} · v{t.version}
                      </div>
                      <div className="work-actions">
                        {targets(t, user.role).length > 0 && (
                          <>
                            <Button
                              size="small"
                              loading={busy === t.id}
                              disabled={!!busy && busy !== t.id}
                              onClick={() =>
                                requestMove(t, targets(t, user.role)[0])
                              }
                            >
                              {t.status === "NEW"
                                ? "指派任务"
                                : t.status === "IN_PROGRESS"
                                  ? "提交维修验证"
                                  : t.status === "VERIFY" &&
                                      user.role === "ADMIN"
                                    ? "退回维修"
                                    : t.status === "RESOLVED"
                                      ? "审核关闭"
                                      : "开始维修"}{" "}
                              <ArrowRightOutlined />
                            </Button>
                            <Select<string>
                              aria-label={"移动工单 " + t.title}
                              size="small"
                              value={undefined}
                              placeholder="移动到…"
                              disabled={!!busy}
                              options={targets(t, user.role).map((value) => ({
                                value,
                                label: NAMES[value],
                              }))}
                              onChange={(target) => requestMove(t, target)}
                              style={{ width: "100%", marginTop: 8 }}
                            />
                          </>
                        )}
                      </div>
                    </article>
                  ))}
                {!resource.data?.data.some((t: any) => t.status === status) && (
                  <div className="lane-empty">
                    {active && allowed ? "松开放入此列" : "暂无工单"}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </State>
      {prompt && (
        <ActionForm
          key={prompt.ticket.id + prompt.target}
          trigger={false}
          open
          onOpenChange={(open) => {
            if (!open) setPrompt(null);
          }}
          title={prompt.target === "ASSIGNED" ? "指派任务" : "提交维修验证"}
          fields={
            prompt.target === "ASSIGNED"
              ? [
                  {
                    name: "assignee_id",
                    label: "维修人员",
                    type: "select",
                    options: people.map((p) => ({
                      label: p.display_name,
                      value: p.user_id,
                    })),
                  },
                  { name: "note", label: "指派说明", required: false },
                ]
              : [
                  {
                    name: "note",
                    label: "维修结果与解决方案",
                    type: "textarea",
                  },
                  { name: "fault_cause", label: "故障原因" },
                ]
          }
          onSubmit={(values) => perform(prompt.ticket, prompt.target, values)}
        />
      )}
    </>
  );
}

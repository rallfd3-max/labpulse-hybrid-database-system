import React, { useState } from "react";
import { Link } from "react-router-dom";
import {
  Button,
  Card,
  Input,
  Pagination,
  Select,
  Space,
  Switch,
  Tag,
  Empty,
} from "antd";
import {
  PrinterOutlined,
  ToolOutlined,
  ExperimentOutlined,
  RobotOutlined,
  ScanOutlined,
  ThunderboltOutlined,
  ArrowRightOutlined,
  EnvironmentOutlined,
  CalendarOutlined,
  AppstoreOutlined,
} from "@ant-design/icons";
import { Heading, Metric, State, Status, useResource } from "./components";
import { useAuth } from "./main";
const icons: Record<string, React.ReactNode> = {
  增材制造: <PrinterOutlined />,
  数控加工: <ToolOutlined />,
  激光与制作: <ThunderboltOutlined />,
  电子与嵌入式: <ExperimentOutlined />,
  测量与检测: <ScanOutlined />,
  机器人与自动化: <RobotOutlined />,
};

export default function StudentCatalog() {
  const { user } = useAuth();
  const [q, setQ] = useState(""),
    [category, setCategory] = useState(""),
    [page, setPage] = useState(1),
    [bookable, setBookable] = useState(true);
  const meta = useResource("/catalog/metadata", 15000),
    labs = useResource("/labs");
  const r = useResource(
    `/equipment?student_only=true&page=${page}&page_size=12&q=${encodeURIComponent(q)}${category ? "&category=" + encodeURIComponent(category) : ""}&bookable=${bookable}`,
  );
  return (
    <>
      <div className="catalog-hero">
        <div>
          <span className="eyebrow">LABPULSE / STUDENT MAKERSPACE</span>
          <h1>把想法，做成实物。</h1>
          <p>
            3D 打印、数控加工、电子制作与机器人实训。
            <br />
            找到合适的设备，为你的下一次创造预留时间。
          </p>
          <Space>
            <Link to="/reservations">
              <Button type="primary" size="large" icon={<CalendarOutlined />}>
                查看我的预约
              </Button>
            </Link>
            {user.role === "ADMIN" && (
              <Link to="/equipment">
                <Button size="large">返回资产管理</Button>
              </Link>
            )}
          </Space>
        </div>
        <div className="catalog-hero-mark">
          <PrinterOutlined />
          <div>
            <strong>DESIGN → MAKE → LEARN</strong>
            <span>共享资源 · 课程实践 · 项目探索</span>
          </div>
        </div>
      </div>
      <State resource={meta}>
        <div className="metrics three catalog-metrics">
          <Metric
            label="学生开放资源"
            value={meta.data?.total}
            note="支持课程实训与项目制作"
          />
          <Metric
            label="当前可预约"
            value={meta.data?.bookable}
            note="可用 / 使用中且实验室开放"
          />
          <Metric
            label="实践空间"
            value={meta.data?.laboratories}
            note="连接不同专业的教学实验室"
          />
        </div>
      </State>
      <div className="resource-section-title">
        <div>
          <span className="eyebrow">EXPLORE RESOURCES</span>
          <h2>为每一种创意，找到工具</h2>
        </div>
        <span className="muted">
          {r.data?.pagination.total ?? "—"} 项符合筛选条件的资源
        </span>
      </div>
      <div className="catalog-controls">
        <Input.Search
          aria-label="搜索设备"
          placeholder="搜索 3D 打印、车床、数控、示波器…"
          allowClear
          onSearch={(value) => {
            setQ(value);
            setPage(1);
          }}
        />
        <Space>
          <Switch
            checked={bookable}
            onChange={(v) => {
              setBookable(v);
              setPage(1);
            }}
          />
          <span>仅看可预约</span>
        </Space>
      </div>
      <div className="category-tabs">
        <Button
          type={!category ? "primary" : "default"}
          onClick={() => {
            setCategory("");
            setPage(1);
          }}
          icon={<AppstoreOutlined />}
        >
          全部资源
        </Button>
        {meta.data?.categories.map((c: any) => (
          <Button
            key={c.name}
            type={category === c.name ? "primary" : "default"}
            icon={icons[c.name]}
            onClick={() => {
              setCategory(c.name);
              setPage(1);
            }}
          >
            {c.name}
            <small>{c.total}</small>
          </Button>
        ))}
      </div>
      <State resource={r}>
        {!r.data?.data.length ? (
          <Card>
            <Empty description="没有符合条件的设备，试试其他分类或关闭“仅看可预约”" />
          </Card>
        ) : (
          <div className="equipment-resource-grid">
            {r.data?.data.map((e: any) => {
              const can = ["AVAILABLE", "IN_USE"].includes(e.status);
              const lab = labs.data?.data.find((l: any) => l.id === e.lab_id);
              return (
                <article key={e.id} className="equipment-resource-card">
                  <div
                    className={
                      "resource-art category-" +
                      (e.category === "增材制造"
                        ? "print"
                        : e.category === "数控加工"
                          ? "cnc"
                          : e.category === "机器人与自动化"
                            ? "robot"
                            : "lab")
                    }
                  >
                    <div className="resource-blueprint" />
                    <span className="resource-art-icon">
                      {icons[e.category] || <ExperimentOutlined />}
                    </span>
                    <Tag>{e.category}</Tag>
                    <span className="resource-art-label">
                      TEACHING EQUIPMENT
                    </span>
                  </div>
                  <div className="resource-card-body">
                    <div className="resource-card-code">
                      {e.asset_code}
                      <span
                        className={can ? "available-dot" : "unavailable-dot"}
                      >
                        {can ? "可预约" : "暂不可预约"}
                      </span>
                    </div>
                    <Link to={"/equipment/" + e.id}>
                      <h3>{e.name}</h3>
                    </Link>
                    <p className="resource-description">
                      {e.usage_notes ||
                        "共享教学设备，支持课程实训与项目设计。设备运行数据为明确标识的教学模拟。"}
                    </p>
                    <div className="resource-location">
                      <EnvironmentOutlined />
                      {lab?.name || "实验室"} · {lab?.room || "—"}
                    </div>
                    <div className="resource-card-footer">
                      <span>
                        <b>{e.rated_power}</b> W <small>额定功率</small>
                      </span>
                      {can ? (
                        <Link to={"/reservations?equipment=" + e.id}>
                          <Button type="primary">
                            预约设备 <ArrowRightOutlined />
                          </Button>
                        </Link>
                      ) : (
                        <Status value={e.status} />
                      )}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
        <Pagination
          current={page}
          pageSize={12}
          total={r.data?.pagination.total}
          onChange={setPage}
          showSizeChanger={false}
          style={{ margin: "28px 0", textAlign: "center" }}
        />
      </State>
      <div className="catalog-note">
        <ExperimentOutlined /> 设备目录与遥测为 DEMO / SIMULATED
        教学资源。机床、激光等设备按实验室说明由教师指导，预约须通过既有审批流程。
      </div>
    </>
  );
}

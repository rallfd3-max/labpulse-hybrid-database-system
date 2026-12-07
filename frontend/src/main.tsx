import React, {
  createContext,
  useContext,
  useState,
  lazy,
  Suspense,
} from "react";
import ReactDOM from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  NavLink,
  useLocation,
  useNavigate,
  Outlet,
} from "react-router-dom";
import {
  ConfigProvider,
  App as AntApp,
  theme,
  Button,
  Form,
  Input,
  Alert,
  Tag,
  Avatar,
} from "antd";
import {
  DashboardOutlined,
  ExperimentOutlined,
  CalendarOutlined,
  AlertOutlined,
  ToolOutlined,
  TeamOutlined,
  ApartmentOutlined,
  BarChartOutlined,
  LogoutOutlined,
  UserOutlined,
} from "@ant-design/icons";
import { api, post } from "./api";
import { useResource } from "./components";
const Dashboard = lazy(() =>
  import("./pages").then((m) => ({ default: m.Dashboard })),
);
const EquipmentPage = lazy(() =>
  import("./pages").then((m) => ({ default: m.EquipmentPage })),
);
const EquipmentDetail = lazy(() =>
  import("./pages").then((m) => ({ default: m.EquipmentDetail })),
);
const Reservations = lazy(() =>
  import("./pages").then((m) => ({ default: m.Reservations })),
);
const Alerts = lazy(() =>
  import("./pages").then((m) => ({ default: m.Alerts })),
);
const AdminPage = lazy(() =>
  import("./pages").then((m) => ({ default: m.AdminPage })),
);
const Profile = lazy(() =>
  import("./pages").then((m) => ({ default: m.Profile })),
);
const MaintenanceList = lazy(() =>
  import("./pages").then((m) => ({ default: m.MaintenanceList })),
);
const TicketDetail = lazy(() =>
  import("./pages").then((m) => ({ default: m.TicketDetail })),
);
const MaintenanceCenter = lazy(() =>
  import("./operations").then((m) => ({ default: m.MaintenanceCenter })),
);
const AssetHealth = lazy(() =>
  import("./operations").then((m) => ({ default: m.AssetHealth })),
);
const Analytics = lazy(() => import("./Analytics"));
import "./style.css";
import "./experience-v2.css";
import zhCN from "antd/locale/zh_CN";
import dayjs from "dayjs";
import "dayjs/locale/zh-cn";
dayjs.locale("zh-cn");

const Auth = createContext<any>(null);
export const useAuth = () => useContext(Auth);
function Login() {
  const { setUser } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  return (
    <div className="login">
      <div className="login-brand">
        <div className="brand">◈ LabPulse</div>
        <span className="pill">CONNECTED LABORATORIES</span>
        <h1>
          让每台设备
          <br />
          保持最佳脉搏。
        </h1>
        <p>
          设备共享、实时洞察、协同运维。
          <br />
          从一条传感器数据，到一次完整的维修闭环。
        </p>
        <div className="signal">▁▂▅▂▁▃▇▂▁▂▅▂▁</div>
        <div className="login-foot">
          POSTGRESQL · MONGODB · REDIS
          <br />
          教学平台 · 遥测来源 SIMULATED
        </div>
      </div>
      <div className="login-form">
        <span className="eyebrow">WELCOME TO LABPULSE</span>
        <h2>欢迎回来</h2>
        <p className="muted">登录您的实验室工作空间</p>
        {error && <Alert type="error" message={error} showIcon />}
        <Form
          layout="vertical"
          onFinish={async (v) => {
            setBusy(true);
            try {
              const r = await post("/auth/login", v);
              sessionStorage.setItem("labpulse-token", r.access_token);
              setUser(r.user);
              navigate(
                r.user.role === "TECHNICIAN"
                  ? "/maintenance-center"
                  : "/dashboard",
              );
            } catch (e) {
              setError((e as Error).message);
            } finally {
              setBusy(false);
            }
          }}
        >
          <Form.Item
            label="用户名 / 邮箱"
            name="username"
            rules={[{ required: true, message: "请输入用户名" }]}
          >
            <Input size="large" autoComplete="username" />
          </Form.Item>
          <Form.Item
            label="密码"
            name="password"
            rules={[{ required: true, message: "请输入密码" }]}
          >
            <Input.Password size="large" autoComplete="current-password" />
          </Form.Item>
          <Button
            type="primary"
            block
            htmlType="submit"
            size="large"
            loading={busy}
          >
            登录工作空间 →
          </Button>
        </Form>
        <p className="muted small">
          本地演示账号：admin / technician / student
          <br />
          密码由部署时 DEMO_PASSWORD 配置。
        </p>
      </div>
    </div>
  );
}
function Guard({ roles }: { roles?: string[] }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="boot">正在连接 LabPulse…</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role))
    return (
      <Alert
        className="denied"
        type="error"
        message="无权限访问"
        description="当前角色没有此页面的访问权限。"
      />
    );
  return <Outlet />;
}
const links = [
  ["/dashboard", "运营总览", DashboardOutlined],
  ["/equipment", "设备资产", ExperimentOutlined],
  ["/reservations", "设备预约", CalendarOutlined],
  ["/alerts", "智能预警", AlertOutlined],
  ["/maintenance", "维修工单", ToolOutlined],
  ["/maintenance-center", "维修运营中心", ApartmentOutlined],
  ["/analytics", "数据分析", BarChartOutlined],
  ["/labs", "实验室管理", ExperimentOutlined],
  ["/users", "用户与权限", TeamOutlined],
  ["/profile", "个人中心", UserOutlined],
] as const;
function Shell() {
  const { user, setUser } = useAuth();
  const location = useLocation(),
    nav = useNavigate();
  const dark =
    location.pathname.includes("/health") ||
    location.pathname.startsWith("/maintenance-center");
  const ready = useResource("/ready", 30000);
  const [collapsed, setCollapsed] = useState(false);
  return (
    <ConfigProvider
      theme={{
        algorithm: dark ? theme.darkAlgorithm : theme.defaultAlgorithm,
        token: {
          colorPrimary: dark ? "#27c99a" : "#3976e8",
          borderRadius: 10,
          fontFamily: 'Inter, "Microsoft YaHei", sans-serif',
          ...(dark
            ? {
                colorBgContainer: "#111c2d",
                colorBgLayout: "#0a1220",
                colorBorderSecondary: "#26354b",
              }
            : {}),
        },
      }}
    >
      <div
        className={`shell ${dark ? "dark" : ""} ${collapsed ? "collapsed" : ""}`}
      >
        <aside>
          <NavLink className="brand" to="/dashboard">
            ◈ <span>LabPulse</span>
          </NavLink>
          <div className="nav-label">WORKSPACE / 实验室运维</div>
          <nav>
            {links
              .filter(
                ([path]) =>
                  user.role === "ADMIN" ||
                  (user.role === "STUDENT"
                    ? [
                        "/dashboard",
                        "/equipment",
                        "/reservations",
                        "/profile",
                      ].includes(path)
                    : ![
                        "/users",
                        "/labs",
                        "/analytics",
                        "/reservations",
                      ].includes(path)),
              )
              .map(([path, label, Icon]) => (
                <NavLink
                  key={path}
                  to={path}
                  aria-label={label}
                  title={label}
                  className={({ isActive }) => (isActive ? "active" : "")}
                >
                  <Icon />
                  <span>{label}</span>
                </NavLink>
              ))}
          </nav>
          <div className="connection">
            <div className="nav-label">SERVICE STATUS</div>
            {["postgres", "mongo", "redis"].map((k) => (
              <div key={k}>
                <i className={ready.data?.[k] === "UP" ? "up" : "down"} />
                <span>
                  {k} · {ready.data?.[k] || "检查中"}
                </span>
              </div>
            ))}
          </div>
          <div className="identity">
            <Avatar>{user.display_name[0]}</Avatar>
            <span>
              {user.display_name}
              <small>{user.role} · DEMO</small>
            </span>
          </div>
        </aside>
        <div className="workspace">
          <header>
            <Button
              type="text"
              onClick={() => setCollapsed(!collapsed)}
              aria-label="切换导航"
            >
              ☰
            </Button>
            <div className="breadcrumb">
              LABPULSE{" "}
              <span>
                /{" "}
                {links.find(([p]) => location.pathname === p)?.[1] ||
                  "资产与运维详情"}
              </span>
            </div>
            <div className="header-right">
              <Tag color="cyan">SIMULATED 遥测</Tag>
              <Button
                icon={<LogoutOutlined />}
                onClick={async () => {
                  try {
                    await post("/auth/logout");
                  } finally {
                    sessionStorage.removeItem("labpulse-token");
                    setUser(null);
                    nav("/login");
                  }
                }}
              >
                退出
              </Button>
            </div>
          </header>
          <main>
            <Outlet />
          </main>
          <footer>
            LabPulse · 混合数据库实验室平台{" "}
            <span>规则驱动分析 · 需人工确认</span>
          </footer>
        </div>
      </div>
    </ConfigProvider>
  );
}
function Root() {
  const auth = useResource("/auth/me");
  const [override, setOverride] = useState<any>(undefined);
  const user = override === undefined ? auth.data : override;
  return (
    <Auth.Provider
      value={{
        user,
        setUser: setOverride,
        loading: auth.loading && override === undefined,
      }}
    >
      <ConfigProvider
        locale={zhCN}
        theme={{ token: { colorPrimary: "#3976e8", borderRadius: 10 } }}
      >
        <AntApp>
          <Suspense fallback={<div className="boot">正在加载工作空间…</div>}>
            <Routes>
              <Route path="/login" element={<Login />} />
              <Route element={<Guard />}>
                <Route element={<Shell />}>
                  <Route index element={<Navigate to="/dashboard" replace />} />
                  <Route path="/dashboard" element={<Dashboard />} />
                  <Route path="/equipment" element={<EquipmentPage />} />
                  <Route path="/equipment/:id" element={<EquipmentDetail />} />
                  <Route path="/profile" element={<Profile />} />
                  <Route element={<Guard roles={["ADMIN", "STUDENT"]} />}>
                    <Route path="/reservations" element={<Reservations />} />
                  </Route>
                  <Route element={<Guard roles={["ADMIN", "TECHNICIAN"]} />}>
                    <Route
                      path="/maintenance-center"
                      element={<MaintenanceCenter />}
                    />
                    <Route
                      path="/equipment/:id/health"
                      element={<AssetHealth />}
                    />
                    <Route
                      path="/monitoring/:equipmentId"
                      element={<EquipmentDetail monitoring />}
                    />
                    <Route path="/alerts" element={<Alerts />} />
                    <Route path="/maintenance" element={<MaintenanceList />} />
                    <Route path="/maintenance/:id" element={<TicketDetail />} />
                  </Route>
                  <Route element={<Guard roles={["ADMIN"]} />}>
                    <Route path="/labs" element={<AdminPage type="labs" />} />
                    <Route path="/users" element={<AdminPage type="users" />} />
                    <Route path="/analytics" element={<Analytics />} />
                  </Route>
                  <Route
                    path="*"
                    element={<Alert type="warning" message="页面不存在" />}
                  />
                </Route>
              </Route>
            </Routes>
          </Suspense>
        </AntApp>
      </ConfigProvider>
    </Auth.Provider>
  );
}
ReactDOM.createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <Root />
  </BrowserRouter>,
);

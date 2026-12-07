export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
const base = "/api/v1";
const FRIENDLY: Record<string, string> = {
  "Cannot disable own administrator account":
    "不能停用当前登录的管理员账户，请使用其他管理员操作。",
  "Disable or relocate active equipment first":
    "实验室仍有关联的在用设备，请先停用或迁移设备，再停用实验室。",
  "Invalid ticket transition": "工单状态不允许这样变更，请按照维修流程操作。",
  "Version conflict; refresh and retry":
    "工单已被其他操作更新，请关闭弹窗、刷新后重试。",
  "Administrator verification required": "此步骤需要管理员审核。",
  "Only assigned technician may modify this ticket":
    "只能处理指派给自己的工单。",
  "Release reserved parts before closing the ticket":
    "该工单仍有预留备件，请先释放预留，再审核关闭。",
  "Insufficient permission": "当前账号没有此操作权限。",
};
export async function api(path: string, options: RequestInit = {}) {
  const token = sessionStorage.getItem("labpulse-token");
  const response = await fetch(base + path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });
  const value = await response.json().catch(() => null);
  if (!response.ok)
    throw new ApiError(
      response.status,
      FRIENDLY[value?.error?.message] ||
        value?.error?.message ||
        `请求失败 (${response.status})`,
    );
  return value;
}
export const post = (path: string, body: unknown = {}, idempotent = false) =>
  api(path, {
    method: "POST",
    body: JSON.stringify(body),
    headers: idempotent
      ? { "Idempotency-Key": crypto.randomUUID() }
      : undefined,
  });
export const patch = (path: string, body: unknown) =>
  api(path, { method: "PATCH", body: JSON.stringify(body) });
export const fmt = (value: any) =>
  value === null || value === undefined
    ? "—"
    : typeof value === "number"
      ? Number(value.toFixed(2)).toLocaleString()
      : String(value);
export const date = (value?: string) =>
  value ? new Date(value).toLocaleString("zh-CN", { hour12: false }) : "—";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
const base = "/api/v1";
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
      value?.error?.message || `请求失败 (${response.status})`,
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

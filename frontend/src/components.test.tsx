import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, afterEach } from "vitest";
import { cleanup } from "@testing-library/react";
import { App } from "antd";
import { State, ActionForm, Chart, Status } from "./components";
vi.mock("echarts-for-react", () => ({
  default: () => <div data-testid="chart" />,
}));
afterEach(cleanup);

describe("resource states", () => {
  it("renders loading without exposing stale content", () => {
    const { container } = render(
      <State
        resource={{ data: null, error: null, loading: true, reload: vi.fn() }}
      >
        stale
      </State>,
    );
    expect(container.querySelector(".ant-skeleton")).toBeTruthy();
    expect(screen.queryByText("stale")).toBeNull();
  });
  it("shows permissions and retry action", () => {
    const reload = vi.fn();
    render(
      <State
        resource={{
          data: null,
          error: { status: 403, message: "Forbidden" },
          loading: false,
          reload,
        }}
      >
        secret
      </State>,
    );
    expect(screen.getByText("无权限访问")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: /重\s*试/ }));
    expect(reload).toHaveBeenCalledOnce();
    expect(screen.queryByText("secret")).toBeNull();
  });
  it("empty chart does not invent a curve", () => {
    render(
      <Chart
        title="Temperature"
        rows={[]}
        series={[{ key: "temperature", name: "温度" }]}
      />,
    );
    expect(screen.getByText("所选时段暂无数据")).toBeVisible();
    expect(screen.queryByTestId("chart")).toBeNull();
  });
  it("has textual status in addition to color", () => {
    render(<Status value="CRITICAL" />);
    expect(screen.getByText("CRITICAL")).toBeVisible();
  });
});
describe("real action form", () => {
  it("validates required fields and submits values", async () => {
    const save = vi.fn().mockResolvedValue({});
    render(
      <App>
        <ActionForm
          title="创建测试"
          fields={[{ name: "name", label: "名称" }]}
          onSubmit={save}
        />
      </App>,
    );
    fireEvent.click(screen.getByText("创建测试"));
    fireEvent.click(screen.getByText("保 存"));
    await waitFor(() => expect(screen.getByText("请输入名称")).toBeVisible());
    expect(save).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("名称"), {
      target: { value: "压缩机" },
    });
    fireEvent.click(screen.getByText("保 存"));
    await waitFor(() => expect(save).toHaveBeenCalledWith({ name: "压缩机" }));
  });
  it("keeps dialog and exposes API failure", async () => {
    render(
      <App>
        <ActionForm
          title="冲突操作"
          fields={[{ name: "name", label: "名称" }]}
          onSubmit={async () => {
            throw new Error("预约冲突 409");
          }}
        />
      </App>,
    );
    fireEvent.click(screen.getByText("冲突操作"));
    fireEvent.change(screen.getByLabelText("名称"), {
      target: { value: "test" },
    });
    fireEvent.click(screen.getByText("保 存"));
    await waitFor(() => expect(screen.getByText("预约冲突 409")).toBeVisible());
    expect(screen.getByRole("dialog")).toBeVisible();
  });
});

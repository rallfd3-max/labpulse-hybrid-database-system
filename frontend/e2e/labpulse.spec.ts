import { test, expect, Page } from "@playwright/test";

const password = process.env.DEMO_PASSWORD!;
async function login(page: Page, name: string) {
  await page.goto("/login");
  await page.getByLabel("用户名 / 邮箱").fill(name);
  await page.getByLabel("密码", { exact: true }).fill(password);
  await page.getByRole("button", { name: "登录工作空间" }).click();
  await expect(page.locator("aside")).toBeVisible();
}
async function logout(page: Page) {
  await page.getByRole("button", { name: /退出/ }).click();
  await expect(page.getByLabel("用户名 / 邮箱")).toBeVisible();
}
async function option(page: Page, label: string, value: string) {
  await page.getByLabel(label, { exact: true }).click();
  await page.getByLabel(label, { exact: true }).fill(value);
  await page
    .locator(".ant-select-item-option-content")
    .filter({ hasText: value })
    .last()
    .click();
}
async function save(page: Page) {
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: /保\s*存/ }).click();
  await expect(dialog).not.toBeVisible();
}

test("预约→异常→自动工单→指派→领料→维修→审核关闭→健康验证", async ({
  page,
  request,
}) => {
  const unique = Date.now();
  const auth = await request.post("/api/v1/auth/login", {
    data: { username: "admin", password },
  });
  expect(auth.ok()).toBeTruthy();
  const admin = { Authorization: "Bearer " + (await auth.json()).access_token };
  const labs = await (
    await request.get("/api/v1/labs", { headers: admin })
  ).json();
  const equipmentResponse = await request.post("/api/v1/equipment", {
    headers: admin,
    data: {
      name: "E2E 压缩机 " + unique,
      asset_code: "E2E-" + unique,
      lab_id: labs.data[0].id,
      rated_power: 1000,
    },
  });
  expect(equipmentResponse.status()).toBe(201);
  const eq = await equipmentResponse.json();
  const partResponse = await request.post("/api/v1/inventory/parts", {
    headers: admin,
    data: {
      name: "E2E 验证轴承 " + unique,
      sku: "E2E-BRG-" + unique,
      minimum_stock: 2,
      reorder_quantity: 5,
    },
  });
  const part = await partResponse.json();
  expect(
    (
      await request.post("/api/v1/inventory/transactions", {
        headers: { ...admin, "Idempotency-Key": "e2e-stock-" + unique },
        data: {
          spare_part_id: part.id,
          kind: "RECEIPT",
          quantity: 1,
          note: "E2E initial receipt",
        },
      })
    ).status(),
  ).toBe(201);
  await login(page, "student");
  await page.getByRole("link", { name: "设备预约" }).click();
  await page.getByRole("button", { name: "申请预约" }).click();
  await option(page, "设备", eq.name);
  const start = new Date();
  start.setDate(start.getDate() + 2);
  start.setHours(10, 0, 0, 0);
  const local = (d: Date) =>
    new Date(d.getTime() - d.getTimezoneOffset() * 60000)
      .toISOString()
      .slice(0, 16);
  await page.getByLabel("开始时间", { exact: true }).fill(local(start));
  await page
    .getByLabel("结束时间", { exact: true })
    .fill(local(new Date(start.getTime() + 3600000)));
  await page.getByLabel("使用目的").fill("E2E 课程演示 " + unique);
  await save(page);
  await expect(
    page.getByRole("row").filter({ hasText: "E2E 课程演示 " + unique }),
  ).toContainText("PENDING");
  await logout(page);
  await login(page, "admin");
  await page.getByRole("link", { name: "设备预约" }).click();
  const row = page
    .getByRole("row")
    .filter({ hasText: "E2E 课程演示 " + unique });
  await row.getByRole("button", { name: /批\s*准/ }).click();
  await expect(row).toContainText("APPROVED");
  const payload = {
    event_id: "e2e-alert-" + unique,
    equipment_id: eq.id,
    timestamp: new Date().toISOString(),
    temperature: 88,
    power: 500,
    vibration: 1,
    runtime_hours: 100,
    source: "SIMULATED",
    sensor_readings: [],
  };
  expect(
    (
      await request.post("/api/v1/telemetry/ingest", {
        headers: { "X-API-Key": process.env.SIMULATOR_API_KEY! },
        data: payload,
      })
    ).status(),
  ).toBe(202);
  let ticket: any;
  await expect
    .poll(
      async () => {
        const records = await (
          await request.get("/api/v1/maintenance/tickets", { headers: admin })
        ).json();
        ticket = records.data.find((t: any) => t.equipment_id === eq.id);
        return !!ticket;
      },
      { timeout: 30000 },
    )
    .toBeTruthy();
  await page.goto(`/equipment/${eq.id}/health`);
  await expect(page.getByText("GENERAL ANOMALY INDEX")).toBeVisible();
  await expect(
    page.getByText("规则驱动辅助诊断，需维修人员确认"),
  ).toBeVisible();
  await expect(page.getByText("CRITICAL").first()).toBeVisible();
  await page.screenshot({
    path: "../docs/evidence/asset-health.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "提交诊断复核" }).click();
  await page
    .getByLabel("维修人员复核意见")
    .fill("已核对过热证据，检查冷却系统");
  await save(page);
  await expect(page.getByText("REVIEWED")).toBeVisible();
  await page.goto("/maintenance-center");
  let card = page.locator(".work-card").filter({ hasText: eq.name });
  await card.getByRole("button", { name: "指派任务" }).click();
  await option(page, "维修人员", "陈工");
  await page.getByLabel("指派说明").fill("E2E 处理过热");
  await save(page);
  await expect(
    page.locator(".lane-ASSIGNED").getByText(ticket.title),
  ).toBeVisible();
  await page.screenshot({
    path: "../docs/evidence/maintenance-center.png",
    fullPage: true,
  });
  await logout(page);
  await login(page, "technician");
  await page
    .locator(".lane-ASSIGNED .work-card")
    .filter({ hasText: ticket.title })
    .dragTo(page.locator(".lane-IN_PROGRESS"));
  await expect(
    page.locator(".lane-IN_PROGRESS").getByText(ticket.title),
  ).toBeVisible();
  await page.goto("/maintenance/" + ticket.id);
  await expect(
    page.getByText("IN_PROGRESS", { exact: true }).first(),
  ).toBeVisible();
  await page.getByRole("button", { name: "领用 / 退回 / 预留" }).click();
  await option(page, "备件", "E2E 验证轴承 " + unique);
  await option(page, "类型", "ISSUE");
  await page.getByLabel("数量", { exact: true }).fill("1");
  await page.getByLabel("用途说明").fill("维修用料");
  await save(page);
  await expect(
    page.getByRole("row").filter({ hasText: part.name }),
  ).toContainText("1");
  await page.getByRole("button", { name: "流转至 VERIFY" }).click();
  await page
    .getByLabel("处理说明 / 维修结果")
    .fill("清理冷却风道并更换轴承，等待管理员验证");
  await page.getByLabel("故障原因").fill("冷却通道阻塞");
  await save(page);
  await logout(page);
  await login(page, "admin");
  admin.Authorization =
    "Bearer " +
    (
      await (
        await request.post("/api/v1/auth/login", {
          data: { username: "admin", password },
        })
      ).json()
    ).access_token;
  await page.goto("/maintenance/" + ticket.id);
  for (const target of ["RESOLVED", "CLOSED"]) {
    await page.getByRole("button", { name: "流转至 " + target }).click();
    await page.getByLabel("处理说明 / 维修结果").fill("管理员核验通过");
    await save(page);
  }
  await expect
    .poll(
      async () => {
        const a = await (
          await request.get(`/api/v1/equipment/${eq.id}/alarms`, {
            headers: admin,
          })
        ).json();
        return a.data[0].status;
      },
      { timeout: 30000 },
    )
    .toBe("RESOLVED");
  expect(
    (
      await request.post("/api/v1/telemetry/ingest", {
        headers: { "X-API-Key": process.env.SIMULATOR_API_KEY! },
        data: {
          ...payload,
          event_id: "e2e-normal-" + unique,
          timestamp: new Date().toISOString(),
          temperature: 45,
        },
      })
    ).status(),
  ).toBe(202);
  await expect
    .poll(
      async () => {
        const e = await (
          await request.get("/api/v1/equipment/" + eq.id, { headers: admin })
        ).json();
        return e.health_score;
      },
      { timeout: 30000 },
    )
    .toBe(100);
  await page.goto("/maintenance-center");
  // Purchase workflow uses the documented API; browser demonstrates persistent request, approval and receipt tabs below.
  const pr = await (
    await request.post("/api/v1/inventory/purchase-requests", {
      headers: admin,
      data: { spare_part_id: part.id, quantity: 5 },
    })
  ).json();
  await page.getByRole("button", { name: "刷新工作空间" }).click();
  await page.getByRole("tab", { name: "内部采购申请（非供应商订单）" }).click();
  const purchaseRow = page.getByRole("row").filter({ hasText: part.name });
  await purchaseRow.getByRole("button", { name: /审\s*批/ }).click();
  await purchaseRow.getByRole("button", { name: "确认实际收货" }).click();
  await expect(purchaseRow).toContainText("RECEIVED");
});

test("学生直接访问高级页面被保护；设备搜索和移动布局可用", async ({ page }) => {
  await login(page, "student");
  await page.goto("/maintenance-center");
  await expect(page.getByText("无权限访问")).toBeVisible();
  await page.goto("/equipment");
  await page.getByRole("switch").click();
  await page.getByRole("searchbox", { name: "搜索设备" }).fill("LP-0001");
  await page.getByRole("searchbox", { name: "搜索设备" }).press("Enter");
  await expect(
    page.locator(".equipment-resource-card").filter({ hasText: "LP-0001" }),
  ).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.locator("aside nav .anticon").first()).toBeVisible();
  await page.screenshot({
    path: "../docs/evidence/mobile-equipment.png",
    fullPage: true,
  });
  expect(await page.locator(".workspace").boundingBox()).toBeTruthy();
});

test("管理员资产与实验室真实表单、人员档案及告警筛选", async ({ page }) => {
  const code = "UI-" + Date.now();
  await login(page, "admin");
  await page.getByRole("link", { name: "实验室管理" }).click();
  await page.getByRole("button", { name: "新增实验室" }).click();
  await page.getByLabel("实验室名称").fill(code);
  await page.getByLabel("楼栋").fill("E2E");
  await page.getByLabel("房间").fill("101");
  await save(page);
  await expect(page.getByRole("row").filter({ hasText: code })).toBeVisible();
  await page.getByRole("link", { name: "设备资产" }).click();
  await page.getByRole("button", { name: "新增设备" }).click();
  await page.getByLabel("资产编号").fill(code);
  await page.getByLabel("设备名称", { exact: true }).fill(code + " 测试设备");
  await option(page, "实验室", code);
  await save(page);
  await page.getByRole("searchbox", { name: "搜索设备" }).fill(code);
  await page.getByRole("searchbox", { name: "搜索设备" }).press("Enter");
  const row = page.getByRole("row").filter({ hasText: code });
  await expect(row).toContainText("AVAILABLE");
  await row.getByRole("button", { name: /编\s*辑/ }).click();
  await page.getByLabel("设备名称", { exact: true }).fill(code + " 已编辑");
  await save(page);
  await expect(row).toContainText("已编辑");
  await page
    .locator("aside")
    .getByRole("link", { name: /维修运营中心/ })
    .click();
  const technician = page.locator(".technician").filter({ hasText: "陈工" });
  await technician.getByRole("button", { name: "编辑人员档案" }).click();
  await page.getByLabel("专业（逗号分隔）").fill("机械运维,振动诊断");
  await save(page);
  await expect(technician).toContainText("振动诊断");
  await page.getByRole("link", { name: "智能预警" }).click();
  await expect(page.getByText("今日已解决（UTC）")).toBeVisible();
  await page.getByRole("combobox", { name: "告警等级" }).click();
  await page
    .locator(".ant-select-item-option-content")
    .getByText("CRITICAL", { exact: true })
    .click();
  await expect(page.locator(".ant-table-tbody")).not.toContainText("WARNING");
  await page.goto("/users");
  await page.getByRole("button", { name: "创建用户" }).click();
  await page.getByLabel("用户名", { exact: true }).fill(code.toLowerCase());
  await page.getByLabel("邮箱").fill(code.toLowerCase() + "@labpulse.example");
  await page.getByLabel("显示名称").fill(code + " 学生");
  await page.getByLabel("密码（至少 10 位）").fill("UI-Test-Password!");
  await save(page);
  await expect(
    page.getByRole("row").filter({ hasText: code + " 学生" }),
  ).toBeVisible();
});

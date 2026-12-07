import { test, expect, Page, APIRequestContext } from "@playwright/test";
const password = process.env.DEMO_PASSWORD!;
async function login(page: Page, name = "admin") {
  await page.goto("/login");
  await page.getByLabel("用户名 / 邮箱").fill(name);
  await page.getByLabel("密码", { exact: true }).fill(password);
  await page.getByRole("button", { name: "登录工作空间" }).click();
  await expect(page.locator("aside")).toBeVisible();
}
async function auth(request: APIRequestContext, name = "admin") {
  const r = await request.post("/api/v1/auth/login", {
    data: { username: name, password },
  });
  expect(r.ok()).toBeTruthy();
  return { Authorization: "Bearer " + (await r.json()).access_token };
}
async function fixture(request: APIRequestContext, h: any) {
  const suffix = Date.now() + "-" + Math.random().toString(36).slice(2, 6);
  const lab = await (
    await request.post("/api/v1/labs", {
      headers: h,
      data: { name: "E2E-V2 " + suffix },
    })
  ).json();
  const r = await request.post("/api/v1/equipment", {
    headers: h,
    data: {
      asset_code: "E2E-V2-" + suffix,
      name: "E2E 3D 打印机 " + suffix,
      category: "增材制造",
      lab_id: lab.id,
      rated_power: 400,
      student_access: true,
      usage_notes: "E2E 教学资源",
    },
  });
  expect(r.status()).toBe(201);
  return r.json();
}
async function save(page: Page) {
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: /保\s*存/ }).click();
  await expect(dialog).not.toBeVisible();
}
async function choose(page: Page, label: string, value: string) {
  await page.getByLabel(label, { exact: true }).fill(value);
  await page
    .locator(".ant-select-item-option-content")
    .filter({ hasText: value })
    .last()
    .click();
}
async function pointerDrag(page: Page, from: any, to: any) {
  await from.scrollIntoViewIfNeeded();
  await to.scrollIntoViewIfNeeded();
  const a = await from.boundingBox(),
    b = await to.boundingBox();
  expect(a && b).toBeTruthy();
  await page.mouse.move(a.x + a.width / 2, a.y + a.height / 2);
  await page.mouse.down();
  await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 18 });
  await page.mouse.up();
}

test("V2 工单手柄拖动指派、拖入验证表单、非法流转保持原位", async ({
  page,
  request,
}) => {
  const h = await auth(request),
    eq = await fixture(request, h);
  const t = await (
    await request.post("/api/v1/maintenance/tickets", {
      headers: h,
      data: { equipment_id: eq.id, title: "V2 拖拽验证 " + eq.asset_code },
    })
  ).json();
  await login(page);
  await page.goto("/maintenance-center");
  let card = page.locator(".work-card").filter({ hasText: t.title });
  await pointerDrag(
    page,
    card.getByRole("button", { name: "拖动工单 " + t.title }),
    page.locator(".lane-ASSIGNED").locator(".lane-title"),
  );
  await expect(page.getByRole("dialog")).toBeVisible();
  await choose(page, "维修人员", "陈工");
  await save(page);
  await expect(page.locator(".lane-ASSIGNED").getByText(t.title)).toBeVisible();
  card = page.locator(".work-card").filter({ hasText: t.title });
  await card.dragTo(page.locator(".lane-IN_PROGRESS"));
  await expect(
    page.locator(".lane-IN_PROGRESS").getByText(t.title),
  ).toBeVisible();
  card = page.locator(".work-card").filter({ hasText: t.title });
  await card.dragTo(page.locator(".lane-VERIFY"));
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByLabel("维修结果与解决方案").fill("检查传动结构并完成校准");
  await page.getByLabel("故障原因").fill("教学测试故障");
  await save(page);
  await expect(page.locator(".lane-VERIFY").getByText(t.title)).toBeVisible();
  await page.reload();
  await expect(page.locator(".lane-VERIFY").getByText(t.title)).toBeVisible();
  card = page.locator(".work-card").filter({ hasText: t.title });
  await pointerDrag(
    page,
    card.getByRole("button", { name: "拖动工单 " + t.title }),
    page.locator(".lane-NEW").locator(".lane-title"),
  );
  await expect(page.getByText("工单未移动，原状态已保留")).toBeVisible();
  const actual = await (
    await request.get("/api/v1/maintenance/tickets/" + t.id, { headers: h })
  ).json();
  expect(actual.status).toBe("VERIFY");
  await page.screenshot({
    path: "../docs/evidence/v2-work-order-drag.png",
    fullPage: true,
  });
});

test("V2 预约网格拖选、本人预约改期、冲突留在确认弹窗", async ({
  page,
  request,
}) => {
  const h = await auth(request),
    eq = await fixture(request, h);
  await login(page, "student");
  await page.goto("/reservations?equipment=" + eq.id);
  await expect(page.locator(".booking-grid")).toBeVisible();
  const start = new Date();
  start.setUTCDate(start.getUTCDate() + 2);
  start.setUTCHours(2, 0, 0, 0);
  const day = start.toISOString().slice(0, 10);
  await page.locator(".calendar-toolbar input").fill(day);
  await page.locator(".calendar-toolbar input").press("Enter");
  const a = page.locator(
      `.booking-cell[data-slot-date="${day}"][data-slot-minute="600"]`,
    ),
    b = page.locator(
      `.booking-cell[data-slot-date="${day}"][data-slot-minute="630"]`,
    );
  await pointerDrag(page, a, b);
  await expect(page.getByRole("dialog")).toBeVisible();
  const purpose = "V2 拖选实训 " + eq.asset_code;
  await page.getByLabel("使用目的").fill(purpose);
  await save(page);
  let block = page.locator(".reservation-block").filter({ hasText: purpose });
  await expect(block).toBeVisible();
  const id = await block.getAttribute("data-booking-id");
  await pointerDrag(
    page,
    block.getByRole("button", { name: "拖动预约 " + purpose }),
    page.locator(
      `.booking-cell[data-slot-date="${day}"][data-slot-minute="720"]`,
    ),
  );
  await expect(page.getByRole("dialog")).toBeVisible();
  await save(page);
  await expect(page.locator(`[data-booking-id="${id}"]`)).toContainText(
    "12:00",
  );
  await page.reload();
  block = page.locator(`[data-booking-id="${id}"]`);
  await expect(block).toContainText("12:00");
  const sh = await auth(request, "student");
  const occupiedStart = new Date(day + "T06:00:00Z");
  const occupied = await request.post("/api/v1/reservations", {
    headers: { ...sh, "Idempotency-Key": crypto.randomUUID() },
    data: {
      equipment_id: eq.id,
      start_at: occupiedStart.toISOString(),
      end_at: new Date(occupiedStart.getTime() + 3600000).toISOString(),
      purpose: "V2 已占用时段",
    },
  });
  expect(occupied.status()).toBe(201);
  await page.getByRole("button", { name: "刷新记录" }).click();
  await block.dragTo(
    page.locator(".reservation-block").filter({ hasText: "V2 已占用时段" }),
  );
  await expect(page.getByRole("dialog")).toBeVisible();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: /保\s*存/ })
    .click();
  await expect(
    page.getByText("该时段已被占用，请选择其他时间。原预约保持不变。"),
  ).toBeVisible();
  const actual = await (
    await request.get("/api/v1/reservations/" + id, { headers: sh })
  ).json();
  expect(new Date(actual.start_at).getUTCHours()).toBe(4);
  await page
    .getByRole("dialog")
    .getByRole("button", { name: /取\s*消/ })
    .click();
  await page.screenshot({
    path: "../docs/evidence/v2-booking-calendar.png",
    fullPage: true,
  });
});

test("V2 停用成功和阻止原因、独立分析范围与 CSV、学生教学目录", async ({
  page,
  request,
}) => {
  const h = await auth(request),
    eq = await fixture(request, h);
  await login(page);
  await page.goto("/equipment");
  const search = page.getByRole("searchbox", { name: "搜索设备" });
  await search.fill(eq.asset_code);
  await search.press("Enter");
  let row = page.getByRole("row").filter({ hasText: eq.asset_code });
  await row.getByRole("button", { name: /停\s*用/ }).click();
  await expect(page.getByRole("dialog")).toContainText(
    "停用后将停止接收新预约",
  );
  await page.getByRole("button", { name: "确认停用" }).click();
  await expect(row).toContainText("DISABLED");
  await expect(row.getByRole("button", { name: "已停用" })).toBeDisabled();
  const blocked = await fixture(request, h),
    date = new Date();
  date.setUTCDate(date.getUTCDate() + 3);
  date.setUTCHours(2, 0, 0, 0);
  expect(
    (
      await request.post("/api/v1/reservations", {
        headers: { ...h, "Idempotency-Key": crypto.randomUUID() },
        data: {
          equipment_id: blocked.id,
          start_at: date.toISOString(),
          end_at: new Date(date.getTime() + 3600000).toISOString(),
          purpose: "V2 停用保护",
        },
      })
    ).status(),
  ).toBe(201);
  await search.fill(blocked.asset_code);
  await search.press("Enter");
  row = page.getByRole("row").filter({ hasText: blocked.asset_code });
  await row.getByRole("button", { name: /停\s*用/ }).click();
  await page.getByRole("button", { name: "确认停用" }).click();
  await expect(
    page.getByText(
      "设备有尚未结束的有效预约，请先取消或完成这些预约，再停用设备。",
    ),
  ).toBeVisible();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: /取\s*消/ })
    .click();
  await page.goto("/analytics");
  await expect(page.getByText("让数据，成为下一步行动。")).toBeVisible();
  await expect(page.getByText("预约时段热力图")).toBeVisible();
  await page.locator(".ant-select").filter({
    has: page.getByRole("combobox", { name: "分析时间范围" }),
  }).click();
  await page.getByText("最近 7 天", { exact: true }).last().click();
  await expect
    .poll(async () => {
      const r = await page.locator(".analytics-provenance").textContent();
      return !!r;
    })
    .toBeTruthy();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "导出分析 CSV" }).click();
  expect((await download).suggestedFilename()).toContain("7d");
  await page.getByRole("tab", { name: "资产可靠性与运维" }).click();
  await expect(page.getByText("维修工单流入与解决")).toBeVisible();
  await page.getByRole("tab", { name: "遥测与估算能耗" }).click();
  await expect(page.getByText("采样估算能耗", { exact: true })).toBeVisible();
  await page.getByRole("tab", { name: "资源与教学效率" }).click();
  await page.screenshot({
    path: "../docs/evidence/v2-analytics.png",
    fullPage: true,
  });
  await login(page, "student");
  await page.goto("/equipment");
  await expect(page.getByText("把想法，做成实物。")).toBeVisible();
  await page.getByRole("searchbox", { name: "搜索设备" }).fill("3D 打印");
  await page.getByRole("searchbox", { name: "搜索设备" }).press("Enter");
  await expect(page.locator(".equipment-resource-card").first()).toBeVisible();
  await expect(page.locator(".equipment-resource-grid")).toContainText(
    "3D 打印",
  );
  await page.screenshot({
    path: "../docs/evidence/v2-student-catalog.png",
    fullPage: true,
  });
});

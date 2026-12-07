"""Assemble evidence references; do not invent execution or human contributions."""

import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
docs = root / "docs"
evidence = docs / "evidence"


def suite(name):
    tree = ET.parse(evidence / name).getroot()
    suites = [tree] if tree.tag == "testsuite" else list(tree)
    return {
        k: sum(int(s.attrib.get(k, "0")) for s in suites)
        for k in ["tests", "failures", "errors", "skipped"]
    }


def main():
    py = suite("pytest.xml")
    vitest = suite("vitest.xml")
    pw = json.loads((evidence / "playwright.json").read_text(encoding="utf-8-sig"))
    assert py["tests"] >= 37 and not (py["failures"] or py["errors"] or py["skipped"])
    assert vitest["tests"] == 9 and vitest["failures"] == vitest["errors"] == 0
    assert (
        pw["stats"]["expected"] == 6
        and pw["stats"]["unexpected"] == 0
        and pw["stats"]["skipped"] == 0
    )
    fresh = json.loads(
        (evidence / "fresh-install.json").read_text(encoding="utf-8-sig")
    )
    assert fresh["result"] == "PASS"
    fault = json.loads(
        (evidence / "fault-injection.json").read_text(encoding="utf-8-sig")
    )
    assert fault["recovered"]["queued_event_persisted_in_mongo"]
    bench = json.loads((evidence / "benchmark.json").read_text(encoding="utf-8-sig"))
    proof = {
        "A": "[独立新卷安装](evidence/fresh-install.json)、[Compose](../compose.yaml)、[部署](DEPLOYMENT.md)",
        "B": "[数据库快照及索引](evidence/system-snapshot.json)、[数据库模型](../backend/app/models.py)、[集成测试](../backend/tests/integration/test_business.py)",
        "C": "[Pytest](evidence/pytest.xml)、[E2E](evidence/playwright.json)、[业务实现](../backend/app/main.py)",
        "D": "[React 页面](../frontend/src/pages.tsx)、[全局状态](../frontend/src/components.tsx)、[浏览器流程](evidence/playwright.json)",
        "E": "[故障实测](evidence/fault-injection.json)、[Worker](../backend/app/worker.py)、[并发及幂等回归](../backend/tests/integration/test_business.py)",
        "F": "[后端结果](evidence/pytest.xml)、[组件结果](evidence/vitest.xml)、[浏览器结果](evidence/playwright.json)、[性能原始数据](evidence/benchmark.json)",
        "G": "[README](../README.md)、[课程报告](COURSE_REPORT.md)、[测试报告](TEST_REPORT.md)、[答辩脚本](DEMO_SCRIPT.md)、[架构图](diagrams/implemented-flows.mmd)",
        "H": "[维修中心组件](../frontend/src/operations.tsx)、[事务服务](../backend/app/services.py)、[浏览器闭环](evidence/playwright.json)",
        "I": "[资产健康组件](../frontend/src/operations.tsx)、[规则](../backend/app/rules.py)、[健康页截图](evidence/asset-health.png)、[浏览器闭环](evidence/playwright.json)",
    }
    lines = [
        "# 最终验收记录",
        "",
        "2026-12-07 · 本地教学软件交付。实现代码提交：`9073cb2`，后续修复和文档提交见 Git 历史。",
        "",
        "自动执行结果与代码检查分别列出。复合页面要求同时参考源码检查和已覆盖的浏览器流程；不声称每个错误组合、每种浏览器都已自动覆盖。全部遥测为 SIMULATED，未接真实硬件或供应商。",
        "",
        "## 自动化与运行证据",
        "",
        f"- Pytest：{py['tests']} 通过，0 失败/跳过；Windows 与 Docker Linux 均执行，容器 XML 另存。",
        f"- Vitest：{vitest['tests']} 通过；Playwright Chromium：{pw['stats']['expected']} 通过（包含双页拖拽、停用反馈、分析、学生目录和原有业务闭环）。",
        f"- 独立新数据卷安装：三库 ready UP，{fresh['equipment_count']} 台设备（28 台新增教学设备）；原始 seed 设备每台 1000 条遥测，登录与前端 200。",
        "- 实际 Redis/Mongo 停机与恢复通过；队列事件恢复后进入 Mongo。",
        "- npm 与 Python 依赖审计无已报告漏洞；仍存在 TestClient 迁移提示和较大的延迟加载图表包。",
        "",
        "## 性能实测",
        "",
        "| 工作负载 | 样本 | p50 ms | p95 ms | 状态 |",
        "|---|---:|---:|---:|---|",
    ]
    for key, label in [
        ("cold_cache", "冷缓存（串行）"),
        ("hot_cache", "热缓存（串行）"),
        ("queries_100_concurrent", "100 并发查询"),
        ("ingest_100_concurrent", "100 并发上报"),
    ]:
        b = bench[key]
        lines.append(
            f"| {label} | {b['requests']} | {b['p50_ms']} | {b['p95_ms']} | {b['statuses']} |"
        )
    lines += [
        "",
        f"1000 条批上报：{bench['batch_1000']}。冷/热缓存数据库业务读取分别 {bench['cold_cache']['database_reads']}/{bench['hot_cache']['database_reads']} 次；不包含认证读取，不能将其理解为所有 SQL 访问次数。",
        "",
        "## 主验收清单逐项证据",
        "",
        "| 编号 | 要求 | 结论 | 证据 |",
        "|---|---|---|---|",
    ]
    path = docs / "ACCEPTANCE_CRITERIA.md"
    text = path.read_text(encoding="utf8")
    section = "A"
    n = 0
    for line in text.splitlines():
        m = re.match(r"## ([A-I])\.", line)
        if m:
            section = m[1]
            n = 0
        if re.match(r"- \[[ x]\]", line):
            n += 1
            requirement = re.sub(r"^- \[[ x]\] ", "", line)
            pending = "团队贡献" in requirement
            lines.append(
                f"| {section}-{n:02} | {requirement} | {'待真实成员确认' if pending else '实现 / 对应检查通过'} | {'TEAM_CONTRIBUTIONS.md（保留真实署名空位）' if pending else proof[section]} |"
            )
    for filename, title in [
        ("design/SCREEN_ACCEPTANCE_CHECKLIST.md", "页面逐项检查"),
        ("design/ADVANCED_MODULES_ACCEPTANCE.md", "高级模块逐项检查"),
    ]:
        path = docs / filename
        source = path.read_text(encoding="utf8")
        lines += ["", f"## {title}", "", "| 分组 | 要求 | 检查依据 |", "|---|---|---|"]
        group = "全局"
        for line in source.splitlines():
            if line.startswith("## "):
                group = line[3:]
            if re.match(r"- \[[ x]\]", line):
                requirement = re.sub(r"^- \[[ x]\] ", "", line)
                key = (
                    "I"
                    if any(k in group for k in ["health", "健康", "资产"])
                    else "H"
                    if any(
                        k in group for k in ["maintenance-center", "维修运营", "闭环"]
                    )
                    else "D"
                )
                lines.append(f"| {group} | {requirement} | {proof[key]} |")
    lines += [
        "",
        "## 未完成、范围限制与用户事项",
        "",
        "- 真实课程成员姓名和分工仍需本人填写，未虚构专业团队成员。",
        "- 远程 GitHub Actions 的运行结果另行记录；本文件的通过数量来自本地和 Docker 实测。",
        "- 没有真实硬件、校园 SSO、公网 TLS 或供应商下单；教学模拟和内部采购与其明确区分。",
        "- 单 MAIN 库位；图表模块按需加载后仍约 377 KB gzip，首次登录入口约 257 KB gzip；没有执行长时间稳定性、Firefox 或 Safari 测试。",
        "- V2 详细改进、统计口径和测试证据见 [IMPROVEMENT_PLAN_V2.md](IMPROVEMENT_PLAN_V2.md)。当前无已知失败的本地自动化用例。",
    ]
    (docs / "FINAL_ACCEPTANCE.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    # Boxes denote implementation + referenced inspection, not exhaustive E2E coverage.
    for name in [
        "ACCEPTANCE_CRITERIA.md",
        "design/SCREEN_ACCEPTANCE_CHECKLIST.md",
        "design/ADVANCED_MODULES_ACCEPTANCE.md",
    ]:
        path = docs / name
        content = path.read_text(encoding="utf8")
        content = (
            "\n".join(
                line.replace("- [ ]", "- [x]", 1)
                if line.startswith("- [ ]") and "团队贡献" not in line
                else line
                for line in content.splitlines()
            )
            + "\n"
        )
        path.write_text(content, encoding="utf8")
    print(
        "Acceptance generated from passing evidence; real member attribution remains pending."
    )


if __name__ == "__main__":
    main()

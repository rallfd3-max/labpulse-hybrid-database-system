# GitHub Actions 验收

## V2 最新验证

2026-12-07，提交 `744492395752ffe7bfcca64912e95358fc2dac12` 的 [运行 #3](https://github.com/rallfd3-max/labpulse-hybrid-database-system/actions/runs/47803857461) 已 completed / success。后端 37 项、组件 9 项、浏览器 6 条流程，以及锁定依赖、构建、npm 审计、迁移与基础/教学目录 seed 均通过。原始记录见 [github-ci-v2.json](evidence/github-ci-v2.json)。下述 #1/#2 为前一交付基线。

2026-12-07：远程 `LabPulse checks` 成功。

- 代码提交：`42c22eeb0fdb8f05278060eff663e992a2ee9379`。
- [成功运行 #2](https://github.com/rallfd3-max/labpulse-hybrid-database-system/actions/runs/47787901747)：completed / success。
- 首轮代码/验收提交 `bedb4f0` 的 [运行 #1](https://github.com/rallfd3-max/labpulse-hybrid-database-system/actions/runs/47787417057) 同样成功。
- 检查包括锁定依赖安装、Pytest、Vitest、TypeScript/Vite 构建、npm audit、迁移和 seed、Playwright 跨角色闭环及证据上传。
- 原始工作流状态见 [github-ci.json](evidence/github-ci.json)。后续仅更新 docs/README 的提交按 CI 配置不重复触发软件测试。

本地 33/6/3 项结果、独立新卷安装、并发/性能和实际停机恢复证据见 TEST_REPORT.md 和 FINAL_ACCEPTANCE.md。

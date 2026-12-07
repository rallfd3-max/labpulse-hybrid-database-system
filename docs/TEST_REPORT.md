# 测试报告（2026-12-07，持续更新）

## V2 最新回归

本轮本地 Windows **37 passed**（33.32s），Docker Linux **37 passed**（10.02s），Vitest **9 passed**，Playwright Chromium **6 passed**（56.30s），均无失败/跳过。TypeScript/Vite 和 Docker 构建成功。独立新卷安装 **PASS**：38 台设备、三库 UP、登录/网页 200。结果和边界以 [V2 改进文档](IMPROVEMENT_PLAN_V2.md) 为准；下述 33/6/3 项是前一交付基线，性能/故障注入沿用原次实测，未冒称本轮重新测试。

新增覆盖：预约改期并发版本/权限/审批/数据库冲突回滚、设备编辑与停用保护、教学目录幂等/隐私、真实分析时长/热力图/能耗口径、模拟器功率适配、停用持久反馈、工单手柄和整卡拖动、预约网格拖选/改期、分析筛选/CSV 与学生目录。保留全部旧测试。

本轮发现并修复：整卡中心位于链接时原生拖放被拦截，统一补充 Pointer Events；下拉框测试定位改为用户点击的外层控件；UTC 查询参数的 + 号需 URL 编码；全新安装验证的资产编号更正为 LP-0001。部署阶段曾因两条 Compose 重建重叠导致容器测试未启动，已串行重启并完整复测 37 项，不将该失败算作通过。

## 环境

远程 GitHub Actions 也已通过：代码 `42c22ee`，[运行 #2](https://github.com/rallfd3-max/labpulse-hybrid-database-system/actions/runs/47787901747)，包含 Pytest、Vitest、构建、审计、迁移/seed 和 Playwright。后续纯文档提交不重复触发软件测试，详见 CI_STATUS.md。

Windows，AMD Ryzen 7 7840H（16 逻辑线程），约 39.2 GiB 内存；Node 22.17.0，Python 3.12.13，Docker 29.7.2。容器使用 PostgreSQL 16、MongoDB 7、Redis 7。前端由 Nginx 服务，API/Worker 为独立容器。全部身份、设备与遥测为本地教学数据。

## 规则与真实数据库测试

最终本地回归 33 passed，Docker Linux 回归 33 passed，0 失败/跳过；包含用户角色编辑、停用备件、离线告警、停用设备不被排队遥测重启等回归。保留一条 TestClient 建议迁移 httpx2 的依赖弃用提示，当前测试仍正常执行。每轮独立创建 `labpulse_test_<随机后缀>` SQL/Mongo 数据库，Redis DB 15，结束后只清理该轮资源，不清空演示数据库。

覆盖健康评分边界、硬阈值、低值异常/无数据/单位不匹配、UTC 时间、状态终结；API 认证/RBAC、20 并发冲突预约（1 成功、19 冲突）、数据库直接冲突插入、20 非重叠预约、遥测去重与完整维修闭环、库存并发不超卖/退回上限/追加流水、采购收货、缓存回源、Worker 重试、八次死信与人工重放、同幂等键并发、审计与学生内部诊断隔离。

## 前端组件

6 passed：加载状态、403/重试、无数据不造曲线、状态文字、表单校验与真实提交、409 失败时保留弹窗。`npm run build` 通过。已按需加载页面和图表：登录入口约 801 KB（gzip 257 KB），图表延迟包约 1.13 MB（gzip 377 KB）；Nginx 开启压缩与哈希资源缓存。大图表包仍是后续优化项，未隐瞒构建警告。

## Chromium 端到端

3 passed：学生预约→管理员审批→模拟异常→自动工单→健康页证据/诊断复核→管理员指派→维修员拖动开始/领料/提交验证→管理员解决并关闭→告警解决→新遥测恢复健康→内部采购审批与收货；另测学生直达高级页面拒绝、设备搜索、390px 移动布局，以及管理员新增/编辑资产与实验室、编辑人员档案、告警筛选和创建用户。截图与 JSON 保存在 `evidence/`，只作为验收证据，应用页面由 React 实现。

## 压力与缓存

实际脚本 `scripts/benchmark.py`；最新原始数据为 `evidence/benchmark.json`。同样 20 次串行样本比较冷/热缓存，另执行 100 并发查询和 100 并发上报，均无错误；1000 条批上报 accepted=1000、duplicates=0。最终更新以原始 JSON 为准。

计数口径：`cache:database_reads` 在最终实现中按一次仪表盘重算的 4 次 SQL 读取 + 1 次 Mongo count 记录，不包含每个请求的身份认证读取。不能把缓存命中解释为完全不访问数据库。并发组与串行组不能直接比较延迟。

## 依赖与故障

前端 npm audit 已为 0。Python 首次审计发现 PyMongo、PyJWT、pytest 和 Starlette 的已知漏洞，升级到当前可用修复版本；复审报告为 No known vulnerabilities found，随后重新执行回归。未把“没有已知漏洞”表述为绝对安全。

真实 Redis 停机初次测试发现 Docker DNS 多次重试造成约 16 秒回源延迟，加入短时熔断和解析重试设置后复测通过，仪表盘回源 200、ready 显示 Redis DOWN。Mongo 停机时，可靠排队 202/历史查询 503、Worker FAILED；恢复后队列事件成功持久化，见 `evidence/fault-injection.json`。

独立新卷安装另测通过：`labpulse-acceptance` 临时项目隔离网络与数据卷，迁移/seed 后登录200、前端200、三库ready UP、10台设备、每台1000条历史遥测；测试资源在结束时限定项目名清理，主项目数据未受影响。

## 失败和修复记录

- 初始前端 TSX 表单括号错误，修复后构建通过。
- 组件测试中文按钮会被 Ant Design 加空格；改用语义角色与空格兼容匹配，行为断言保持。
- E2E 初次复用了退出后撤销的 token；重新登录取得新 token。另一次采购请求由 API 创建后页面未刷新，补充刷新步骤。完整链路已通过。
- 扩展 E2E 修复了图标参与可访问名称的选择器与 Select 占位文字被输入框覆盖的选择器；长备件列表改为可搜索表单，并验证虚拟列表末尾选项可选。
- 压测发现 psycopg `rowcount=-1` 导致接收计数负数；改用 INSERT RETURNING，并增加 accepted 计数断言、重新压测通过。
- Python 审计工具初次用错解释器导致旧二进制轮子不可用；指定 Python 3.12 后成功完成。

未执行真实硬件、公网部署、Safari/Firefox、长时间稳定性和真实校园 SSO 测试，不虚构这些结果。

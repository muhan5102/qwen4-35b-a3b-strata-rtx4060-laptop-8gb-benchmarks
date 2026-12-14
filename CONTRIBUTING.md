# 更新规则

- 不直接修改 `main`。数据、配置、图表或报告改动先开分支和 PR，写清楚改了什么、为什么改、如何验证。
- 更新数据时，先说明引擎、模型配置、测试场景与纳入条件。标准测试与日常使用分开；峰值、平均值和首字延迟分别标注。
- 同批更新 CSV、README、图表和离线 HTML；合并前核对报告下载的数据与仓库 CSV 一致，复现步骤与锁定配置一致。
- 源表更新后，运行 `python tools/render-desktop-speed-report.py` 重建统一 CSV、README 结果、SVG 和离线报告；再运行 `python tools/check-benchmark-repo.py`。旧报告对应旧源表，不跟随新版均值重算。
- 不提交原始日志、个人路径、设备标识、凭据或私有对话。

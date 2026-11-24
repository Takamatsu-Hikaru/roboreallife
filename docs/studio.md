# Studio：本机只读检视页

一个本机浏览器打开的网页，看运行结果、一局回放、真实照片对比和素材。不跑仿真，不改数据。

## 打开

```powershell
.venv/Scripts/python -m studio.server        # 然后浏览器打开 http://127.0.0.1:8765
```

## 数据从哪来

| 页面 | 读什么 | 怎么更新 |
|---|---|---|
| 总览、运行 | `out/studio/runs/`：每次运行的清单、报告、逐局判定、时间线 | 左下角"同步运行数据"，或 `tools/studio_sync.ps1` |
| 一局回放 | 同上，加这一局的 `replay.json` 和每步图像 | 回放页"从摩尔拉取这一局"，或 `tools/studio_sync.ps1 -Run <运行> -Episode <局>` |
| 真实对比 | `out/refs/<场景>/`（真实照片，不进 git）和 `out/panorama/<题目>/`、`out/render/<题目>/`（我们的渲染） | 配置在 `studio/compare.yaml`；照片说明取自 `docs/refs/<场景>-reference.md` 的表格 |
| 素材 | 仓库里的 `assets/<库>/<素材>/`：meta、缩略图、`check.json`（落稳检查）、`physics.json`（物理逼真度） | 摩尔上跑 `python -m rrl.assets.check` 和 `python -m rrl.assets.physics` 后取回 |

## 运行的存放约定（`rrl/runs.py`）

- 每次 `run-batch` 一个目录：`runs/<run_id>/manifest.json`（题目及版本、级别、考生、初态、代码版本、裁判版本、仿真器、机器、时间）、`report.json`、`traces/<局>/`。
- 每局：`trace.jsonl`（完整轨迹，留在摩尔）、`online-verdict.json`、`timeline.json`（每个条件成立的时间段）、`images/`。
- `runs/index.jsonl`：每次运行一行，追加写。
- 清单约定之前的运行可以补记：`python -m rrl.runs backfill runs/<run_id> --task tasks/<题目>`，代码版本记为未知。

## 一局回放怎么读

- 上方：考生这一步看到的头部相机图和右腕相机图；左右键逐步，空格播放。
- 右侧：判定摘要、这一步发出的动作、执行反馈和夹爪开合。
- 下方时间线：最上一行是目标物高度，浅色底表示目标被夹住；下面每一行是一个判定条件，蓝色表示成立，深蓝是成功所必需的条件；蓝色虚线是确认成功的时刻；点击时间线跳到最近的一步。

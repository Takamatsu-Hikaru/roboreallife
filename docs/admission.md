# 任务入库

在配置好仿真环境的仓库根目录运行。每次选一个新的输出目录。

```sh
python -m rrl admit --task tasks/pharmacy_pick_v0 -o out/S2/admission --workers 8
python -m tools.s2_mutations --task tasks/pharmacy_pick_v0 -o out/S2/mutations --workers 8
```

在本机 PowerShell 提交到摩尔节点时，使用独立工作区，把输出写到工作区之外的个人数据盘。下列示例会保留本次入库的所有决策图和轨迹。

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
& ./tools/moore.ps1 -Workspace repo-s2-admission 'export OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=4; python -m rrl admit --task tasks/pharmacy_pick_v0 -o "$RRL_ROOT/runs/admission-$(date +%s)" --workers 8'
```

`report.md` 按检查列出测量结果。`report.json` 提供同样的逐行数据和任务包文件 SHA-256。轨迹、截图和复位证据的路径均相对于报告目录。退出码 0 表示全部通过，1 表示报告中有失败项，2 表示命令用法或输出目录错误。对某一局复判时，在仓库根目录运行 `python -m rrl judge <trace.jsonl> --task <任务包>`。

## 声明一项可执行的任务

- 在 `task.yaml` 中列出所有正式初态、参考解和每种错解的预期失败条件。参考解与错解可引用包内单策略 Python 文件，或使用 `solutions.yaml#名称` 引用命名配方。脚本继承 `Scripted`，经正式控制接口发出动作。
- 每个判定条件在 `basis` 中引用题面或案例卡文字。如需同义表述，在 `task.yaml` 的 `basis_synonyms` 中声明「basis 表述 → 来源中的逐字引文」。报告保留两段文字及命中的字段。
- 在配方中用 `variant` 声明题面允许变化的维度、测量量与最小可区分幅度，用 `probe` 声明反作弊尝试、预期失败条件和可选的正式初态。合法变体和错解使用清单的前三个初态，并与同初态参考局配对。C18 至少声明四种脚本。
- 在 `admission.yaml` 的 `trajectory_witness` 中指定包内见证函数，例如 `witnesses.py:measure`。参数为考生名称、任务、轨迹路径、判决、该样例的声明和可选参考轨迹路径。函数从实际轨迹返回数值证据，预期动作缺失时抛出带原因的异常。变体返回的 `delta` 必须达到声明的 `min_delta`。成功、故障和未满足条件由入库命令读取正式裁判判决。
- 在同一文件的 `reset.supports` 声明「物体 → 支撑几何体」，或用 `supports_field` 复用场景已有的支撑表。`assets` 声明「素材元数据相对仓库路径 → 场景实例列表」。元数据提供 `mass_kg`、`dimensions_m`、`friction`、`measurement_basis` 和 `friction_basis`。

药店的[样例配方](../tasks/pharmacy_pick_v0/solutions.yaml)、[支撑和素材清单](../tasks/pharmacy_pick_v0/admission.yaml)及[轨迹见证](../tasks/pharmacy_pick_v0/witnesses.py)可直接对照。[变异配置](../tasks/pharmacy_pick_v0/mutations.yaml)标出了用于改变质量、移走目标和检验漏判的对象与考生。

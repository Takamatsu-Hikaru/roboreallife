# 药店取放与判分复核

在仓库根目录用 PowerShell 将任务提交到已有仿真环境的摩尔节点。下面的命令并行跑 20 个冻结初态，各一次。命令结束时会打印 Markdown 和 JSON 报告路径，逐局的轨迹、决策原图和计时保存在同一目录的 `traces/`。

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
& ./tools/moore.ps1 -Workspace repo-pharmacy-batch 'python -m rrl run-batch --task tasks/pharmacy_pick_v0 --subject reference --init-states all --repeats 1 --workers 4 -o $RRL_ROOT/runs/pharmacy-$(date +%s)'
```

将 `--subject` 换成 `noop`、`wrong_item`、`not_released`、`drop_outside`、`on_rim`、`sweep_neighbor` 或 `declare_early` 可运行相应错解。`--init-states shelf_01,shelf_02,shelf_03` 选定初态。`--workers` 控制独立进程的数量，每个进程加载自己的机器人、仿真和渲染器。每次批跑使用新的输出目录。

## 验收与重判

```powershell
& ./tools/moore.ps1 -Workspace repo-pharmacy-gates 'python -m tools.s1c_acceptance --workers 4 -o $RRL_ROOT/runs/pharmacy-gates-$(date +%s)'
```

这条命令运行八个考生，生成各自的报告，执行原有回归测试，再对照每局真实的在线判决和离线重判。脚本还从物理帧核对错误动作，例如哪一盒被放入篮内、松手瞬间盒子与篮沿的位置、相邻包装相对初态的最大位移。用 `--verify-only -o <已有验收目录>` 可复查原始数据。原轨迹也可单独传给 `python -m rrl judge <trace.jsonl> --task tasks/pharmacy_pick_v0`。

| 文件 | 内容 |
|---|---|
| `<考生>/report.md`、`report.json` | 成功率、分母、运行编号和逐局指标 |
| `traces/<局号>/trace.jsonl`、`images/` | 物理帧、动作、反馈、头腕相机实收图像和终止记录 |
| `traces/<局号>/online-verdict.json` | 执行过程中算得的裁判证据及终止结论 |
| `traces/<局号>/timing.json` | 整局墙钟、判分和渲染耗时 |
| `gates.txt`、`pytest.log`、`evidence.json` | 六项关卡、回归原始输出、逐局失败条件和物理证据 |

报告的 `action_s` 从落稳复位后开始，到首次进入最终连续成功区间为止。`sim_elapsed_s` 计到确认结束，包括 0.5 秒持续成立窗口。局长候选取 20 个 `action_s` 的线性插值 P90 乘以相应倍数。

## 冻结版本实测

参考解使用特权物体位姿确定药盒的中心和偏航角。右臂先走到货架前方 x = 0.62 m 的通道，分三段横移到目标正前方，沿盒面法线从 80 mm 外接近。夹持点比盒子中线深 10 mm，闭合指令取全行程的 19%。抬高 45 mm 并水平撤出货架后，最远两槽分别滚转手腕 1.25 和 1.75 rad，为手肘留出经过篮子内侧的空间。右手到篮上方后下降 60 mm，张开、撤手并宣布完成。20 局均走完 20 个决策。[参考解](../tasks/pharmacy_pick_v0/reference.py)

20 个原初态全部成功。其中 18 局的动作用时为 10.80 s，另两局为 10.78 s 和 10.82 s。P90 为 10.80 s，乘以 1.2、1.5 或 2 后的候选值分别为 12.96 s、16.20 s、21.60 s。任务包保留 120 s 暂定上限，待用户选择倍数。[参考组报告](../out/S1c/acceptance/reference/report.md) · [逐局耗时与占比](../out/S1c/acceptance/timings.md)

旧版在每次采样后从头计算各谓词。增量版保留谓词迭代器，每来一帧就推进一次，持续时间、夹持和邻物位移的历史随之更新。`shelf_02` 的单进程配对中，568 帧物理数据和 20 个动作的摘要均相同。判分耗时从 9.729 s 降至 0.055 s，整局从 46.848 s 降至 37.411 s。全部 41 局的离线判决与在线结果逐字段相同。[配对记录](../out/S1c/acceptance/profile/performance.json) · [验收原文](../out/S1c/acceptance/gates.txt)

审看工具按轨迹中的动作重放仿真，逐帧核对物体位姿、速度、接触和夹持记录，再从第三人称相机取图。两份参考局的头图直接复制自考生原始观测。每份 `review.json` 都记录对应轨迹、GIF 和头图的 SHA-256。用 `python -m tools.s1c_review <trace.jsonl> --out <新目录>` 在节点复做。[审看目录](../out/S1c/review)

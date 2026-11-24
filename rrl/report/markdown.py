"""Human-readable summary with links back to the recorded attempts."""

from html import escape
from pathlib import Path
from urllib.parse import quote


def cell(value: object) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return format(value, ".6g")
    text = escape(str(value)).replace("\\", "\\\\").replace("\n", " ").replace("\r", " ")
    for ch in "|`*_[~]":
        text = text.replace(ch, "\\" + ch)
    return text


def names(items) -> str:
    return ", ".join(map(cell, items)) or "—"


def rate(value, n, ci) -> str:
    bounds = f"[{names(ci)}]" if ci else "—"
    return f"{cell(value)}（n={n}，Wilson 95% CI {bounds}）"


def group_summary(g: dict, stages: list[str]) -> list[str]:
    valid, successes = g["valid_ids"], g["success_ids"]
    lines = ["", f"## {names(g['group'])}", "", "| 指标 | 值 | 对应局 |", "|---|---|---|",
             f"| 标准成功率 | {len(successes)} / {g['n']} = {rate(g['success_rate'], g['n'], g['ci95'])} | "
             f"成功 {names(successes)} ／ 有效 {names(valid)} |",
             f"| 已记录的试次 | {g['trial_count']}（有效 {len(valid)}，待补 {len(g['unresolved_ids'])}）"
             f" | 待补 {names(g['unresolved_ids'])} |",
             f"| 故障尝试 | {len(g['fault_ids'])} | {names(g['fault_ids'])} |",
             f"| 重跑次数 | {g['rerun_count']} | {names(r['selected_id'] for r in g['retries'])} |",
             f"| 成功局动作用时中位数（s） | {cell(g['median_action_s'])} | {names(successes)} |",
             f"| 有效局已知费用小计（USD） | {cell(g['known_cost_usd'])} | {names(valid)} |",
             f"| 单位成功费用（USD） | {cell(g['cost_per_success_usd'])} | 缺价 {names(g['unpriced_ids'])} |",
             f"| 单位成功仿真秒数 | {cell(g['sim_s_per_success'])} | {names(valid)} |",
             f"| 单位成功推理秒数 | {cell(g['inference_s_per_success'])} | {names(valid)} |"]
    p1, pk = g["pass_1"], g["pass_k"]
    for p in ([p1] if pk["k"] == 1 else [p1, pk]):
        lines.append(f"| pass^{p['k']} | {cell(p['rate'])} | {len(p['states'])} 个初态等权 |")
    lines += ["", f"| 初态 | 成功 c / 有效 n | 局成功率 | pass^{pk['k']} 初态估计 | 有效局 |",
              "|---|---|---|---|---|"]
    for state, s in sorted((p1["excluded"] | p1["states"]).items()):
        entry = pk["states"].get(state)
        estimate = cell(entry["estimate"]) if entry else f"n < {pk['k']}，单列"
        lines.append(f"| {cell(state)} | {s['c']} / {s['n']} | "
                     f"{rate(s['estimate'], s['n'], s.get('ci95'))} | {estimate} | {names(s['episode_ids'])} |")
    if g["retries"]:
        lines += ["", "| 重跑初态 | 重复序号 | 尝试顺序（局号） | 计分局 | 缺档尝试数 |", "|---|---:|---|---|---:|"]
        for r in g["retries"]:
            lines.append(f"| {cell(r['init_state'])} | {cell(r['repeat_index'])} | "
                         f"{names(r['attempt_ids'])} | {cell(r['selected_id'])} | {r.get('missing_attempt_count', 0)} |")
    if stages:
        lines += ["", "| 最远完成步骤 | 有效局数 |", "|---|---:|"]
        for i, label in enumerate(["尚未完成第一步", *stages]):
            lines.append(f"| {i} · {cell(label)} | {g['stage_counts'].get(str(i), 0)} |")
    labels = {"max_sim_s": "仿真时间", "max_decisions": "决策次数", "max_cost_usd": "花费", "unknown": "类别未知"}
    lines += ["", "| 因上限结束 | 有效局数 |", "|---|---:|"]
    lines.extend(f"| {label} | {g['budget_limit_counts'].get(key, 0)} |" for key, label in labels.items())
    return lines


def markdown(data: dict) -> str:
    lines = [f"# {cell(data['task_id'])} · {cell(data['task_version'])}", "",
             f"裁判 {cell(data['judge_version'])}。轨迹链接相对此报告目录。"]
    for g in data["groups"]:
        lines.extend(group_summary(g, data["stages"]))
    for pair in data["paired"]:
        lines += ["", f"## 配对比较 · {names(pair['left'])} 减 {names(pair['right'])}", "",
                  f"精确 McNemar 双侧 p={cell(pair['p_value'])}，有效配对 n={pair['n']}。"
                  f"仅左成功 {pair['left_only']}，仅右成功 {pair['right_only']}，"
                  f"两侧成功 {pair['both_success']}，两侧失败 {pair['both_failure']}。",
                  f"共同有效初态等权平均差值 {cell(pair['mean_difference'])}。"
                  "逐对局号和未配对原因见 report.json。", "",
                  "| 初态 | 左成功率 | 右成功率 | 左局 | 右局 |", "|---|---|---|---|---|"]
        for state, s in pair["states"].items():
            left, right = s["episode_ids"]
            lines.append(f"| {cell(state)} | {rate(s['left_rate'], len(left), s['left_ci95'])} | "
                         f"{rate(s['right_rate'], len(right), s['right_ci95'])} | {names(left)} | {names(right)} |")
    lines += ["", "## 逐次尝试和轨迹", "",
              "| 局 | 赛道、类型、考生 | 初态 | 重复 | 尝试 | 判定 | 确认 s | 动作 s | 最远步骤 |"
              " 仿真 s | 推理 s | 已知 USD | 总 USD | 轨迹 |", "|---" * 14 + "|"]
    for eid, e in data["episodes"].items():
        group = names([e["control_mode"], e["subject_type"], e["subject"]])
        result = "成功" if e["success"] else f"失败（{e['reason']}）"
        if not e["valid"]:
            result = f"故障（{e['fault_kind']}）"
        path = e["trace_path"]
        href = Path(path).as_uri() if Path(path).is_absolute() else quote(path, safe="/.")
        values = [e["init_state"], e["repeat_index"], e["attempt"], result, e["success_time"],
                  e["action_s"], e["stage_reached"], e["sim_elapsed_s"], e["inference_s"],
                  e["known_cost_usd"], e["cost_usd"]]
        lines.append(f"| {cell(eid)} | {group} | " + " | ".join(map(cell, values)) + f" | [{cell(path)}]({href}) |")
    return "\n".join(lines) + "\n"

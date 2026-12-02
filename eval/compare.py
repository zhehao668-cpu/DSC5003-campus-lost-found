"""三组配置对比（A.6 要求的“调参前后对比”）。

MVP（3 特征）→ 完整版（+类别、+颜色）→ 完整版 + 覆盖层，各组用同一批标注样本复测。
最后把数据库恢复为完整版配置，保证演示状态与 README 一致。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import matching                     # noqa: E402
from app.db import DB_PATH, connect          # noqa: E402
from eval.evaluate import measure            # noqa: E402

PRESETS = {
    "A. MVP 3 特征": {
        "w_category": 0.00, "w_location": 0.35, "w_time": 0.35, "w_color": 0.00,
        "w_desc": 0.30, "band_high": 0.80, "band_candidate": 0.55, "coverage_enabled": 0,
    },
    "B. 完整版 5 特征": {
        "w_category": 0.30, "w_location": 0.25, "w_time": 0.20, "w_color": 0.10,
        "w_desc": 0.15, "band_high": 0.85, "band_candidate": 0.65, "coverage_enabled": 0,
    },
    "C. 完整版 + A.4 覆盖层": {
        "w_category": 0.30, "w_location": 0.25, "w_time": 0.20, "w_color": 0.10,
        "w_desc": 0.15, "band_high": 0.85, "band_candidate": 0.65, "coverage_enabled": 1,
    },
}


def apply(conn, preset: dict) -> None:
    for k, v in preset.items():
        conn.execute("UPDATE matching_config SET value=? WHERE key=?", (str(v), k))
    conn.commit()


def main() -> None:
    conn = connect(DB_PATH)
    results = {}
    for name, preset in PRESETS.items():
        apply(conn, preset)
        matching.recompute_all(conn, reset_candidates=True)
        results[name] = measure(conn)

    apply(conn, PRESETS["C. 完整版 + A.4 覆盖层"])
    matching.recompute_all(conn, reset_candidates=True)
    conn.commit()
    conn.close()

    head = f"{'配置':<24}{'候选':>6}{'高置信':>8}{'高置信P':>9}{'误报率':>8}{'Recall':>8}{'Top-3':>8}"
    print(head)
    print("-" * len(head))
    for name, r in results.items():
        print(f"{name:<24}{r['candidate_rows']:>6}{r['high_band_rows']:>8}"
              f"{r['precision_high']:>9.2f}{r['false_alarm_in_high']:>8.2f}"
              f"{r['recall']:>8.2f}{r['top3_recall']:>8.2f}")

    out = ROOT / "eval" / "compare.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n对比结果已写入 {out}；数据库已恢复为 C 组配置")


if __name__ == "__main__":
    main()

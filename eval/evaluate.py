"""评估脚本：在标注样本上算 precision / recall / Top-3 recall（S4 验收用）。

样本口径：20 对真匹配为正例；其余进入候选集的组合为负例。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import matching                      # noqa: E402
from app.db import connect                    # noqa: E402

TRUTH = ROOT / "data" / "truth_pairs.json"


def run(db_path: Path | str = ROOT / "data" / "lostfound.db", reset: bool = False) -> dict:
    conn = connect(db_path)
    matching.recompute_all(conn, reset_candidates=reset)
    rep = measure(conn)
    conn.close()
    return rep


def measure(conn) -> dict:
    truth = {(d["lost"], d["found"]) for d in json.loads(TRUTH.read_text(encoding="utf-8"))}

    rows = conn.execute(
        """SELECT lost_item_id, found_item_id, total_score, band, status
           FROM match_record WHERE active=1 AND status<>'rejected' ORDER BY lost_item_id, total_score DESC, match_id"""
    ).fetchall()
    rows = [dict(r) for r in rows]

    top_by_lost: dict[int, list[dict]] = {}
    for r in rows:
        top_by_lost.setdefault(r["lost_item_id"], []).append(r)

    hit = len([r for r in rows if (r["lost_item_id"], r["found_item_id"]) in truth])
    flagged = len(rows)
    precision = hit / flagged if flagged else 0.0

    truth_losts = {p[0] for p in truth}
    recall_hit = {r["lost_item_id"] for r in rows if (r["lost_item_id"], r["found_item_id"]) in truth}
    recall = len(recall_hit) / len(truth_losts) if truth_losts else 0.0

    top3_hit = 0
    for lid in truth_losts:
        cand = top_by_lost.get(lid, [])[:3]
        if any((lid, c["found_item_id"]) in truth for c in cand):
            top3_hit += 1
    top3 = top3_hit / len(truth_losts) if truth_losts else 0.0

    high = [r for r in rows if r["band"] == "high"]
    high_false = [r for r in high if (r["lost_item_id"], r["found_item_id"]) not in truth]
    false_alarm = len(high_false) / len(high) if high else 0.0
    precision_high = (len(high) - len(high_false)) / len(high) if high else 0.0

    empty_lost = len([l for l in truth_losts if not top_by_lost.get(l)])
    report = {
        "truth_pairs": len(truth),
        "candidate_rows": flagged,
        "hit_rows": hit,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "top3_recall": round(top3, 3),
        "high_band_rows": len(high),
        "high_band_false": len(high_false),
        "precision_high": round(precision_high, 3),
        "false_alarm_in_high": round(false_alarm, 3),
        "truth_lost_without_candidate": empty_lost,
    }
    return report


def print_report(rep: dict) -> None:
    print("=" * 58)
    print("匹配效果评估（当前配置，标注样本 20 正例 / 其余负例）")
    print("=" * 58)
    labels = [
        ("真值对数", rep["truth_pairs"]),
        ("候选条数（进入展示）", rep["candidate_rows"]),
        ("命中条数", rep["hit_rows"]),
        ("Precision", rep["precision"]),
        ("Recall", rep["recall"]),
        ("Top-3 Recall", rep["top3_recall"]),
        ("高置信条数", rep["high_band_rows"]),
        ("高置信 Precision", rep["precision_high"]),
        ("其中误报", rep["high_band_false"]),
        ("高置信误报率", rep["false_alarm_in_high"]),
        ("无候选的真值失物", rep["truth_lost_without_candidate"]),
    ]
    for k, v in labels:
        print(f"  {k:<22}{v}")
    ok = rep["top3_recall"] >= 0.8 and rep["false_alarm_in_high"] <= 0.2
    print(f"\n  验收判定（Top-3 ≥ 0.80 且 高置信误报 ≤ 0.20）：{'通过' if ok else '未通过，需调权重/阈值'}")


if __name__ == "__main__":
    rep = run()
    print_report(rep)
    out = ROOT / "eval" / "report.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  报告已写入 {out}")

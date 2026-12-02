"""一条命令跑完 S3 → S4：建库、灌数、生成候选、跑评估。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from app import matching, queries, seed               # noqa: E402
from app.db import DB_PATH, init_db                  # noqa: E402
from eval.evaluate import print_report, run          # noqa: E402


def main() -> None:
    print("[1/4] 重建数据库：", DB_PATH)
    conn = init_db(DB_PATH)
    print("[2/4] 灌入种子数据")
    info = seed.build(conn, ROOT / "data" / "truth_pairs.json")
    print(f"      物品 {info['items']} 条，标注真值对 {info['truth_pairs']} 对")
    print("[3/4] 生成匹配候选")
    res = matching.recompute_all(conn)
    print(f"      为 {res['lost_items']} 件失物生成 {res['candidates']} 条候选")
    print("[4/4] 评估")
    rep = run(DB_PATH)
    print_report(rep)
    print("\n示例：失物 #%d 的候选" % 1)
    for c in queries.candidates_of(conn, 1)[:3]:
        print(f"  {c['match_id']:>3}  {c['title']:<12} {c['location_name']:<14} "
              f"score={c['total_score']:.2f}  {c['band']}")
    print("\n下一步：python -m app.web  →  http://127.0.0.1:8000")
    from app.auth import bootstrap
    bootstrap(conn)
    conn.close()


if __name__ == "__main__":
    main()

"""匹配候选生成与落库（S4）：硬过滤 → 五特征加权 → 覆盖层 → 分档 → Top-N。"""
from __future__ import annotations

import sqlite3

from . import scoring
from .db import load_config, now_iso


def _locations(conn: sqlite3.Connection) -> dict:
    return {r["location_id"]: dict(r) for r in conn.execute("SELECT * FROM location").fetchall()}


def _parent_map(conn: sqlite3.Connection) -> dict:
    return {
        r["category_id"]: r["parent_id"]
        for r in conn.execute("SELECT category_id, parent_id FROM category").fetchall()
    }


def generate_for_lost(conn: sqlite3.Connection, lost_id: int, cfg: dict | None = None) -> list[dict]:
    cfg = cfg or load_config(conn)
    locs = _locations(conn)
    parents = _parent_map(conn)
    lost = conn.execute("SELECT * FROM item WHERE item_id = ?", (lost_id,)).fetchone()
    if lost is None or lost["item_type"] != "lost" or lost["status"] not in ("open", "matched"):
        return []
    lost = dict(lost)

    # 硬过滤：类别一致 + 状态开放 + 时间窗口 + 拾获不早于丢失 3 天以上
    # 注：当前数据无子类，类别预过滤用等值；引入子类后放宽为同父类，类别项 0.7 才会生效。
    cats = [lost['category_id']] + [cid for cid in parents if cid != lost['category_id'] and scoring.category_score(lost['category_id'],cid,parents)>0]
    rows = conn.execute(
        """
        SELECT * FROM item
        WHERE item_type = 'found'
          AND status IN ('open', 'matched')
          AND category_id IN (SELECT value FROM json_each(?))
          AND event_date BETWEEN date(?, '-' || ? || ' days') AND date(?, '+' || ? || ' days')
        """,
        (
            __import__('json').dumps(cats),
            lost["event_date"],
            cfg["early_tolerance_days"],
            lost["event_date"],
            cfg["time_window_days"],
        ),
    ).fetchall()

    conn.execute("UPDATE match_record SET active=0 WHERE lost_item_id=? AND status='candidate'", (lost_id,))
    scored = []
    for r in rows:
        found = dict(r)
        decision=conn.execute("SELECT status FROM match_record WHERE lost_item_id=? AND found_item_id=?",(lost_id,found['item_id'])).fetchone()
        if decision and decision['status'] in ('confirmed','rejected'):
            continue
        s = scoring.score_pair(lost, found, cfg, locs[lost["location_id"]],
                               locs[found["location_id"]], parents)
        if not scoring.apply_coverage(s, cfg):
            continue
        if s["band"] == "hidden":
            continue
        s["found_item_id"] = found["item_id"]
        s["found_created"] = found["created_at"]
        scored.append(s)

    scored.sort(key=lambda x: (-x["total_score"], abs(x["delta_days"]), x["found_created"]))
    kept = scored[: int(cfg["max_candidates"])]

    for s in kept:
        _upsert(conn, lost_id, s)
    conn.commit()
    return kept


def _upsert(conn: sqlite3.Connection, lost_id: int, s: dict) -> None:
    """已人工确认/拒绝的组合不覆盖（对应 A.4 的处置黑名单）。"""
    exist = conn.execute(
        "SELECT match_id, status FROM match_record WHERE lost_item_id = ? AND found_item_id = ?",
        (lost_id, s["found_item_id"]),
    ).fetchone()
    if exist and exist["status"] in ("confirmed", "rejected"):
        return
    if exist:
        conn.execute(
            """UPDATE match_record SET c_score=?, p_score=?, t_score=?, color_score=?, desc_score=?,
               total_score=?, band=?, created_at=?, active=1 WHERE match_id=?""",
            (s["c_score"], s["p_score"], s["t_score"], s["color_score"], s["desc_score"],
             s["total_score"], s["band"], now_iso(), exist["match_id"]),
        )
    else:
        conn.execute(
            """INSERT INTO match_record
               (lost_item_id, found_item_id, c_score, p_score, t_score, color_score,
                desc_score, total_score, band, status, created_at)
               VALUES (?,?,?,?,?,?,?,?,?, 'candidate', ?)""",
            (lost_id, s["found_item_id"], s["c_score"], s["p_score"], s["t_score"],
             s["color_score"], s["desc_score"], s["total_score"], s["band"], now_iso()),
        )


def recompute_all(conn: sqlite3.Connection, reset_candidates: bool = False) -> dict:
    """参数变更后批量重跑；已决策的组合保留原判。reset_candidates 供对比实验清空旧候选。"""
    cfg = load_config(conn)
    if reset_candidates:
        conn.execute("DELETE FROM match_record WHERE status = 'candidate'")
        conn.commit()
    lost_ids = [
        r["item_id"]
        for r in conn.execute(
            "SELECT item_id FROM item WHERE item_type='lost' AND status IN ('open','matched')"
        ).fetchall()
    ]
    total = 0
    for lid in lost_ids:
        total += len(generate_for_lost(conn, lid, cfg))
    return {"lost_items": len(lost_ids), "candidates": total}

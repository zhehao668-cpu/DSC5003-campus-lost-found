"""登记、检索、认领与统计查询（S4 查询集 + S5 页面共用）。"""
from __future__ import annotations

import sqlite3

from . import scoring
from .db import load_config, now_iso
from .matching import generate_for_lost

STATUS_TEXT = {
    "open": "待认领",
    "matched": "有候选",
    "claimed": "已认领",
    "closed": "已关闭",
    "cancelled": "已撤销",
}
TYPE_TEXT = {"lost": "丢失", "found": "拾获"}
BAND_TEXT = {"high": "高置信", "candidate": "候选", "hidden": "不展示"}


def register_item(conn: sqlite3.Connection, *, item_type: str, category_id: int, location_id: int,
                  event_date: str, title: str, description: str = "", color: str = "",
                  reporter_id: int | None = None, contact: str = "") -> int:
    from datetime import date
    if item_type not in ('lost', 'found') or not title.strip() or len(title) > 120:
        raise ValueError('请填写有效类型和名称（1–120 字）')
    date.fromisoformat(event_date)
    if len(description) > 3000 or len(contact) > 200 or len(color) > 30:
        raise ValueError('输入内容过长')
    for table, field, value in [('category','category_id',category_id), ('location','location_id',location_id)]:
        if not conn.execute(f'SELECT 1 FROM {table} WHERE {field}=?',(value,)).fetchone():
            raise ValueError('类别或地点不存在')
    kw = scoring.keywords_of(title, description, color)
    cur = conn.execute(
        """INSERT INTO item (item_type, category_id, location_id, event_date, color, title,
                             description, keywords, status, reporter_id, contact, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?, 'open', ?, ?, ?, ?)""",
        (item_type, category_id, location_id, event_date, color or None, title,
         description or None, kw, reporter_id, contact or None, now_iso(), now_iso()),
    )
    item_id = cur.lastrowid
    conn.execute(
        """INSERT INTO item_status_log (item_id, from_status, to_status, operator_id, note, created_at)
           VALUES (?, 'open', 'open', ?, '登记', ?)""",
        (item_id, reporter_id, now_iso()),
    )
    conn.commit()
    if item_type == "lost":
        generate_for_lost(conn, item_id)
    else:
        # 新拾获物同样要立刻给同类别、时间窗口内的开放失物出候选，否则拾获方登记后失主端看不到
        cfg = load_config(conn)
        lost_ids = [
            r["item_id"]
            for r in conn.execute(
                """SELECT item_id FROM item
                   WHERE item_type = 'lost' AND status IN ('open', 'matched')
                     AND (category_id = ? OR category_id IN (SELECT category_id FROM category WHERE parent_id=(SELECT parent_id FROM category WHERE category_id=?)))
                     AND ABS(julianday(event_date) - julianday(?)) <= ?
                     AND julianday(?) >= julianday(event_date) - ?""",
                (category_id, category_id, event_date, cfg["time_window_days"], event_date,
                 cfg["early_tolerance_days"]),
            ).fetchall()
        ]
        for lid in lost_ids:
            generate_for_lost(conn, lid, cfg)
    return item_id


def search_items(conn: sqlite3.Connection, q: str = "", item_type: str = "", status: str = "", *, category_id="", location_id="", start="", end="", color="", page=1, per_page=20) -> list[dict]:
    sql = "SELECT i.*, c.name AS category_name, l.name AS location_name, l.zone, l.building FROM item i " \
          "JOIN category c ON c.category_id = i.category_id " \
          "JOIN location l ON l.location_id = i.location_id WHERE 1=1"
    args: list = []
    if item_type:
        sql += " AND i.item_type = ?"
        args.append(item_type)
    if status:
        sql += " AND i.status = ?"
        args.append(status)
    if q:
        sql += " AND (i.title LIKE ? OR i.description LIKE ? OR i.keywords LIKE ? OR c.name LIKE ? OR l.name LIKE ?)"
        like = f"%{q}%"
        args.extend([like] * 5)
    for field, val, op in [('category_id',category_id,'='),('location_id',location_id,'='),('event_date',start,'>='),('event_date',end,'<='),('color',color,'=')]:
        if val:
            sql += f" AND i.{field} {op} ?"
            args.append(val)
    sql += " ORDER BY i.event_date DESC, i.item_id DESC LIMIT ? OFFSET ?"
    args.extend([min(100,max(1,int(per_page))), (max(1,int(page))-1)*min(100,max(1,int(per_page)))])
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def get_item(conn: sqlite3.Connection, item_id: int) -> dict | None:
    r = conn.execute(
        """SELECT i.*, c.name AS category_name, l.name AS location_name, l.zone, l.building, l.floor
           FROM item i JOIN category c ON c.category_id = i.category_id
           JOIN location l ON l.location_id = i.location_id WHERE i.item_id = ?""",
        (item_id,),
    ).fetchone()
    return dict(r) if r else None


def candidates_of(conn: sqlite3.Connection, lost_id: int) -> list[dict]:
    rows = conn.execute(
        """SELECT m.*, i.title, i.description, i.event_date, i.color, c.name AS category_name,
                  l.name AS location_name, l.zone, i.item_id AS found_item_id2
           FROM match_record m
           JOIN item i ON i.item_id = m.found_item_id
           JOIN category c ON c.category_id = i.category_id
           JOIN location l ON l.location_id = i.location_id
           WHERE m.lost_item_id = ? AND (m.active=1 OR m.status<>'candidate') ORDER BY m.total_score DESC, m.match_id""",
        (lost_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def confirm_match(conn, match_id, operator_id=None, note=""):
    try:
        conn.execute('BEGIN IMMEDIATE')
        m=conn.execute('SELECT * FROM match_record WHERE match_id=?',(match_id,)).fetchone()
        if not m or m['status'] != 'candidate' or not m['active']:
            raise ValueError('该候选已处置或已失效')
        items=conn.execute('SELECT * FROM item WHERE item_id IN (?,?)',(m['lost_item_id'],m['found_item_id'])).fetchall()
        if len(items)!=2 or any(x['status'] not in ('open','matched') for x in items):
            raise ValueError('物品已认领或已关闭，不能重复确认')
        conn.execute("UPDATE match_record SET status='confirmed',decided_by=? WHERE match_id=?",(operator_id,match_id))
        for it in items:
            conn.execute("UPDATE item SET status='claimed',updated_at=? WHERE item_id=?",(now_iso(),it['item_id']))
            conn.execute("INSERT INTO item_status_log(item_id,from_status,to_status,match_id,operator_id,note,created_at) VALUES (?,?,?,?,?,?,?)",(it['item_id'],it['status'],'claimed',match_id,operator_id,note or '核验认领',now_iso()))
        conn.execute("UPDATE match_record SET status='rejected',decided_by=? WHERE status='candidate' AND match_id<>? AND (lost_item_id=? OR found_item_id=?)",(operator_id,match_id,m['lost_item_id'],m['found_item_id']))
        conn.execute("UPDATE claim SET status=CASE WHEN match_id=? THEN 'approved' ELSE 'rejected' END,reviewed_by=?,review_note=?,reviewed_at=? WHERE status='pending' AND match_id IN (SELECT match_id FROM match_record WHERE lost_item_id=? OR found_item_id=?)",(match_id,operator_id,note,now_iso(),m['lost_item_id'],m['found_item_id']))
        conn.commit()
        return {'ok':True,'msg':'认领审核通过，状态已同步更新'}
    except Exception:
        conn.rollback()
        raise


def reject_match(conn: sqlite3.Connection, match_id: int, operator_id: int | None = None) -> dict:
    conn.execute(
        "UPDATE match_record SET status='rejected', decided_by=?, created_at=? "
        "WHERE match_id=? AND status='candidate'",
        (operator_id, now_iso(), match_id),
    )
    conn.commit()
    return {"ok": True, "msg": "已标记为不匹配"}


def finish_item(conn, item_id, user, state):
    it=get_item(conn,item_id)
    if not it:raise ValueError('物品不存在')
    if state not in ('cancelled','closed'):raise ValueError('状态无效')
    if user['role'] not in ('staff','admin') and (it['reporter_id']!=user['user_id'] or state!='cancelled'):
        raise PermissionError('只能撤销本人登记')
    if it['status'] not in ('open','matched'):raise ValueError('已结束记录不能再次处理')
    with conn:
        conn.execute('UPDATE item SET status=?,updated_at=? WHERE item_id=?',(state,now_iso(),item_id))
        conn.execute('INSERT INTO item_status_log(item_id,from_status,to_status,operator_id,note,created_at) VALUES (?,?,?,?,?,?)',(item_id,it['status'],state,user['user_id'],'用户撤销' if state=='cancelled' else '工作人员关闭',now_iso()))
        conn.execute("UPDATE match_record SET active=0 WHERE status='candidate' AND (lost_item_id=? OR found_item_id=?)",(item_id,item_id))
        conn.execute("UPDATE claim SET status='rejected',reviewed_by=?,review_note='物品登记已结束',reviewed_at=? WHERE status='pending' AND match_id IN (SELECT match_id FROM match_record WHERE lost_item_id=? OR found_item_id=?)",(user['user_id'],now_iso(),item_id,item_id))

def stats(conn: sqlite3.Connection) -> dict:
    by_status = {r["status"]: r["n"] for r in conn.execute(
        "SELECT status, COUNT(*) n FROM item GROUP BY status").fetchall()}
    by_type = {r["item_type"]: r["n"] for r in conn.execute(
        "SELECT item_type, COUNT(*) n FROM item GROUP BY item_type").fetchall()}
    by_cat = [dict(r) for r in conn.execute(
        """SELECT c.name, SUM(i.item_type='lost') AS lost, SUM(i.item_type='found') AS found
           FROM item i JOIN category c ON c.category_id=i.category_id
           GROUP BY c.category_id ORDER BY lost DESC""").fetchall()]
    by_band = {r["band"]: r["n"] for r in conn.execute(
        "SELECT band, COUNT(*) n FROM match_record WHERE active=1 AND status='candidate' GROUP BY band").fetchall()}
    total_matches = conn.execute("SELECT COUNT(*) n FROM match_record WHERE active=1 AND status='candidate'").fetchone()["n"]
    confirmed = conn.execute("SELECT COUNT(*) n FROM match_record WHERE status='confirmed'").fetchone()["n"]
    lost_total = by_type.get("lost", 0)
    claim_rate = (confirmed / lost_total) if lost_total else 0.0
    avg_day_gap = conn.execute(
        """SELECT AVG(ABS(julianday(f.event_date) - julianday(l.event_date))) d
           FROM match_record m JOIN item l ON l.item_id=m.lost_item_id
           JOIN item f ON f.item_id=m.found_item_id WHERE m.status='confirmed'"""
    ).fetchone()["d"]
    top_locs = [dict(r) for r in conn.execute(
        """SELECT l.name, COUNT(*) n FROM item i JOIN location l ON l.location_id=i.location_id
           WHERE i.item_type='found' GROUP BY l.location_id ORDER BY n DESC LIMIT 5""").fetchall()]
    return {
        "by_status": by_status, "by_type": by_type, "by_cat": by_cat, "by_band": by_band,
        "total_matches": total_matches, "confirmed": confirmed,
        "claim_rate": round(claim_rate, 3), "avg_day_gap": round(avg_day_gap or 0, 1),
        "top_locs": top_locs,
    }

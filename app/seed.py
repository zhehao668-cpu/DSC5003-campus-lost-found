"""种子数据生成（S3）：60 条丢失 + 60 条拾获，含 20 对真匹配与 10 组硬干扰。

固定随机种子，任何机器重跑结果一致；真值对写入 data/truth_pairs.json 供评估使用。
"""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

from . import scoring

BASE = date(2026, 11, 1)
SEED = 20261130
rng = random.Random(SEED)

CATS = [
    ("雨伞", ["折叠伞", "长柄伞", "自动伞"]),
    ("水杯", ["保温杯", "玻璃水杯", "马克杯"]),
    ("电子设备", ["笔记本电脑", "充电宝", "平板电脑", "无线鼠标"]),
    ("证件与卡包", ["学生证", "八达通卡", "卡包", "身份证"]),
    ("钥匙", ["钥匙串", "车钥匙", "宿舍钥匙"]),
    ("衣物", ["外套", "卫衣", "围巾", "棒球帽"]),
    ("背包", ["双肩包", "帆布袋", "手提包"]),
    ("文具", ["计算器", "文具袋", "笔记本"]),
    ("耳机", ["无线耳机", "头戴耳机"]),
    ("书籍", ["教材", "习题册", "专业书"]),
]

LOCS = [
    ("图书馆一层大厅", "图书馆", "一层公共区", 1),
    ("图书馆三层自习区", "图书馆", "三层阅读区", 3),
    ("图书馆四层书库", "图书馆", "四层书库", 4),
    ("教学楼A座101", "教学楼A", "A座西侧", 1),
    ("教学楼A座机房", "教学楼A", "A座东侧", 2),
    ("教学楼B座报告厅", "教学楼B", "B座南区", 1),
    ("食堂一层窗口", "食堂", "一层就餐区", 1),
    ("食堂二层靠窗", "食堂", "二层就餐区", 2),
    ("体育馆羽毛球场", "体育馆", "球类区", 1),
    ("体育馆更衣室", "体育馆", "更衣区", -1),
    ("学生宿舍7栋门口", "宿舍7栋", "公共区", 1),
    ("行政楼办事大厅", "行政楼", "办事区", 1),
]

DETAIL = {
    "雨伞": ["伞柄有磨损", "伞面有卡通图案", "伞套还在", "骨架有点松", "伞柄缠了胶带"],
    "水杯": ["杯身有贴纸", "杯盖有划痕", "带吸管", "杯底有名字贴", "容量大约500毫升"],
    "电子设备": ["屏幕有保护膜", "外壳有刮痕", "贴了学校资产标签", "带着充电线", "键盘有几处磨损"],
    "证件与卡包": ["卡套是深色的", "内有两张校园卡", "卡面有照片", "背面写了名字", "夹着一张收据"],
    "钥匙": ["钥匙扣是金属的", "挂着一个小挂件", "共三把钥匙", "钥匙圈有点变形"],
    "衣物": ["袖口有污渍", "帽檐有折痕", "内衬写了名字", "拉链不太顺", "口袋里有一张纸巾"],
    "背包": ["肩带一处线头", "侧袋有水瓶", "拉链挂着小锁", "内侧有笔袋", "背带颜色略深"],
    "文具": ["外壳有贴纸", "按键磨损明显", "里面有红笔", "封皮写了名字", "有几页折角"],
    "耳机": ["充电盒有划痕", "耳机套是白色的", "线材有点发黄", "有轻微磕碰", "刻了一行小字"],
    "书籍": ["封面有折角", "内页有笔记", "夹着书签", "贴了二手标签", "书脊有一道裂痕"],
}

COLORS = ["黑色", "白色", "蓝色", "红色", "灰色", "绿色", "黄色", "粉色", "棕色", "透明"]


def _rec(kind, cat_id, cat_name, loc, d, color, name, desc, reporter, pair_id=None):
    return {
        "item_type": kind, "category_id": cat_id, "location_id": loc[0],
        "event_date": d.isoformat(), "color": color,
        "title": f"{color}{name}", "description": desc,
        "reporter_id": reporter, "pair_id": pair_id,
    }


def build_records() -> list[dict]:
    rng.seed(SEED)
    cats = [(i + 1, name, names) for i, (name, names) in enumerate(CATS)]
    locs = [(i + 1, *v) for i, v in enumerate(LOCS)]
    recs: list[dict] = []

    # 1) 20 对真匹配：同一物品两次登记，日期差 0–3 天，地点相同或同建筑同区
    for p in range(20):
        cat_id, cat_name, names = rng.choice(cats)
        loc = rng.choice(locs)
        color = rng.choice(["黑色", "白色", "蓝色", "红色", "灰色"])
        name = rng.choice(names)
        det = rng.sample(DETAIL[cat_name], 3)
        d0 = BASE + timedelta(days=rng.randint(0, 38))
        d1 = d0 + timedelta(days=rng.randint(0, 3))
        sib = [l for l in locs if l[2] == loc[2] and l[3] == loc[3] and l[0] != loc[0]]
        loc_found = sib[0] if (sib and rng.random() < 0.4) else loc
        recs.append(_rec("lost", cat_id, cat_name, loc, d0, color, name,
                         f"{color}{name}，{det[0]}，{det[1]}，{det[2]}", 4, p))
        recs.append(_rec("found", cat_id, cat_name, loc_found, d1, color, name,
                         f"捡到{color}的{name}，{det[1]}，{det[2]}，{det[0]}", 1, p))

    # 2) 10 组硬干扰：同类、同址、日期相邻，但颜色与细节都不同（不该被判为高置信）
    for _ in range(10):
        cat_id, cat_name, names = rng.choice(cats)
        loc = rng.choice(locs)
        name = rng.choice(names)
        d0 = BASE + timedelta(days=rng.randint(0, 37))
        recs.append(_rec("lost", cat_id, cat_name, loc, d0, "黑色", name,
                         f"黑色{name}，{DETAIL[cat_name][0]}", 4))
        recs.append(_rec("found", cat_id, cat_name, loc, d0 + timedelta(days=1), "白色", name,
                         f"白色{name}，{DETAIL[cat_name][2]}", 1))

    # 3) 补齐到各 60 条：随机噪声
    def noise(kind):
        cat_id, cat_name, names = rng.choice(cats)
        loc = rng.choice(locs)
        color = rng.choice(COLORS)
        name = rng.choice(names)
        det = rng.sample(DETAIL[cat_name], 2)
        d = BASE + timedelta(days=rng.randint(0, 40))
        return _rec(kind, cat_id, cat_name, loc, d, color, name,
                    f"{color}{name}，" + "，".join(det), rng.choice([1, 2, 4]))

    while sum(1 for r in recs if r["item_type"] == "lost") < 60:
        recs.append(noise("lost"))
    while sum(1 for r in recs if r["item_type"] == "found") < 60:
        recs.append(noise("found"))

    rng.shuffle(recs)
    for i, r in enumerate(recs, start=1):
        r["item_id"] = i
    return recs, cats, locs


def build(conn, truth_path: Path) -> dict:
    from .db import now_iso

    recs, cats, locs = build_records()
    for cid, name, _ in cats:
        conn.execute("INSERT INTO category (category_id, name) VALUES (?,?)", (cid, name))
    for lid, name, building, zone, floor in locs:
        conn.execute("INSERT INTO location (location_id, name, building, zone, floor) VALUES (?,?,?,?,?)",
                     (lid, name, building, zone, floor))
    for i, (name, role) in enumerate([("值班员-李", "staff"), ("值班员-周", "staff"),
                                      ("管理员-陈", "admin"), ("失主-王", "reporter"),
                                      ("失主-刘", "reporter")], start=1):
        conn.execute("INSERT INTO app_user (user_id, name, role) VALUES (?,?,?)", (i, name, role))

    for r in recs:
        kw = scoring.keywords_of(r["title"], r["description"], r["color"])
        conn.execute(
            """INSERT INTO item (item_id, item_type, category_id, location_id, event_date, color,
                                 title, description, keywords, status, reporter_id, contact,
                                 created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?, 'open', ?, ?, ?, ?)""",
            (r["item_id"], r["item_type"], r["category_id"], r["location_id"], r["event_date"],
             r["color"], r["title"], r["description"], kw, r["reporter_id"],
             "demo@cityu.edu.hk", now_iso(), now_iso()),
        )
    conn.commit()

    truth, by_pair = [], {}
    for r in recs:
        if r["pair_id"] is not None:
            by_pair.setdefault(r["pair_id"], {})[r["item_type"]] = r["item_id"]
    for p, d in by_pair.items():
        if "lost" in d and "found" in d:
            truth.append({"lost": d["lost"], "found": d["found"]})
    truth_path.parent.mkdir(parents=True, exist_ok=True)
    truth_path.write_text(json.dumps(truth, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"items": len(recs), "truth_pairs": len(truth)}

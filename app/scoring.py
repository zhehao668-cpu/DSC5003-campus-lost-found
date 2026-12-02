"""分项打分（附录 A.2 完整版五特征，权重全部来自 matching_config）。

描述相似度用字符二元组 Jaccard：无分词环境下的降级实现，接口与 keywords 列一致，
换 jieba 只需替换 tokenize()。
"""
from __future__ import annotations

import re

STOP = set("的了在是我有和就不都一个上也很到说要去你会着没看好自己这那什么为与及其之")
ASCII_W = re.compile(r"[a-z0-9]+")
HAN = re.compile(r"[\u4e00-\u9fff]")


# ---------------------------------------------------------------- 描述相似度
def tokenize(text: str) -> list[str]:
    if not text:
        return []
    low = text.lower()
    tokens = [w for w in ASCII_W.findall(low) if len(w) >= 2]
    han = [c for c in HAN.findall(low) if c not in STOP]
    tokens.extend(han)
    tokens.extend(han[i] + han[i + 1] for i in range(len(han) - 1))
    return tokens


def keywords_of(*fields: str) -> str:
    """登记时调用：名称、描述、颜色拼成 token 串写入 item.keywords。"""
    return " ".join(dict.fromkeys(tokenize(" ".join(f for f in fields if f))))


def jaccard(a: str, b: str) -> float:
    sa, sb = set(a.split()), set(b.split())
    if not sa or not sb:
        return 0.5                       # 信息缺失取中性分，不判 0
    return len(sa & sb) / len(sa | sb)


# ---------------------------------------------------------------- 分项
def category_score(lost_cat: int, found_cat: int, parent_of: dict) -> float:
    """同类别 1；同父类不同子类 0.7；完全不同兜底 0。"""
    if lost_cat == found_cat:
        return 1.0
    lp, fp = parent_of.get(lost_cat), parent_of.get(found_cat)
    if lp is not None and lp == fp:
        return 0.7
    return 0.0


def location_score(lost_loc: dict, found_loc: dict) -> float:
    if found_loc["location_id"] == lost_loc["location_id"]:
        return 1.0
    if found_loc['building'] == lost_loc['building']:
        if found_loc.get('floor') is not None and found_loc.get('floor') == lost_loc.get('floor'):
            return 1.0
        return 0.8
    if found_loc["zone"] == lost_loc["zone"]:
        return 0.5
    return 0.0


def color_score(lost_color: str | None, found_color: str | None) -> float:
    if not lost_color or not found_color:
        return 0.5                       # 任一侧没填，取中性分
    aliases={'black':'黑色','white':'白色','blue':'蓝色','red':'红色','green':'绿色','gray':'灰色','grey':'灰色','yellow':'黄色','pink':'粉色','brown':'棕色','orange':'橙色','purple':'紫色','transparent':'透明'}
    def normalize(value):
        value=value.lower().strip()
        return aliases.get(value,value if value.endswith('色') or value=='透明' else value+'色')
    a,b=normalize(lost_color),normalize(found_color)
    known=set(aliases.values())
    if a not in known or b not in known:return 0.5
    if a==b:return 1.0
    families=[{'蓝色','紫色'},{'红色','粉色','橙色'},{'黑色','灰色'},{'黄色','棕色'}]
    return 0.5 if any(a in f and b in f for f in families) else 0.0


def time_score(delta_days: int) -> float:
    d = abs(delta_days)
    if d <= 1:
        return 1.0
    if d <= 3:
        return 0.8
    if d <= 7:
        return 0.5
    if d <= 14:
        return 0.2
    return 0.0


def days_between(a: str, b: str) -> int:
    from datetime import date

    ya, ma, da = (int(x) for x in a.split("-"))
    yb, mb, db = (int(x) for x in b.split("-"))
    return (date(ya, ma, da) - date(yb, mb, db)).days


# ---------------------------------------------------------------- 总分与分档
def band_of(total: float, cfg: dict) -> str:
    if total >= cfg["band_high"]:
        return "high"
    if total >= cfg["band_candidate"]:
        return "candidate"
    return "hidden"


def score_pair(lost: dict, found: dict, cfg: dict, lost_loc: dict, found_loc: dict,
               parent_of: dict) -> dict:
    c = category_score(lost["category_id"], found["category_id"], parent_of)
    p = location_score(lost_loc, found_loc)
    dt = days_between(found["event_date"], lost["event_date"])
    t = time_score(dt)
    col = color_score(lost["color"], found["color"])
    d = jaccard(found["keywords"] or "", lost["keywords"] or "")
    total = (cfg["w_category"] * c + cfg["w_location"] * p + cfg["w_time"] * t
             + cfg["w_color"] * col + cfg["w_desc"] * d)
    return {
        "c_score": round(c, 2),
        "p_score": round(p, 2),
        "t_score": round(t, 2),
        "color_score": round(col, 2),
        "desc_score": round(d, 2),
        "total_score": round(total, 2),
        "band": band_of(round(total, 2), cfg),
        "delta_days": dt,
    }


def apply_coverage(s: dict, cfg: dict) -> bool:
    """A.4 覆盖规则，后处理层；返回 False 表示该候选应剔除。

    刻意牺牲分数单调性，换取少数明显不合理的结果被纠正，报告中须说明。
    """
    if not cfg.get("coverage_enabled"):
        return True
    # 规则 1：类别与颜色同时冲突 → 剔除
    if s["c_score"] <= 0 and s["color_score"] <= 0:
        return False
    # 规则 2：描述很像但时间差太大 → 不得高置信
    if s["desc_score"] >= 0.6 and abs(s["delta_days"]) > 14 and s["band"] == "high":
        s["band"] = "candidate"
    # 规则 3：类别、地点、颜色三项全中，且描述不是明显矛盾 → 抬到高置信下限
    # （加 desc ≥ 0.45 的限制：否则同色同址的干扰组合也会被抬成高置信，实测会引入误报）
    if (s["c_score"] == 1.0 and s["p_score"] == 1.0 and s["color_score"] == 1.0
            and s["desc_score"] >= 0.45 and abs(s["delta_days"]) <= 14):
        if s["total_score"] < cfg["band_high"]:
            s["total_score"] = round(cfg["band_high"], 2)
            s["band"] = "high"
    return True

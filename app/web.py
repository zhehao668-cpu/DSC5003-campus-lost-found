"""S5 端到端 v1：标准库 HTTP 服务，页面接入查询（登记 → 候选 → 认领 → 看板）。

启动：python -m app.web   浏览器打开 http://127.0.0.1:8000
"""
from __future__ import annotations

import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import matching, queries, scoring
from .db import DB_PATH, connect, load_config, now_iso

CSS = """
body{font-family:"Segoe UI","Microsoft YaHei",sans-serif;margin:0;background:#f5f6f8;color:#222}
header{background:#1f3a5f;color:#fff;padding:14px 24px;display:flex;gap:24px;align-items:center}
header a{color:#fff;text-decoration:none;font-size:14px;opacity:.85}
header a:hover{opacity:1;text-decoration:underline}
main{max-width:1080px;margin:24px auto;padding:0 16px}
.card{background:#fff;border-radius:8px;padding:18px 20px;margin-bottom:18px;box-shadow:0 1px 3px rgba(0,0,0,.08)}
h1{font-size:20px;margin:0 0 12px}
h2{font-size:16px;margin:0 0 10px;color:#1f3a5f}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border-bottom:1px solid #e6e8ec;padding:8px 6px;text-align:left}
th{background:#f2f4f7;font-weight:600}
.badge{display:inline-block;padding:2px 8px;border-radius:10px;font-size:12px}
.high{background:#e6f6ec;color:#1d7a3f}.candidate{background:#fff4e0;color:#96610a}
.rejected{background:#f1f2f4;color:#777}.claimed{background:#e8eefc;color:#28529e}
form.inline{display:inline}
input,select,textarea{padding:6px 8px;border:1px solid #cfd4dc;border-radius:5px;font-size:13px;font-family:inherit}
button{padding:6px 12px;border:0;border-radius:5px;background:#1f3a5f;color:#fff;font-size:13px;cursor:pointer}
button.ghost{background:#eef1f5;color:#1f3a5f}
.kpi{display:flex;gap:14px;flex-wrap:wrap}
.kpi div{flex:1;min-width:130px;background:#fafbfc;border:1px solid #eceff3;border-radius:6px;padding:12px}
.kpi b{display:block;font-size:22px;color:#1f3a5f}
.bar{background:#1f3a5f;height:12px;border-radius:6px}
.muted{color:#8a8f98;font-size:12px}
"""


from contextvars import ContextVar
from pathlib import Path
from . import auth, claims
from urllib.parse import urlencode
from datetime import date
USER = ContextVar('user', default=None)
CSS = Path(__file__).with_name('style.css').read_text(encoding='utf-8')

def page(title, body):
    u=USER.get()
    account=(f"<a href='/claims'>认领申请</a><span class='muted'>{html.escape(u['name'])} · {u['role']}</span><form class='inline' method='post' action='/logout'><button class='ghost'>退出</button></form>" if u else "<a href='/login'>登录工作台</a>")
    admin="<a href='/settings'>匹配参数</a><a href='/export'>导出 CSV</a>" if u and u['role']=='admin' else ''
    if u:
        body=body.replace("method='post'", "method='post'").replace('method="post"','method="post"')
        import re
        body=re.sub(r'(<form[^>]*method=[\'"]post[\'"][^>]*>)',lambda m:m.group(1)+f"<input type='hidden' name='csrf' value='{u['csrf']}'>",body)
        account=account.replace("<button",f"<input type='hidden' name='csrf' value='{u['csrf']}'><button")
    body=body.replace('<table',"<div class='table-wrap'><table").replace('</table>','</table></div>')
    return f"<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'><title>{html.escape(title)} · 归物</title><style>{CSS}</style></head><body><header><strong><a href='/'>归物 Campus Lost & Found</a></strong><a href='/items'>物品大厅</a><a href='/new?type=lost'>我要报失</a><a href='/new?type=found'>拾获上交</a><a href='/stats'>数据看板</a>{admin}{account}</header><main>{body}</main><footer>DSC5003 数据库应用项目　演示数据为合成样本 · 匹配分数用于辅助人工核验</footer></body></html>".encode('utf-8')


STATUS_CLS = {"open": "candidate", "matched": "candidate", "claimed": "claimed",
              "closed": "rejected", "cancelled": "rejected"}
MATCH_STATUS_TEXT = {"candidate": "待处置", "confirmed": "已确认", "rejected": "已排除"}


def badge(text: str, cls: str) -> str:
    return f'<span class="badge {cls}">{html.escape(text)}</span>'


def index(conn) -> bytes:
    st = queries.stats(conn)
    recent = queries.search_items(conn,per_page=8)
    rows = "".join(
        f"<tr><td>{r['item_id']}</td><td>{queries.TYPE_TEXT[r['item_type']]}</td>"
        f"<td>{html.escape(r['title'])}</td><td>{html.escape(r['category_name'])}</td>"
        f"<td>{html.escape(r['location_name'])}</td><td>{r['event_date']}</td>"
        f"<td>{badge(queries.STATUS_TEXT[r['status']], STATUS_CLS.get(r['status'], ''))}</td>"
        f"<td><a href='/item/{r['item_id']}'>查看</a></td></tr>"
        for r in recent
    )
    body = f"""<section class="hero"><div class="eyebrow">CAMPUS LOST AND FOUND</div><h1>让每一件遗失物品有迹可循</h1><p>登记线索、查看候选，由值班人员核验后完成认领。</p><a href="/new?type=lost">登记失物 →</a>　<a href="/items?type=found">浏览拾获物 →</a></section><div class="card"><h1>校园概览</h1>
<div class="kpi">
<div><span class="muted">丢失登记</span><b>{st['by_type'].get('lost', 0)}</b></div>
<div><span class="muted">拾获登记</span><b>{st['by_type'].get('found', 0)}</b></div>
<div><span class="muted">待认领</span><b>{st['by_status'].get('open', 0)}</b></div>
<div><span class="muted">已认领</span><b>{st['by_status'].get('claimed', 0)}</b></div>
<div><span class="muted">候选记录</span><b>{st['total_matches']}</b></div>
<div><span class="muted">认领率</span><b>{st['claim_rate']:.0%}</b></div>
</div></div>
<div class="card"><h2>最近登记</h2><table><tr><th>ID</th><th>类型</th><th>名称</th>
<th>类别</th><th>地点</th><th>日期</th><th>状态</th><th></th></tr>{rows}</table></div>
<div class="card"><h2>操作</h2>
<form class="inline" method="post" action="/recompute">
<button class="ghost">重跑匹配（参数变更后使用）</button></form></div>"""
    if not USER.get() or USER.get()['role']!='admin':
        body=body[:body.index('<div class="card"><h2>操作</h2>')]
    return page("校园失物招领 · 首页", body)


def item_list(conn, q: str, item_type: str, status: str, filters=None) -> bytes:
    filters=filters or {}
    current_page=max(1,int(filters.get('page',1)))
    rows = queries.search_items(conn, q=q, item_type=item_type, status=status, **filters)
    trs = "".join(
        f"<tr><td>{r['item_id']}</td><td>{html.escape(r['title'])}</td>"
        f"<td>{html.escape(r['category_name'])}</td><td>{html.escape(r['location_name'])}</td>"
        f"<td>{r['event_date']}</td><td>{html.escape((r['description'] or '')[:42])}</td>"
        f"<td>{badge(queries.STATUS_TEXT[r['status']], STATUS_CLS.get(r['status'], ''))}</td>"
        f"<td><a href='/item/{r['item_id']}'>查看</a></td></tr>"
        for r in rows
    )
    sel = lambda v, cur: "selected" if v == cur else ""   # noqa: E731
    body = f"""<div class="card"><h1>登记列表（{len(rows)} 条）</h1>
<form method="get" action="/items">
<input name="q" placeholder="按名称、描述、类别、地点搜索" value="{html.escape(q)}" size="32">
<select name="type"><option value="" {sel('', item_type)}>全部类型</option>
<option value="lost" {sel('lost', item_type)}>丢失</option>
<option value="found" {sel('found', item_type)}>拾获</option></select>
<select name="status"><option value="" {sel('', status)}>全部状态</option>
<option value="open" {sel('open', status)}>待认领</option>
<option value="claimed" {sel('claimed', status)}>已认领</option></select>
<p><label>类别 ID <input name="category_id" size="3" value="{html.escape(str(filters.get('category_id','')))}"></label><label>地点 ID <input name="location_id" size="3" value="{html.escape(str(filters.get('location_id','')))}"></label><label>起始日期 <input type="date" name="start" value="{html.escape(filters.get('start',''))}"></label><label>结束日期 <input type="date" name="end" value="{html.escape(filters.get('end',''))}"></label><label>颜色 <input name="color" size="6" value="{html.escape(filters.get('color',''))}"></label></p><button>筛选</button></form><p class="muted">每页 20 条，按日期与编号倒序。类别和地点编号见登记表单。</p></div>
<div class="card"><table><tr><th>ID</th><th>名称</th><th>类别</th><th>地点</th><th>日期</th>
<th>描述</th><th>状态</th><th></th></tr>{trs}</table><div class="pager"><a href="/items?{html.escape(urlencode(dict(filters,q=q,type=item_type,status=status,page=max(1,current_page-1))))}">上一页</a><span>第 {current_page} 页 · 本页 {len(rows)} 条</span><a href="/items?{html.escape(urlencode(dict(filters,q=q,type=item_type,status=status,page=current_page+1)))}">下一页</a></div></div>"""
    return page("登记列表", body)


def new_form(conn, item_type: str) -> bytes:
    cats = conn.execute("SELECT category_id, name FROM category ORDER BY category_id").fetchall()
    locs = conn.execute("SELECT location_id, name FROM location ORDER BY location_id").fetchall()
    opt_c = "".join(f"<option value='{c['category_id']}'>{c['category_id']} · {html.escape(c['name'])}</option>" for c in cats)
    opt_l = "".join(f"<option value='{l['location_id']}'>{l['location_id']} · {html.escape(l['name'])}</option>" for l in locs)
    label = "报失登记" if item_type == "lost" else "拾获上交"
    body = f"""<div class="card"><h1>{label}</h1>
<form method="post" action="/items">
<input type="hidden" name="item_type" value="{item_type}">
<p><label>类别 <select name="category_id">{opt_c}</select></label>
<label>地点 <select name="location_id">{opt_l}</select></label></p>
<p><label>名称 <input name="title" size="28" placeholder="例如：黑色折叠伞" required></label>
<label>颜色 <input name="color" size="10" placeholder="黑色"></label></p>
<p><label>日期 <input type="date" name="event_date" value="{now_iso()[:10]}" required></label>
<label>联系方式 <input name="contact" size="22" placeholder="邮箱或电话"></label></p>
<p><label>描述<br><textarea name="description" rows="3" cols="70"
placeholder="写了什么、有什么特征，越具体匹配越准"></textarea></label></p>
<p><button>提交登记</button></p></form></div>"""
    return page(label, body)


def item_detail(conn, item_id: int) -> bytes:
    it = queries.get_item(conn, item_id)
    if it is None:
        return page("未找到", "<div class='card'>该记录不存在。</div>")
    cand_html = ""
    if it["item_type"] == "lost":
        cands = queries.candidates_of(conn, item_id)
        if cands:
            trs = ""
            for c in cands:
                cls = {"high": "high", "candidate": "candidate"}.get(c["band"], "rejected")
                actions = ""
                if c["status"] == "candidate" and USER.get() and USER.get()["role"] in ("admin","staff"):
                    actions = (f"<form class='inline' method='post' action='/claim'>"
                               f"<input type='hidden' name='match_id' value='{c['match_id']}'>"
                               f"<button>确认认领</button></form> "
                               f"<form class='inline' method='post' action='/reject'>"
                               f"<input type='hidden' name='match_id' value='{c['match_id']}'>"
                               f"<button class='ghost'>不是这个</button></form>")
                elif c["status"] == "candidate" and USER.get() and USER.get()['user_id'] == it['reporter_id']:
                    actions = f"<form method='post' action='/apply'><input type='hidden' name='match_id' value='{c['match_id']}'><textarea name='evidence' rows='2' placeholder='填写未公开的特征等所有权佐证' minlength='8' required></textarea><button>申请认领</button></form>"
                else:
                    actions = html.escape(MATCH_STATUS_TEXT.get(c["status"], c["status"]))
                trs += (f"<tr><td>{c['match_id']}</td><td>{html.escape(c['title'])}</td>"
                        f"<td>{html.escape(c['location_name'])}</td>"
                        f"<td>{c['event_date']}</td><td>{c['total_score']:.2f}</td>"
                        f"<td>{badge(queries.BAND_TEXT[c['band']], cls)}</td>"
                        f"<td class='muted'>类别 {c['c_score']} / 地点 {c['p_score']} / 时间 {c['t_score']}"
                        f" / 颜色 {c['color_score']} / 描述 {c['desc_score']}</td>"
                        f"<td>{actions}</td></tr>")
            cand_html = f"""<div class="card"><h2>匹配候选</h2>
<table><tr><th>#</th><th>拾获记录</th><th>地点</th><th>拾获日期</th><th>Score</th>
<th>档位</th><th>分项</th><th>处置</th></tr>{trs}</table>
<p class="muted">Score 为加权相似度，不是概率；高置信 ≥{load_config(conn)["band_high"]:.2f}，候选 ≥{load_config(conn)["band_candidate"]:.2f}。</p></div>"""
        else:
            cand_html = """<div class="card"><h2>匹配候选</h2>
<p>暂无候选。可能同类别拾获记录尚未登记，或时间差超出 30 天窗口。</p></div>"""
    log = conn.execute(
        "SELECT from_status, to_status, note, created_at FROM item_status_log WHERE item_id=? ORDER BY log_id",
        (item_id,),
    ).fetchall()
    logs = "".join(
        f"<tr><td>{html.escape(r['from_status'])} → {html.escape(r['to_status'])}</td>"
        f"<td>{html.escape(r['note'] or '')}</td><td>{r['created_at']}</td></tr>" for r in log
    )
    body = f"""<div class="card"><h1>#{it['item_id']} {html.escape(it['title'] or '')}</h1>
<p>{badge(queries.TYPE_TEXT[it['item_type']], 'claimed')}
{badge(queries.STATUS_TEXT[it['status']], STATUS_CLS.get(it['status'], ''))}
<span class="muted">{html.escape(it['category_name'])} · {html.escape(it['location_name'])}
（{html.escape(it['building'])} / {html.escape(it['zone'])}）· {it['event_date']}</span></p>
<p>{html.escape(it['description'] or '（无描述）')}</p>
<p class="muted">关键词：{html.escape((it['keywords'] or '')[:120])}</p></div>
{cand_html}
<div class="card"><h2>状态流转</h2><table><tr><th>变化</th><th>说明</th><th>时间</th></tr>{logs}</table></div>"""
    user=USER.get()
    if user and it['status'] in ('open','matched') and (user['user_id']==it['reporter_id'] or user['role'] in ('staff','admin')):
        state='closed' if user['role'] in ('staff','admin') else 'cancelled'
        body+=f"<div class='card'><form method='post' action='/finish'><input type='hidden' name='item_id' value='{item_id}'><input type='hidden' name='state' value='{state}'><button class='ghost'>{'关闭登记' if state=='closed' else '撤销本人登记'}</button></form></div>"
    return page(f"#{item_id}", body)


def stats_page(conn) -> bytes:
    st = queries.stats(conn)
    max_lost = max([c["lost"] or 0 for c in st["by_cat"]] or [1]) or 1
    cat_rows = "".join(
        f"<tr><td>{html.escape(c['name'])}</td><td>{c['lost']}</td><td>{c['found']}</td>"
        f"<td><div class='bar' style='width:{(c['lost'] or 0) / max_lost * 100:.0f}%'></div></td></tr>"
        for c in st["by_cat"]
    )
    loc_rows = "".join(
        f"<tr><td>{html.escape(l['name'])}</td><td>{l['n']}</td></tr>" for l in st["top_locs"]
    )
    band_rows = "".join(
        f"<tr><td>{queries.BAND_TEXT.get(b, b)}</td><td>{n}</td></tr>"
        for b, n in st["by_band"].items()
    )
    body = f"""<div class="card"><h1>统计看板</h1>
<div class="kpi">
<div><span class="muted">候选记录</span><b>{st['total_matches']}</b></div>
<div><span class="muted">已确认认领</span><b>{st['confirmed']}</b></div>
<div><span class="muted">认领率</span><b>{st['claim_rate']:.0%}</b></div>
<div><span class="muted">已认领对平均日期差</span><b>{st['avg_day_gap']} 天</b></div>
</div></div>
<div class="card"><h2>按类别</h2><table><tr><th>类别</th><th>丢失</th><th>拾获</th><th>占比</th></tr>{cat_rows}</table></div>
<div class="card"><h2>候选档位分布</h2><table><tr><th>档位</th><th>条数</th></tr>{band_rows}</table></div>
<div class="card"><h2>拾获高发地点 Top5</h2><table><tr><th>地点</th><th>拾获数</th></tr>{loc_rows}</table></div>"""
    return page("统计看板", body)


def login_page():
    return page('账号登录', """<div class='card login'><div class='eyebrow'>CAMPUS WORKSPACE</div><h1>登录归物工作台</h1><p class='muted'>学生提交认领佐证，值班人员审核交付。</p><form method='post' action='/login'><p><input name='username' autocomplete='username' placeholder='账号' required></p><p><input type='password' name='password' autocomplete='current-password' placeholder='密码' required></p><button>登录</button></form><p class='muted'>演示账号与密码见随包运行指南。</p></div>""")

def claims_page(conn,u):
    where,args=('',[]) if u['role'] in ('staff','admin') else ('WHERE c.applicant_id=?',[u['user_id']])
    rows=conn.execute('SELECT c.*,i.title,u.name FROM claim c JOIN match_record m ON m.match_id=c.match_id JOIN item i ON i.item_id=m.lost_item_id JOIN app_user u ON u.user_id=c.applicant_id '+where+' ORDER BY claim_id DESC',args).fetchall()
    cards=''
    for r in rows:
        action=''
        if u['role'] in ('staff','admin') and r['status']=='pending':
            action=f"<form method='post' action='/review'><input type='hidden' name='claim_id' value='{r['claim_id']}'><input name='note' placeholder='现场核验说明' required><button name='decision' value='approve'>核验通过</button> <button class='ghost' name='decision' value='reject'>拒绝申请</button></form>"
        state={'pending':'待审核','approved':'已通过','rejected':'已拒绝'}[r['status']]
        cards+=f"<div class='card'><h2>申请 #{r['claim_id']} · {html.escape(r['title'])}</h2><p>{html.escape(r['name'])} · {state} · {r['created_at']}</p><p>所有权佐证：{html.escape(r['evidence'])}</p><p class='muted'>审核说明：{html.escape(r['review_note'] or '尚无')}</p>{action}</div>"
    return page('认领审核',"<h1>认领申请与审核</h1><p class='muted'>申请仅本人和工作人员可见，审核前请现场核实所有权。</p>"+(cards or "<div class='card'>暂无认领申请。</div>"))

def settings_page(conn):
    fields=''.join(f"<p><label>{html.escape(r['key'])} <input name='{r['key']}' value='{html.escape(r['value'])}'></label><span class='muted'>{html.escape(r['remark'] or '')}</span></p>" for r in conn.execute('SELECT * FROM matching_config'))
    return page('匹配配置',"<div class='card'><h1>匹配参数</h1><p>保存后重算开放物品，保留人工决定。</p><form method='post' action='/settings'>"+fields+"<button>保存并重算</button></form></div>")

class Handler(BaseHTTPRequestHandler):
    def _send(self,payload,code=200,content_type='text/html; charset=utf-8'):
        self.send_response(code)
        self.send_header('Content-Type',content_type)
        self.send_header('Content-Length',str(len(payload)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cache-Control','no-store')
        self.end_headers();self.wfile.write(payload)

    def _redirect(self,loc,cookie=None):
        self.send_response(303);self.send_header('Location',loc)
        if cookie:self.send_header('Set-Cookie',cookie)
        self.end_headers()

    def do_GET(self):
        conn=connect(DB_PATH);tok=USER.set(auth.current(conn,self.headers.get('Cookie')))
        try:
            u=urlparse(self.path);q={k:v[0] for k,v in parse_qs(u.query).items()};user=USER.get()
            if u.path=='/':self._send(index(conn))
            elif u.path=='/login':self._send(login_page())
            elif u.path=='/items':
                filters={k:q[k] for k in ('category_id','location_id','start','end','color','page') if q.get(k)}
                self._send(item_list(conn,q.get('q',''),q.get('type',''),q.get('status',''),filters))
            elif u.path=='/new':
                if not user:return self._redirect('/login')
                kind=q.get('type','lost')
                if kind not in ('lost','found'):raise ValueError('登记类型不正确')
                self._send(new_form(conn,kind))
            elif u.path.startswith('/item/'):
                iid=int(u.path.split('/')[-1])
                if not queries.get_item(conn,iid):return self._send(page('未找到','<div class="card">记录不存在</div>'),404)
                self._send(item_detail(conn,iid))
            elif u.path=='/stats':self._send(stats_page(conn))
            elif u.path=='/claims':
                if not user:return self._redirect('/login')
                self._send(claims_page(conn,user))
            elif u.path=='/settings':
                auth.require(user,'admin');self._send(settings_page(conn))
            elif u.path=='/export':
                auth.require(user,'admin')
                import csv,io
                buf=io.StringIO();writer=csv.writer(buf)
                writer.writerow(['item_id','type','title','status','event_date'])
                for row in conn.execute('SELECT item_id,item_type,title,status,event_date FROM item ORDER BY item_id'):
                    writer.writerow([("'"+v if isinstance(v,str) and v.startswith(('=','+','-','@')) else v) for v in row])
                self._send(('\ufeff'+buf.getvalue()).encode('utf-8'),content_type='text/csv; charset=utf-8')
            else:self._send(page('页面不存在','<div class="card">页面不存在</div>'),404)
        except PermissionError as e:self._send(page('无权访问',f'<div class="card">{html.escape(str(e))}</div>'),403)
        except (ValueError,KeyError) as e:self._send(page('参数错误',f'<div class="card">{html.escape(str(e))}</div>'),400)
        finally:USER.reset(tok);conn.close()

    def do_POST(self):
        import hmac,sqlite3
        conn=connect(DB_PATH);tok=USER.set(auth.current(conn,self.headers.get('Cookie')))
        try:
            length=int(self.headers.get('Content-Length',0))
            if length<0 or length>32000:raise ValueError('提交内容过长')
            form={k:v[0] for k,v in parse_qs(self.rfile.read(length).decode('utf-8'),keep_blank_values=True).items()}
            user=USER.get()
            if self.path=='/login':
                # Same-origin form submission, including the public login form.
                origin=self.headers.get('Origin')
                if origin and origin!='http://'+self.headers.get('Host',''):raise PermissionError('来源校验失败')
                sid=auth.login(conn,form.get('username',''),form.get('password',''))
                return self._redirect('/',f'sid={sid}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800')
            auth.require(user)
            if not hmac.compare_digest(form.get('csrf',''),user['csrf']):raise PermissionError('表单已失效，请刷新重试')
            if self.path=='/logout':
                conn.execute('DELETE FROM session WHERE token=?',(user['token'],));conn.commit()
                return self._redirect('/login','sid=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/')
            elif self.path=='/items':
                iid=queries.register_item(conn,item_type=form['item_type'],category_id=int(form['category_id']),location_id=int(form['location_id']),event_date=form['event_date'],title=form['title'].strip(),description=form.get('description','').strip(),color=form.get('color','').strip(),reporter_id=user['user_id'],contact=form.get('contact','').strip())
                return self._redirect(f'/item/{iid}')
            elif self.path in ('/claim','/reject'):
                auth.require(user,'staff','admin')
                if self.path=='/claim':queries.confirm_match(conn,int(form['match_id']),user['user_id'],'值班人员现场核验')
                else:queries.reject_match(conn,int(form['match_id']),user['user_id'])
            elif self.path=='/finish':queries.finish_item(conn,int(form['item_id']),user,form['state'])
            elif self.path=='/apply':claims.apply(conn,user,int(form['match_id']),form.get('evidence',''))
            elif self.path=='/review':
                auth.require(user,'staff','admin')
                if form.get('decision') not in ('approve','reject'):raise ValueError('审核决定无效')
                claims.review(conn,int(form['claim_id']),user['user_id'],form['decision']=='approve',form.get('note',''))
            elif self.path in ('/settings','/recompute'):
                auth.require(user,'admin')
                if self.path=='/settings':
                    cfg=load_config(conn);new={k:float(form[k]) for k in cfg}
                    import math
                    if not all(math.isfinite(v) for v in new.values()):raise ValueError('配置必须为有限数值')
                    if any(not 0<=new[k]<=1 for k in cfg if k.startswith('w_')) or abs(sum(new[k] for k in cfg if k.startswith('w_'))-1)>0.0001:raise ValueError('权重必须在 0 到 1 之间且合计为 1')
                    if not 0<=new['band_candidate']<new['band_high']<=1:raise ValueError('候选阈值必须小于高置信阈值')
                    for k,lo,hi in [('max_candidates',1,20),('time_window_days',1,365),('early_tolerance_days',0,30),('coverage_enabled',0,1)]:
                        if not lo<=new[k]<=hi or new[k]!=int(new[k]):raise ValueError('数量、开关和天数配置无效')
                    for k,v in new.items():conn.execute('UPDATE matching_config SET value=? WHERE key=?',(str(v),k))
                    conn.commit()
                matching.recompute_all(conn)
            else:return self._send(page('未找到','未知操作'),404)
            self._redirect('/claims' if self.path in ('/apply','/review') else '/')
        except PermissionError as e:self._send(page('无权操作',f'<div class="card">{html.escape(str(e))}</div>'),403)
        except (ValueError,KeyError,sqlite3.IntegrityError) as e:
            conn.rollback();self._send(page('提交未完成',f'<div class="card"><h1>请检查输入</h1><p>{html.escape(str(e))}</p><a href="javascript:history.back()">返回修改</a></div>'),400)
        finally:USER.reset(tok);conn.close()

    def log_message(self,*args):pass

def serve(host='127.0.0.1',port=8000):
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=port);args=parser.parse_args()
    if not DB_PATH.exists():raise SystemExit('请先运行 python run_all.py 初始化数据库')
    print(f'归物已启动 http://{host}:{args.port}',flush=True)
    ThreadingHTTPServer((host,args.port),Handler).serve_forever()

if __name__=='__main__':serve()

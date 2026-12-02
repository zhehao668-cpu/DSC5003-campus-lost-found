"""Ownership evidence stays private and is reviewed by staff."""
from .db import now_iso
from .queries import confirm_match

def apply(conn,user,match_id,evidence):
    evidence=evidence.strip()
    if not 8<=len(evidence)<=2000:raise ValueError('请填写 8–2000 字的所有权佐证')
    m=conn.execute('SELECT m.*,i.reporter_id FROM match_record m JOIN item i ON i.item_id=m.lost_item_id WHERE match_id=?',(match_id,)).fetchone()
    if not m or m['status']!='candidate' or not m['active']:raise ValueError('候选不存在或已失效')
    if m['reporter_id']!=user['user_id']:raise PermissionError('只能为自己登记的失物申请认领')
    if conn.execute('SELECT 1 FROM claim WHERE match_id=? AND applicant_id=?',(match_id,user['user_id'])).fetchone():raise ValueError('该组合已经提交过申请')
    conn.execute('INSERT INTO claim(match_id,applicant_id,evidence,created_at) VALUES (?,?,?,?)',(match_id,user['user_id'],evidence,now_iso()))
    conn.commit()

def review(conn,claim_id,operator_id,approve,note):
    r=conn.execute("SELECT * FROM claim WHERE claim_id=? AND status='pending'",(claim_id,)).fetchone()
    if not r:raise ValueError('申请不存在或已审核')
    if approve:return confirm_match(conn,r['match_id'],operator_id,note or '现场核验通过')
    conn.execute("UPDATE claim SET status='rejected',reviewed_by=?,review_note=?,reviewed_at=? WHERE claim_id=? AND status='pending'",(operator_id,note,now_iso(),claim_id))
    conn.commit()

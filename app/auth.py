"""Database-backed sessions and role checks for the local teaching application."""
import hashlib
import hmac
import secrets
import time
from http.cookies import SimpleCookie

DEMO_ACCOUNTS={'admin':(3,'Admin@5003'),'staff':(1,'Staff@5003'),'student':(4,'Student@5003')}

def hash_password(password):
    salt=secrets.token_hex(16)
    return salt+':'+hashlib.pbkdf2_hmac('sha256',password.encode(),salt.encode(),260000).hex()

def verify(password,stored):
    salt,digest=stored.split(':')
    return hmac.compare_digest(digest,hashlib.pbkdf2_hmac('sha256',password.encode(),salt.encode(),260000).hex())

def bootstrap(conn):
    for name,(uid,password) in DEMO_ACCOUNTS.items():
        role={'admin':'admin','staff':'staff','student':'reporter'}[name]
        uid=conn.execute('SELECT user_id FROM app_user WHERE role=? ORDER BY user_id LIMIT 1',(role,)).fetchone()[0]
        conn.execute('INSERT OR IGNORE INTO credential VALUES (?,?,?)',(uid,name,hash_password(password)))
    conn.commit()

def login(conn,username,password):
    r=conn.execute('SELECT * FROM credential WHERE username=?',(username,)).fetchone()
    if not r or not verify(password,r['password_hash']):
        raise ValueError('账号或密码不正确')
    token=secrets.token_urlsafe(32)
    conn.execute('DELETE FROM session WHERE expires<?',(time.time(),))
    conn.execute('INSERT INTO session VALUES (?,?,?,?)',(token,r['user_id'],secrets.token_urlsafe(32),time.time()+28800))
    conn.commit()
    return token

def current(conn,cookie):
    jar=SimpleCookie()
    try:jar.load(cookie or '')
    except Exception:return None
    if 'sid' not in jar:return None
    r=conn.execute('SELECT u.*,s.csrf,s.token FROM session s JOIN app_user u ON u.user_id=s.user_id WHERE s.token=? AND s.expires>?',(jar['sid'].value,time.time())).fetchone()
    return dict(r) if r else None

def require(user,*roles):
    if not user or (roles and user['role'] not in roles):raise PermissionError('当前账号没有该操作权限')

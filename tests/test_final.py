"""Run with python -m unittest discover -s tests -p test_final.py -v."""
import unittest,tempfile,threading,re,sqlite3,json,sys
from pathlib import Path
from urllib.request import build_opener,HTTPCookieProcessor,Request
from urllib.error import HTTPError
from urllib.parse import urlencode
from http.cookiejar import CookieJar
from http.server import ThreadingHTTPServer
from app import queries,matching,scoring,seed,auth,claims,web
from app.db import init_db,connect,load_config

class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'test.db';self.c=init_db(self.path)
        self.c.executemany('INSERT INTO app_user VALUES (?,?,?)',[(1,'admin','admin'),(3,'staff','staff'),(4,'student','reporter'),(5,'other','reporter')])
        self.c.execute("INSERT INTO category VALUES (1,'雨伞',NULL)");self.c.execute("INSERT INTO location VALUES (1,'大厅','图书馆','教学区',1)");self.c.commit()
    def tearDown(self):self.c.close();self.tmp.cleanup()
    def pair(self):
        args=dict(category_id=1,location_id=1,event_date='2026-11-01',title='黑色折叠伞',description='伞柄刻有名字和三条银色细线',color='黑色',reporter_id=4)
        l=queries.register_item(self.c,item_type='lost',**args);f=queries.register_item(self.c,item_type='found',**args)
        m=self.c.execute('SELECT match_id FROM match_record WHERE lost_item_id=? AND found_item_id=?',(l,f)).fetchone()[0]
        return l,f,m
    def test_validation(self):
        for overrides in [dict(title=''),dict(event_date='2026-02-30'),dict(category_id=999),dict(item_type='bad')]:
            a=dict(item_type='lost',category_id=1,location_id=1,event_date='2026-11-01',title='valid');a.update(overrides)
            with self.assertRaises(ValueError):queries.register_item(self.c,**a)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM item').fetchone()[0],0)
    def test_found_triggers_matching(self):self.assertEqual(len(queries.candidates_of(self.c,self.pair()[0])),1)
    def test_claim_and_audit(self):
        l,f,m=self.pair();queries.confirm_match(self.c,m,3)
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM item WHERE status='claimed'").fetchone()[0],2)
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM item_status_log WHERE to_status='claimed'").fetchone()[0],2)
        with self.assertRaises(ValueError):queries.confirm_match(self.c,m,3)
    def test_rejected_cannot_be_claimed(self):
        _,_,m=self.pair();queries.reject_match(self.c,m,3)
        with self.assertRaises(ValueError):queries.confirm_match(self.c,m,3)
    def test_recompute_expires_old_candidates(self):
        l,f,m=self.pair();self.c.execute("UPDATE item SET event_date='2027-01-01' WHERE item_id=?",(f,));self.c.commit();matching.recompute_all(self.c)
        self.assertEqual(queries.candidates_of(self.c,l),[])
        with self.assertRaises(ValueError):queries.confirm_match(self.c,m,3)
    def test_decisions_survive_recompute(self):
        l,_,m=self.pair();queries.reject_match(self.c,m,3);matching.recompute_all(self.c)
        self.assertEqual(self.c.execute('SELECT status FROM match_record WHERE match_id=?',(m,)).fetchone()[0],'rejected')
    def test_only_owner_can_apply(self):
        _,_,m=self.pair()
        with self.assertRaises(PermissionError):claims.apply(self.c,{'user_id':5},m,'足够详细的物品所有权证明')
        claims.apply(self.c,{'user_id':4},m,'足够详细的物品所有权证明')
        with self.assertRaises(ValueError):claims.apply(self.c,{'user_id':4},m,'足够详细的物品所有权证明')
    def test_claim_approval(self):
        _,_,m=self.pair();claims.apply(self.c,{'user_id':4},m,'足够详细的物品所有权证明');claims.review(self.c,1,3,True,'线下核验完成')
        self.assertEqual(self.c.execute('SELECT status FROM claim').fetchone()[0],'approved')
    def test_pagination_filters_and_injection(self):
        self.pair();self.assertEqual(len(queries.search_items(self.c,per_page=1,page=2)),1)
        self.assertEqual(len(queries.search_items(self.c,item_type='found',start='2026-11-01',end='2026-11-02',category_id=1,color='黑色')),1)
        self.assertEqual(queries.search_items(self.c,q="' OR 1=1 --"),[])
    def test_password_session(self):
        auth.bootstrap(self.c);t=auth.login(self.c,'student','Student@5003');self.assertEqual(auth.current(self.c,'sid='+t)['role'],'reporter')
        with self.assertRaises(ValueError):auth.login(self.c,'student','wrong')
        self.assertNotIn('Student@5003',self.c.execute('SELECT password_hash FROM credential WHERE username="student"').fetchone()[0])
    def test_double_claim_constraint(self):
        l,f,m=self.pair();queries.confirm_match(self.c,m,3)
        other=queries.register_item(self.c,item_type='lost',category_id=1,location_id=1,event_date='2026-11-01',title='另一把伞')
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute("INSERT INTO match_record(lost_item_id,found_item_id,c_score,p_score,t_score,desc_score,total_score,band,status,created_at) VALUES (?, ?,1,1,1,1,1,'high','confirmed','now')",(other,f))
        self.c.rollback()
    def test_coverage_cannot_override_late_rule(self):
        s=dict(c_score=1,p_score=1,t_score=0,color_score=1,desc_score=.8,total_score=.77,band='candidate',delta_days=20)
        scoring.apply_coverage(s,load_config(self.c));self.assertNotEqual(s['band'],'high')
    def test_close_authorization(self):
        l,_,_=self.pair()
        with self.assertRaises(PermissionError):queries.finish_item(self.c,l,{'user_id':5,'role':'reporter'},'cancelled')
        queries.finish_item(self.c,l,{'user_id':4,'role':'reporter'},'cancelled')
        self.assertEqual(queries.get_item(self.c,l)['status'],'cancelled')
        self.assertEqual(queries.candidates_of(self.c,l),[])
    def test_color_alias_and_neutral(self):
        self.assertEqual(scoring.color_score('black','黑色'),1)
        self.assertEqual(scoring.color_score('unknown','黑色'),.5)
        self.assertEqual(scoring.color_score('蓝','紫色'),.5)
    def test_sibling_categories(self):
        self.c.execute("INSERT INTO category VALUES (2,'折叠伞',1)");self.c.execute("INSERT INTO category VALUES (3,'长柄伞',1)");self.c.commit()
        a=dict(location_id=1,event_date='2026-11-01',title='黑色伞',description='伞柄有金色细线',color='黑色',reporter_id=4)
        l=queries.register_item(self.c,item_type='lost',category_id=2,**a)
        queries.register_item(self.c,item_type='found',category_id=3,**a)
        self.assertEqual(queries.candidates_of(self.c,l)[0]['c_score'],.7)

class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.path=Path(cls.tmp.name)/'http.db';c=init_db(cls.path);seed.build(c,Path(cls.tmp.name)/'truth.json');auth.bootstrap(c);c.close()
        cls.old=web.DB_PATH;web.DB_PATH=cls.path;cls.server=ThreadingHTTPServer(('127.0.0.1',0),web.Handler);cls.base='http://127.0.0.1:'+str(cls.server.server_port)
        cls.th=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.th.start()
    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.th.join();web.DB_PATH=cls.old;cls.tmp.cleanup()
    def setUp(self):self.client=build_opener(HTTPCookieProcessor(CookieJar()))
    def req(self,path,data=None):
        try:
            r=self.client.open(Request(self.base+path,data=urlencode(data).encode() if data is not None else None),timeout=10)
            return r.status,r.read().decode('utf-8-sig')
        except HTTPError as e:return e.code,e.read().decode('utf-8')
    def login(self,role):
        self.assertEqual(self.req('/login',dict(username=role,password=auth.DEMO_ACCOUNTS[role][1]))[0],200)
        return re.search("name='csrf' value='([^']+)'",self.req('/')[1]).group(1)
    def test_public_pages(self):
        for path in ['/','/items','/stats','/item/1','/login']:self.assertEqual(self.req(path)[0],200,path)
    def test_missing_record(self):self.assertEqual(self.req('/item/999999')[0],404)
    def test_bad_id(self):self.assertEqual(self.req('/item/no')[0],400)
    def test_unauthenticated_mutation(self):self.assertEqual(self.req('/recompute',{})[0],403)
    def test_student_cannot_admin(self):
        token=self.login('student');self.assertEqual(self.req('/recompute',dict(csrf=token))[0],403);self.assertEqual(self.req('/settings')[0],403)
    def test_csrf(self):self.login('admin');self.assertEqual(self.req('/recompute',dict(csrf='wrong'))[0],403)
    def test_admin_export(self):self.login('admin');self.assertIn('item_id,type,title',self.req('/export')[1])
    def test_invalid_registration(self):
        token=self.login('student');self.assertEqual(self.req('/items',dict(csrf=token,item_type='lost',category_id=1,location_id=1,event_date='bad',title='a'))[0],400)
    def test_logout(self):
        token=self.login('student');self.req('/logout',dict(csrf=token));self.assertEqual(self.req('/apply',dict(csrf=token))[0],403)

if __name__=='__main__':unittest.main()

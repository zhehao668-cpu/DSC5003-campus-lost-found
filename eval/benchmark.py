"""Read-query benchmark on a separate 12,000-row synthetic database."""
import json,sqlite3,statistics,tempfile,time,sys,platform
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from app.db import init_db
from app import seed

def main():
    with tempfile.TemporaryDirectory() as td:
        c=init_db(Path(td)/'bench.db');seed.build(c,Path(td)/'truth.json')
        fields='item_type,category_id,location_id,event_date,color,title,description,keywords,status,reporter_id,contact,created_at,updated_at'
        c.execute(f'INSERT INTO item ({fields}) SELECT {fields} FROM item CROSS JOIN (WITH RECURSIVE n(x) AS (VALUES(1) UNION ALL SELECT x+1 FROM n WHERE x<99) SELECT * FROM n)');c.commit()
        args=('found',1,'open','2026-11-01','2026-11-10')
        sql="SELECT item_id,title,event_date FROM item WHERE item_type=? AND category_id=? AND status=? AND event_date BETWEEN ? AND ? ORDER BY event_date,item_id"
        def timed():
            for _ in range(5):c.execute(sql,args).fetchall()
            times=[]
            for _ in range(100):
                t=time.perf_counter();c.execute(sql,args).fetchall();times.append((time.perf_counter()-t)*1000)
            return {'median_ms':round(statistics.median(times),4),'p95_ms':round(sorted(times)[94],4)}
        indexed=timed();ip=[r[3] for r in c.execute('EXPLAIN QUERY PLAN '+sql,args)]
        for name in ('idx_item_window','idx_item_pick','idx_item_loc','idx_item_type','idx_item_sort'):c.execute('DROP INDEX '+name)
        c.commit();c.execute('PRAGMA optimize');plain=timed();pp=[r[3] for r in c.execute('EXPLAIN QUERY PLAN '+sql+' ',args)]
        out={'rows':c.execute('SELECT COUNT(*) FROM item').fetchone()[0],'sqlite':sqlite3.sqlite_version,'python':platform.python_version(),'repetitions':100,'method':'5 warmups, same connection, median and nearest-rank p95; read query only; no matching benchmark','with_index':indexed,'without_item_indexes':plain,'plan_with_index':ip,'plan_without_item_indexes':pp}
        (ROOT/'eval/benchmark.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(out,ensure_ascii=False,indent=2));c.close()
if __name__=='__main__':main()

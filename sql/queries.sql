-- SQLite runnable demonstration queries. Constants are examples, not user input.
-- Q01 Recently registered items with category and location.
SELECT i.item_id,i.title,c.name category,l.name location FROM item i JOIN category c USING(category_id) JOIN location l USING(location_id) ORDER BY event_date DESC,item_id DESC LIMIT 20;
-- Q02 Keyword search.
SELECT item_id,title FROM item WHERE title LIKE '%伞%' OR description LIKE '%伞%';
-- Q03 Type and status selection.
SELECT item_id,title FROM item WHERE item_type='found' AND status='open';
-- Q04 Date interval.
SELECT item_id,title FROM item WHERE event_date BETWEEN '2026-11-01' AND '2026-11-10';
-- Q05 Combined indexed range.
SELECT item_id,title FROM item WHERE item_type='found' AND category_id=1 AND status='open' AND event_date BETWEEN '2026-11-01' AND '2026-11-10';
-- Q06 Location and colour.
SELECT item_id,title FROM item WHERE location_id=1 AND color='黑色';
-- Q07 Second page, stable ordering.
SELECT item_id,title FROM item ORDER BY event_date DESC,item_id DESC LIMIT 20 OFFSET 20;
-- Q08 SQL hard-filter candidates before application scoring.
SELECT l.item_id lost_id,f.item_id found_id FROM item l JOIN item f ON f.category_id=l.category_id WHERE l.item_type='lost' AND f.item_type='found' AND l.status='open' AND f.status='open' AND f.event_date BETWEEN date(l.event_date,'-3 days') AND date(l.event_date,'+30 days');
-- Q09 Persisted active candidates for one lost item.
SELECT match_id,found_item_id,total_score,band FROM match_record WHERE lost_item_id=1 AND active=1 AND status='candidate' ORDER BY total_score DESC,match_id LIMIT 5;
-- Q10 Counts by type.
SELECT item_type,COUNT(*) n FROM item GROUP BY item_type;
-- Q11 Counts by category.
SELECT c.name,SUM(item_type='lost') lost,SUM(item_type='found') found FROM item i JOIN category c USING(category_id) GROUP BY category_id ORDER BY lost DESC;
-- Q12 Top found locations.
SELECT l.name,COUNT(*) n FROM item i JOIN location l USING(location_id) WHERE item_type='found' GROUP BY location_id ORDER BY n DESC LIMIT 5;
-- Q13 Daily registration trend.
SELECT event_date,item_type,COUNT(*) n FROM item GROUP BY event_date,item_type ORDER BY event_date;
-- Q14 Monthly registration trend.
SELECT substr(event_date,1,7) month,COUNT(*) n FROM item GROUP BY month ORDER BY month;
-- Q15 Current candidate bands.
SELECT band,COUNT(*) n FROM match_record WHERE active=1 AND status='candidate' GROUP BY band;
-- Q16 Current claim rate denominator is all lost registrations.
SELECT 1.0*(SELECT COUNT(*) FROM match_record WHERE status='confirmed')/NULLIF((SELECT COUNT(*) FROM item WHERE item_type='lost'),0) claim_rate;
-- Q17 Mean event-date gap, not operational processing time.
SELECT AVG(ABS(julianday(f.event_date)-julianday(l.event_date))) mean_event_gap FROM match_record m JOIN item l ON l.item_id=m.lost_item_id JOIN item f ON f.item_id=m.found_item_id WHERE m.status='confirmed';
-- Q18 Trace one item.
SELECT from_status,to_status,operator_id,note,created_at FROM item_status_log WHERE item_id=1 ORDER BY log_id;
-- Q19 Pending review queue.
SELECT c.claim_id,c.match_id,u.name,c.created_at FROM claim c JOIN app_user u ON u.user_id=c.applicant_id WHERE c.status='pending' ORDER BY c.created_at;
-- Q20 Top 3 per lost item with a window function.
WITH ranked AS(SELECT *,ROW_NUMBER() OVER(PARTITION BY lost_item_id ORDER BY total_score DESC,match_id) rank FROM match_record WHERE active=1 AND status='candidate') SELECT lost_item_id,found_item_id,total_score,rank FROM ranked WHERE rank<=3;
-- Q21 Registrations without an active candidate.
SELECT i.item_id,i.title FROM item i WHERE item_type='lost' AND status='open' AND NOT EXISTS(SELECT 1 FROM match_record m WHERE m.lost_item_id=i.item_id AND m.active=1 AND m.status='candidate');
-- Q22 Leading categories with rank.
SELECT c.name,COUNT(*) n,DENSE_RANK() OVER(ORDER BY COUNT(*) DESC) popularity FROM item i JOIN category c USING(category_id) WHERE item_type='lost' GROUP BY category_id;
-- Q23 User registration summary.
SELECT u.name,COUNT(i.item_id) n FROM app_user u LEFT JOIN item i ON i.reporter_id=u.user_id GROUP BY u.user_id;
-- Q24 Explicit query plan.
EXPLAIN QUERY PLAN SELECT item_id,title FROM item WHERE item_type='found' AND category_id=1 AND status='open' AND event_date BETWEEN '2026-11-01' AND '2026-11-10';

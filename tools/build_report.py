"""Build the editable report from recorded measurements and submission_info.json.
Optional authoring dependencies: python-docx and Pillow. Runtime app has none.
"""
import json,sqlite3
from pathlib import Path
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from PIL import Image,ImageDraw,ImageFont
R=Path(__file__).resolve().parent.parent
O=R/'submission';O.mkdir(exist_ok=True)
F=R/'docs/figures';F.mkdir(exist_ok=True)
info=json.loads((R/'submission_info.json').read_text(encoding='utf-8'))
rep=json.loads((R/'eval/report.json').read_text(encoding='utf-8'))
bench=json.loads((R/'eval/benchmark.json').read_text(encoding='utf-8'))
comp=json.loads((R/'eval/compare.json').read_text(encoding='utf-8'))
font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',30)
bold=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',32)
def figure(name,size,boxes,edges):
    im=Image.new('RGB',size,'white');draw=ImageDraw.Draw(im)
    for a,b,label in edges:
        x,y,w,h,_=boxes[a];xx,yy,ww,hh,_=boxes[b]
        p=(x+w/2,y+h);q=(xx+ww/2,yy)
        if yy<y:p=(x,y+h/2);q=(xx+ww,yy+hh/2)
        if yy==y and xx>x:p=(x+w,y+h/2);q=(xx,yy+hh/2)
        draw.line([p,q],fill='#637782',width=3)
        mx,my=(p[0]+q[0])/2,(p[1]+q[1])/2
        draw.text((mx+5,my-20),label,font=font,fill='black')
    for x,y,w,h,text in boxes.values():
        draw.rectangle((x,y,x+w,y+h),fill='#f5f8f7',outline='#526a73',width=3)
        lines=text.split('\n')
        for j,line in enumerate(lines):draw.text((x+16,y+15+j*37),line,font=bold if j==0 else font,fill='#132c3c')
    im.save(F/name)
figure('architecture.png',(1600,670),{
 'browser':(80,35,1440,105,'Browser\nPublic search, registration, ownership evidence and staff review'),
 'server':(80,220,1440,105,'Python HTTP application\nSession and CSRF checks, role enforcement, form parsing and HTML rendering'),
 'services':(80,405,880,105,'Application services\nQueries, candidate scoring, claim review, audit history'),
 'db':(1050,405,470,210,'SQLite database\n10 related tables\nConstraints and indexes\nTransactional updates')},
 [('browser','server','HTTP'),('server','services','validated calls'),('services','db','')])
figure('er.png',(1700,1250),{
 'user':(620,25,450,150,'app_user\nPK user_id\nname, role'),
 'cred':(30,245,450,150,'credential\nPK/FK user_id\nUNIQUE username'),
 'sess':(1220,245,450,150,'session\nPK token\nFK user_id, csrf, expires'),
 'item':(620,410,450,200,'item\nPK item_id\nFK reporter_id\nFK category_id, location_id\nstatus, event_date'),
 'cat':(30,475,450,150,'category\nPK category_id\nFK parent_id (self)'),
 'loc':(1220,475,450,150,'location\nPK location_id\nname, building, zone, floor'),
 'match':(620,765,450,220,'match_record\nPK match_id\nFK lost_item_id, found_item_id\nUNIQUE (lost, found)\nscore, band, status, active'),
 'log':(30,1030,450,180,'item_status_log\nPK log_id\nFK item_id, match_id\nFK operator_id'),
 'claim':(620,1030,450,180,'claim\nPK claim_id\nFK match_id, applicant_id\nFK reviewed_by'),
 'config':(1220,1030,450,150,'matching_config\nPK key\nvalue, remark')},
 [('user','cred','1 : 0..1'),('user','sess','1 : N'),('user','item','1 : N'),('cat','item','1 : N'),('loc','item','1 : N'),('item','match','1 : N (each role)'),('match','claim','1 : N'),('match','log','1 : N')])
d=Document();sec=d.sections[0]
sec.page_width=Inches(8.27);sec.page_height=Inches(11.69)
sec.top_margin=sec.bottom_margin=Inches(.65);sec.left_margin=sec.right_margin=Inches(.72)
for n in ['Normal','Title','Heading 1','Heading 2']:
 s=d.styles[n];s.font.name='Times New Roman';s.font.color.rgb=RGBColor(0,0,0);s.element.rPr.rFonts.set(qn('w:eastAsia'),'宋体')
 for attr in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:s.element.rPr.rFonts.attrib.pop(qn('w:'+attr),None)
 for b in list(s.element.findall('.//'+qn('w:pBdr'))):b.getparent().remove(b)
d.styles['Normal'].font.size=Pt(11);d.styles['Normal'].paragraph_format.line_spacing=1.08;d.styles['Normal'].paragraph_format.space_after=Pt(7)
for n,size in [('Title',22),('Heading 1',16),('Heading 2',12)]:d.styles[n].font.size=Pt(size)
foot=sec.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.CENTER
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');foot._p.append(fld)
def p(t):d.add_paragraph(t)
def h(t):d.add_paragraph(t,'Heading 2')
def chapter(t):d.add_page_break();d.add_paragraph(t,'Heading 1')
def table(head,rows,widths=None):
 t=d.add_table(rows=1,cols=len(head));t.autofit=False
 if widths is None:widths=[6.8/len(head)]*len(head)
 for row,vals in [(t.rows[0],head)]+[(t.add_row(),r) for r in rows]:
  for c,txt,w in zip(row.cells,vals,widths):
   c.width=Inches(w);c.text=str(txt);pr=c._tc.get_or_add_tcPr();bd=OxmlElement('w:tcBorders')
   for side in ['top','left','bottom','right']:
    z=OxmlElement('w:'+side);z.set(qn('w:val'),'single');z.set(qn('w:sz'),'4');z.set(qn('w:color'),'D9D9D9');bd.append(z)
   pr.append(bd)
   for pa in c.paragraphs:
    pa.paragraph_format.space_before=Pt(4);pa.paragraph_format.space_after=Pt(4)
    for run in pa.runs:run.font.size=Pt(10)
  row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
 for c in t.rows[0].cells:
  z=OxmlElement('w:shd');z.set(qn('w:fill'),'EEEEEE');c._tc.get_or_add_tcPr().append(z)
  for run in c.paragraphs[0].runs:run.bold=True
 t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
 return t

d.add_paragraph('Smart Lost and Found Management System','Title')
p('DSC5003 Storing and Retrieving Data\nTrack 1 Database Application Development\nCity University of Hong Kong\nImplementation and Evaluation Report')
h('1 Group information')
p('Group number: '+info['team_number'])
table(['Member','Student ID','Undergraduate major'],[[m['name'],m['student_id'],m['major']] for m in info['members']],[2.2,1.3,3.3])
h('2 Contribution statement')
p('The following module responsibilities follow the supplied team allocation. Each member should confirm that the description reflects their actual work before submission; the allocation is not evidence of meetings, code authorship or completed individual literature reviews.')
table(['Member','Allocated responsibility'],[['LU Yinglan','Requirements, data model, rules, design chapter and report coordination'],['CHEN xiao','Schema implementation, synthetic data, indexes and deployment'],['CHENG Hengyu','Queries, matching, claim validation and evaluation'],['HUANG ZHEHAO','Application integration, interface, regression tests and demonstration']],[1.6,5.2])
h('Abstract')
p('The application manages lost and found registrations, ranks possible matches and records a staff-verified return. A layered Python application uses SQLite for persistent records, bounded candidate retrieval, aggregate statistics and transaction integrity. The final implementation adds authenticated roles, private ownership evidence, review decisions, candidate expiry and non-destructive startup to the supplied baseline. On 120 synthetic item records with 20 controlled positive pairs, the final configuration retrieves all labelled pairs in the Top 3, while its high-confidence precision is 0.909. A separate indexed read-query experiment uses 12,000 synthetic records. These results establish reproducible demonstration behaviour, not accuracy or usability in a real campus deployment.')

chapter('3 Project overview and technical design')
h('Problem and target users')
p('Campus lost-property records are difficult to reconcile when descriptions are short, dates are approximate and staff must compare registrations manually. The project consolidates registrations in a database, presents interpretable suggestions and keeps a record of who approved each return. Students and teaching staff act as reporters; duty staff inspect ownership evidence; administrators maintain matching parameters and export records.')
h('Implemented workflow')
p('A reporter signs in and registers an item with category, location, event date, colour and description. The service validates the input, writes the item and its registration log, then generates opposite-type candidates. Public users may browse and filter items without seeing ownership evidence or contact details. A reporter can apply only for a candidate attached to their own lost registration. Staff review the evidence, approve or reject the application, and inspect the resulting audit trail. Staff may also confirm a return after on-site verification. The administrator can change parameters and recompute active candidates without overwriting manual decisions.')
h('Software architecture')
d.add_picture(str(F/'architecture.png'),width=Inches(6.8))
p('The implementation is a layered monolith rather than microservices. app/web.py handles HTTP routing and rendering; auth.py manages accounts and sessions; queries.py performs parameterized retrieval and state changes; matching.py orchestrates candidate generation; scoring.py calculates features; claims.py handles evidence and review. SQLite is accessed through Python sqlite3. The application requires no third-party runtime packages. Python 3.10 or later and SQLite 3.38 or later are specified for reproduction.')
h('Scope and nonfunctional goals')
p('The functional scope covers login, two registration types, combined search with pagination, score explanations, claim applications, staff review, audit history, aggregate statistics, parameter management, CSV export and closing or cancelling registrations. The service binds to localhost. It is a teaching application; account registration, password recovery, image recognition, automatic notifications and an internet-facing production deployment are outside this delivery.')

chapter('4 Database design')
d.add_picture(str(F/'er.png'),width=Inches(6.5))
p('Figure 2. Core entities and principal cardinalities. Two item references in match_record distinguish the lost and found roles. Additional user foreign keys identify the claim reviewer, match decision maker and log operator; item_status_log also references item directly. matching_config is a singleton collection of independent parameter entries.')
h('Keys and normalization')
p('The schema separates user profiles, credentials, sessions, items, categories, locations, matching snapshots, claims, events and configuration. Each entity has a primary key. The pair (lost_item_id, found_item_id) is unique in match_record; (match_id, applicant_id) is unique in claim. Under the assumed business dependencies, entity facts are organized in third normal form: category and location descriptions are not repeated in item, and claim records refer to a match rather than copying item attributes. User names and location names alone are not assumed unique. The stored keywords field is a regenerable search cache, and stored scores are deliberate calculation snapshots rather than independent normalized facts.')
h('Constraints and state history')
p('CHECK constraints restrict item type and status, match band and status, user role and claim status. Foreign keys are enabled for every connection. Partial unique indexes permit at most one confirmed match for each lost item and each found item [2]. DELETE cascades are not used to erase historical returns. Status logs are written by application transactions, not database triggers. The implemented states are open, claimed, closed and cancelled; matched remains a compatibility value, while candidate presence is derived from match_record.')

chapter('5 Query processing and matching')
h('Candidate retrieval and scoring')
p('Only open or compatible matched items enter matching. The SQL filter selects the opposite item type, the same category or sibling subcategories under one parent, and found dates from three days before to thirty days after the lost event date. The indexed event_date column is compared with calculated bounds, avoiding a date function on every candidate row. The five application-layer features are then computed as follows.')
table(['Feature','Rule','Weight'],[['Category','Identical 1; sibling categories 0.7; otherwise 0','0.30'],['Location','Same point or same building and floor 1; same building 0.8; same zone 0.5; otherwise 0','0.25'],['Time','Absolute gap ≤1, ≤3, ≤7, ≤14, >14 days gives 1, 0.8, 0.5, 0.2, 0','0.20'],['Colour','Normalized equal 1; configured related colours 0.5; conflict 0; missing or unknown 0.5','0.10'],['Description','Jaccard overlap of token sets; neutral 0.5 when either set is empty','0.15']],[.8,5.35,.65])
p('The score is the weighted sum, rounded to two decimals. Chinese characters, adjacent character bigrams and English words form the token set; this is a lightweight alternative to a Chinese segmentation dependency. A score of at least 0.85 is high confidence; at least 0.65 is a displayed candidate. These are product thresholds, not probability estimates. Jaccard and the evaluation measures follow standard retrieval concepts [3].')
h('Postprocessing and stable results')
p('A coverage rule can lift a candidate to the high threshold when category, location and colour all agree, description similarity is at least 0.45, and the absolute date gap is no greater than 14 days. A long-gap downgrade cannot be reversed by this promotion. Sorting uses descending score, absolute date gap and found-registration time, with stable item retrieval resolving remaining ties. The system excludes manually confirmed or rejected pairs before keeping the Top 5. Recalculation marks previous undecided candidates inactive and activates only the newly retained candidates, preventing stale suggestions without deleting review history.')
h('Representative SQL and index strategy')
p('sql/queries_final.sql contains 24 executable examples, including combined filters, pagination, daily and monthly trends, category ranking, Top-3 window queries, pending applications, audit retrieval and EXPLAIN QUERY PLAN. The main candidate index is item(item_type, category_id, status, event_date). Equality terms narrow the leading columns before a bounded date range [1]. The list uses an event-date and item-ID ordering index; match_record(lost_item_id, total_score DESC) supports per-loss retrieval. Each index consumes storage and adds write maintenance, so the performance claim is limited to the measured query.')

chapter('6 Evaluation and results')
h('Dataset and experimental assumptions')
p('The fixed seed 20261130 creates 120 synthetic items, consisting of 60 lost and 60 found registrations, 20 labelled positive pairs and 10 groups of deliberately difficult distractors. Dates and descriptions are generated rather than collected from students. All unlabelled combinations are treated as negatives within this controlled dataset. The same data supports configuration comparisons; no independent real-world test set or train-test generalization claim is made.')
table(['Configuration','Candidates','High','High P','Top 3'],[[label,r['candidate_rows'],r['high_band_rows'],r['precision_high'],r['top3_recall']] for label,r in zip(['Three-feature baseline','Five-feature model','Five features with coverage'],comp.values())],[2.7,1,.7,1,1.4])
p(f"The final configuration retrieves {rep['hit_rows']} labelled pairs among {rep['candidate_rows']} candidates, giving candidate precision {rep['precision']:.3f} and recall {rep['recall']:.3f}. All labelled positives appear in the Top 3. Of {rep['high_band_rows']} high-confidence candidates, {rep['high_band_false']} are false, giving high-band precision {rep['precision_high']:.3f}. The reported false_alarm_in_high value {rep['false_alarm_in_high']:.3f} is false discoveries divided by high-band candidates, or one minus precision. It is not the conventional false-positive rate with all negative pairs as denominator. The coverage layer produces no additional gain in this sample.")
h('Query efficiency at a larger scale')
p(f"A separate temporary database contains {bench['rows']:,} synthetic item records, produced by replicating the baseline item distribution. The read query filters item type, category, open status and a date interval, then orders the results. Each condition uses five warmups and 100 timed repetitions on one connection. The environment is Python {bench['python']} and SQLite {bench['sqlite']}. Median and nearest-rank p95 are measured with perf_counter; values are local observations, not guaranteed service response times.")
table(['Condition','Median ms','p95 ms'],[['Composite index',bench['with_index']['median_ms'],bench['with_index']['p95_ms']],['All item indexes removed',bench['without_item_indexes']['median_ms'],bench['without_item_indexes']['p95_ms']]],[3.5,1.65,1.65])
p('The indexed plan reports SEARCH item USING INDEX idx_item_window with equality fields and date bounds. Without item indexes the plan reports SCAN item and USE TEMP B-TREE FOR ORDER BY. This supports the index choice for this retrieval pattern. Replicated records do not provide realistic diversity or a matching-throughput benchmark; no claim is made that full recomputation scales to 12,000 registrations.')

chapter('7 Validation challenges and lessons')
h('Regression validation')
p('The final automated suite contains 24 passing tests across database operations and local HTTP integration. Tests create independent temporary databases and do not rely on manually running a web server. They cover invalid registration, reverse matching after a found registration, ownership checks, approval and audit updates, rejected and expired candidates, decision preservation, filters and pagination, parameterized search, password hashing, sessions, roles, CSRF, logout, CSV export, closed records, colour normalization, sibling categories and late-date coverage rules. All 24 demonstration SQL statements execute successfully, and PRAGMA foreign_key_check returns no violations. Tests and raw results are included for reproduction.')
h('Atomic confirmation and duplicate protection')
p('Confirmation obtains a write transaction with BEGIN IMMEDIATE, checks that the candidate is active and undecided and that both items are open, then confirms the match, updates both item states, appends logs, rejects competing combinations and updates related applications. A failure rolls back the whole operation. Partial unique indexes provide a second line of protection for confirmed lost and found references. Scores never authorize a return by themselves; staff remain responsible for checking ownership evidence.')
h('Issues resolved during integration')
p('The baseline allowed rejected candidates to be confirmed and did not fully protect a found item from another confirmation path. Explicit state checks, a transaction and unique indexes now protect the return. Old candidates previously survived a narrower parameter setting; the active flag now separates current suggestions from retained history. The interface also displayed old threshold constants; it now reads the actual configuration. Adding building proximity and colour groups increases some false candidates, demonstrating that a more detailed similarity rule does not automatically improve precision.')
h('Limitations and lessons')
p('The main lesson is to distinguish a candidate-ranking feature from an ownership decision. A synthetic test collection makes defects reproducible but can overstate retrieval success. Parameters need review with independently labelled real examples before deployment. The lightweight HTTP server, publicly documented demo accounts and local unencrypted transport are suitable only for a single-machine demonstration. Production use would require formal account provisioning, HTTPS, a production server, rate limiting, backups and a privacy review. No claim is made of real-campus user testing, published-research replication or automatic notifications.')

chapter('8 References and deliverable links')
p('[1] SQLite. Query Planning. https://www.sqlite.org/queryplanner.html (accessed 1 December 2026).')
p('[2] SQLite. Partial Indexes. https://www.sqlite.org/partialindex.html (accessed 1 December 2026).')
p('[3] Manning, C. D., Raghavan, P., & Schütze, H. (2008). Introduction to Information Retrieval. Cambridge University Press. Online edition: https://nlp.stanford.edu/IR-book/ . See retrieval evaluation and Jaccard similarity.')
h('Source and recording links')
p('Source code repository: '+(info['repository_url'] or 'Not yet provided. A working online repository link is required before submission.'))
p('Video demonstration: '+(info['video_url'] or 'Not yet provided. Record and upload a 5–8 minute screencast, then insert its working share link before submission.'))
p('Presentation: the accompanying materials include presentation content; an editable Spaces deck is supplied separately. No public sharing permission is asserted.')
h('Reproduction instructions')
p('From the project folder, run python start.py to initialize only if no database exists and start the local interface. To intentionally rebuild the synthetic experiment, stop the service and run python run_all.py. Then run python eval/compare.py, python eval/evaluate.py and python eval/benchmark.py. Run python -m unittest discover -s tests -p test_final.py -v for regression verification. The supplied SQLite file supports direct inspection; sql/schema.sql and seed.py reproduce it from source.')
h('Submission status')
p('The report content and software evidence are prepared. Undergraduate majors, the assigned group number, the online repository and the recording link were not available at preparation time. These fields must be completed with authentic information, and the report prefix must be confirmed against the course naming rule. The source package contains submission_info.json and an explicit checklist for this final handoff. Missing information is not replaced by fabricated qualifications or links.')
d.core_properties.title='Smart Lost and Found Management System'
d.core_properties.author='DSC5003 project group'
name=info.get('report_prefix','DSC5003')+'-report.docx'
d.save(O/name)
# Full schema dictionary is generated from the exact delivered database.
c=sqlite3.connect(R/'data/lostfound.db');lines=['# Final database dictionary','', 'Generated from PRAGMA table_info and foreign_key_list of the delivered schema.','']
for (name,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
 lines+=['## '+name,'','| Column | Type | Not null | Primary key | Default |','|---|---|---|---|---|']
 for _,col,typ,nn,default,pk in c.execute('PRAGMA table_info('+name+')'):lines.append(f'| {col} | {typ} | {nn} | {pk} | {default} |')
 lines+=['', 'Foreign keys: '+str(c.execute('PRAGMA foreign_key_list('+name+')').fetchall()),'']
(R/'docs/data_dictionary.md').write_text('\n'.join(lines),encoding='utf-8');c.close()
print('Report written:',O/(info.get('report_prefix','DSC5003')+'-report.docx'))

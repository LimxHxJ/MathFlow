import os, tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Set test URL before app import. Never modify the user's DB.
_tmp = tempfile.TemporaryDirectory()
os.environ['MATHFLOW_DATABASE_URL'] = 'sqlite:///' + (Path(_tmp.name)/'test.db').as_posix()
from app.main import app

@pytest.fixture(scope='module')
def client():
    with TestClient(app) as c: yield c

def login(c,name):
    r=c.post('/api/v1/auth/login',json={'username':name,'password':'mathflow-demo'}); assert r.status_code==200
    return {'Authorization':'Bearer '+r.json()['access_token']}
def p(c,method,path,h,body=None,expected=200):
    r=c.request(method,'/api/v1'+path,headers=h,**({'json':body} if body is not None else {})); assert r.status_code==expected,r.text
    return r.json() if r.content else None

def test_health_and_permissions(client):
    assert client.get('/api/v1/health').json()['status']=='ok'
    assert client.get('/api/v1/teacher/classes').status_code==401
    h=login(client,'student1'); p(client,'GET','/teacher/classes',h,expected=403)
    p(client,'GET','/questions',h,expected=403)
    p(client,'POST','/auth/logout',h,expected=204); p(client,'GET','/auth/me',h,expected=401)

def test_complete_workflow(client):
    t=login(client,'teacher'); s=login(client,'student1'); other=login(client,'student2'); admin=login(client,'admin')
    cs=p(client,'GET','/teacher/classes',t); cid=cs[0]['id']; students=p(client,'GET',f'/teacher/classes/{cid}/students',t)
    sid=next(u['id'] for u in students if u['username']=='student1')
    q=p(client,'GET','/questions',t)[0]
    p(client,'POST','/teacher/assignments',t,{'classroom_id':cid,'title':'빈 과제','question_ids':[]},422)
    a=p(client,'POST','/teacher/assignments',t,{'classroom_id':cid,'title':'테스트 과제','question_ids':[q['id']]},201); aid=a['id']
    p(client,'POST',f'/teacher/assignments/{aid}/publish',t,{'student_ids':[sid]})
    p(client,'GET',f'/student/assignments/{aid}',other,expected=404)
    d=p(client,'GET',f'/student/assignments/{aid}',s); item=d['items'][0]; assert 'answer' not in item and 'explanation' not in item
    # revise original question, but assigned version must remain unchanged
    qnew={k:q[k] for k in ['concept_id','kind','prompt','options','answer','explanation','difficulty','source']}; qnew['answer']='2' if q['answer']!='2' else '1'
    v=p(client,'PUT',f'/admin/questions/{q["id"]}',admin,qnew); assert v['version']==2
    body={'answers':[{'item_id':item['item_id'],'response':q['answer'],'elapsed_seconds':10}]}
    p(client,'PUT',f'/student/assignments/{aid}/draft',s,body)
    d=p(client,'GET',f'/student/assignments/{aid}',s); assert d['items'][0]['response']==q['answer']
    assert p(client,'POST',f'/student/assignments/{aid}/submit',s,body)['score']==1
    p(client,'POST',f'/student/assignments/{aid}/submit',s,body,409)
    d=p(client,'GET',f'/student/assignments/{aid}',s); assert d['items'][0]['answer']==q['answer'] and d['items'][0]['is_correct']
    stats=p(client,'GET',f'/teacher/classes/{cid}/analytics',t); assert stats['submitted_count']==1 and stats['accuracy']==100
    stats=p(client,'GET','/student/analytics',s); assert stats['accuracy']==100 and stats['total']==1
    p(client,'PATCH',f'/admin/questions/{q["id"]}/deactivate',admin); assert q['id'] not in [x['id'] for x in p(client,'GET','/questions',t)]

def test_class_creation_and_enrollment(client):
    t=login(client,'teacher'); c=p(client,'POST','/teacher/classes',t,{'name':'테스트 학급'},201)
    sid=p(client,'GET','/teacher/demo-students',t)[0]['id']
    p(client,'POST',f'/teacher/classes/{c["id"]}/students',t,{'student_id':sid},201)
    p(client,'POST',f'/teacher/classes/{c["id"]}/students',t,{'student_id':sid},409)
    assert len(p(client,'GET',f'/teacher/classes/{c["id"]}/students',t))==1

def test_numeric_equivalence():
    from app.main import answer_correct
    from types import SimpleNamespace
    q=SimpleNamespace(kind='numeric',answer='1/2')
    assert all(answer_correct(q,x) for x in ['1/2','0.5','2/4'])
    assert not any(answer_correct(q,x) for x in ['1/0','abc','0.51',''])

def test_v02_class_management(client):
    t=login(client,'teacher'); s=login(client,'student1')
    c=p(client,'POST','/teacher/classes',t,{'name':'운영 테스트'},201); cid=c['id']
    assert p(client,'PUT',f'/teacher/classes/{cid}',t,{'name':'변경된 학급','grade':'고2'})['name']=='변경된 학급'
    p(client,'PUT',f'/teacher/classes/{cid}',s,{'name':'금지'},403)
    sid=p(client,'GET','/teacher/demo-students',t)[0]['id']
    p(client,'POST',f'/teacher/classes/{cid}/students',t,{'student_id':sid},201)
    p(client,'DELETE',f'/teacher/classes/{cid}/students/{sid}',t,expected=204)
    assert p(client,'GET',f'/teacher/classes/{cid}/students',t)==[]
    assert p(client,'PATCH',f'/teacher/classes/{cid}/archive',t)['archived']
    p(client,'POST',f'/teacher/classes/{cid}/students',t,{'student_id':sid},409)
    assert not p(client,'PATCH',f'/teacher/classes/{cid}/restore',t)['archived']
    p(client,'POST',f'/teacher/classes/{cid}/students',t,{'student_id':sid},201)

def test_v02_assignment_operations(client):
    from datetime import datetime,timezone,timedelta
    t=login(client,'teacher'); s=login(client,'student1'); s2=login(client,'student2')
    c=p(client,'POST','/teacher/classes',t,{'name':'개별 배부 테스트'},201); cid=c['id']
    students=p(client,'GET','/teacher/demo-students',t); sid=next(x['id'] for x in students if x['username']=='student1'); sid2=next(x['id'] for x in students if x['username']=='student2')
    for id in [sid,sid2]: p(client,'POST',f'/teacher/classes/{cid}/students',t,{'student_id':id},201)
    q1,q2,*_=p(client,'GET','/questions',t); due=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat(); later=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()
    body={'classroom_id':cid,'title':'초안','question_ids':[q1['id']],'due_at':due}
    a=p(client,'POST','/teacher/assignments',t,body,201); aid=a['id']
    p(client,'PATCH',f'/teacher/classes/{cid}/archive',t,expected=409)
    assert p(client,'PUT',f'/teacher/assignments/{aid}',t,{**body,'title':'수정된 과제','question_ids':[q2['id'],q1['id']]})['title']=='수정된 과제'
    assert [q['id'] for q in p(client,'GET',f'/teacher/assignments/{aid}',t)['items']]==[q2['id'],q1['id']]
    p(client,'POST',f'/teacher/assignments/{aid}/publish',t,{'student_ids':[sid]})
    p(client,'GET',f'/student/assignments/{aid}',s2,expected=404)
    p(client,'PUT',f'/teacher/assignments/{aid}',t,body,409)
    p(client,'DELETE',f'/teacher/classes/{cid}/students/{sid}',t,expected=409)
    p(client,'PATCH',f'/teacher/classes/{cid}/archive',t,expected=409)
    p(client,'PATCH',f'/teacher/assignments/{aid}/due',t,{'due_at':due},422)
    p(client,'PATCH',f'/teacher/assignments/{aid}/due',t,{'due_at':later})
    d=p(client,'GET',f'/student/assignments/{aid}',s); item=d['items'][0]; payload={'answers':[{'item_id':item['item_id'],'response':q2['answer'],'elapsed_seconds':12}]}
    p(client,'PUT',f'/student/assignments/{aid}/draft',s,payload)
    p(client,'DELETE',f'/teacher/assignments/{aid}',t,expected=409)
    p(client,'PATCH',f'/teacher/assignments/{aid}/archive',t)
    p(client,'POST',f'/student/assignments/{aid}/submit',s,payload,409)
    assert p(client,'GET',f'/student/assignments/{aid}',s)['closed']
    assert p(client,'GET',f'/student/assignments/{aid}',s)['items'][0]['response']==q2['answer']
    draft=p(client,'POST','/teacher/assignments',t,body,201)
    p(client,'DELETE',f'/teacher/assignments/{draft["id"]}',t,expected=204)
    p(client,'GET',f'/teacher/assignments/{draft["id"]}',t,expected=404)
    p(client,'PATCH',f'/teacher/classes/{cid}/archive',t)
    p(client,'POST','/teacher/assignments',t,body,409)
    # archived course keeps its recipient statistics
    assert p(client,'GET',f'/teacher/classes/{cid}/analytics',t)['assigned_count']==1

def test_v02_admin_registration_and_version_guard(client):
    t=login(client,'teacher'); admin=login(client,'admin'); stu=login(client,'student1')
    concept=p(client,'GET','/concepts',admin)[0]['id']; body={'concept_id':concept,'kind':'numeric','prompt':'1+2=?','answer':'3','explanation':'1+2=3','difficulty':1}
    q=p(client,'POST','/admin/questions',admin,body,201)
    for action in ['submit','approve']: p(client,'PATCH',f'/admin/questions/{q["id"]}/review',admin,{'action':action,'version':1})
    p(client,'POST','/admin/questions',stu,body,403)
    cid=p(client,'GET','/teacher/classes',t)[0]['id']; a=p(client,'POST','/teacher/assignments',t,{'classroom_id':cid,'title':'비활성 문항 테스트','question_ids':[q['id']]},201)
    p(client,'PATCH',f'/admin/questions/{q["id"]}/deactivate',admin)
    p(client,'POST',f'/teacher/assignments/{a["id"]}/publish',t,{},409)
    p(client,'DELETE',f'/teacher/assignments/{a["id"]}',t,expected=204)

def test_v03_content_seed_and_review(client):
    t=login(client,'teacher'); admin=login(client,'admin'); student=login(client,'student1')
    allq=p(client,'GET','/questions',admin); assert len(allq)>=60
    from app.cms_seed import demo_rows,seed_cms
    from app.db import SessionLocal
    assert len(list(demo_rows()))==48
    with SessionLocal() as db: seed_cms(db)
    assert len(p(client,'GET','/questions',admin))==len(allq)
    c=p(client,'GET','/concepts',admin)[0]; assert c['subunit'] and c['school_level']
    body={'concept_id':c['id'],'kind':'numeric','prompt':'CMS 테스트 4+5=?','answer':'9','explanation':'4+5=9','difficulty':1,'intent':'덧셈','expected_seconds':25}
    q=p(client,'POST','/admin/questions',admin,body,201); qid=q['id']; assert q['review_status']=='draft'
    assert qid not in [q['id'] for q in p(client,'GET','/questions',t)]
    cid=p(client,'GET','/teacher/classes',t)[0]['id']; p(client,'POST','/teacher/assignments',t,{'classroom_id':cid,'title':'미승인','question_ids':[qid]},422)
    path=f'/admin/questions/{qid}/review'
    p(client,'PATCH',path,student,{'action':'submit','version':1},403)
    p(client,'PATCH',path,admin,{'action':'approve','version':1},409)
    assert p(client,'PATCH',path,admin,{'action':'submit','version':1})['review_status']=='pending'
    p(client,'PATCH',path,admin,{'action':'reject','version':1},422)
    assert p(client,'PATCH',path,admin,{'action':'reject','version':1,'note':'보완 필요'})['review_status']=='rejected'
    v=p(client,'PUT',f'/admin/questions/{qid}',admin,{**body,'explanation':'4에 5를 더하면 9'},200); assert v['version']==2 and v['review_status']=='draft'
    p(client,'PATCH',path,admin,{'action':'submit','version':1},409)
    p(client,'PATCH',path,admin,{'action':'submit','version':2})
    p(client,'PATCH',path,admin,{'action':'approve','version':2})
    assert qid in [q['id'] for q in p(client,'GET','/questions',t)]
    hist=p(client,'GET',f'/admin/questions/{qid}/versions',admin); assert [v['review_status'] for v in hist]==['approved','rejected']
    p(client,'PATCH',f'/admin/questions/{qid}/deactivate',admin); p(client,'PATCH',f'/admin/questions/{qid}/activate',admin)
    assert qid in [q['id'] for q in p(client,'GET','/questions',t)]

def test_v03_csv_atomic_and_curriculum(client):
    admin=login(client,'admin'); teacher=login(client,'teacher')
    body={'code':'TEST-CMS','name':'분수','school_level':'중학교','grade':'중1','course':'수학','unit':'수와 연산','subunit':'유리수'}
    c=p(client,'POST','/admin/concepts',admin,body,201); p(client,'POST','/admin/concepts',admin,body,409)
    p(client,'PUT',f'/admin/concepts/{c["id"]}',admin,{**body,'name':'유리수의 연산'})
    import csv,io
    from app.main import CSV_FIELDS
    out=io.StringIO(); w=csv.writer(out); w.writerow(CSV_FIELDS);w.writerow(['TEST-CMS','numeric','1/2+1/2=?','[]','1','분모가 같아 더하면 1',1,'자체 제작','분수 덧셈',60]); good=out.getvalue()
    w.writerow(['BAD','numeric','1+1=?','[]','2','2',1,'자체 제작','덧셈',60]); bad=out.getvalue()
    path='/admin/questions/import-csv'; before=len(p(client,'GET','/questions',admin))
    p(client,'POST',path,teacher,{'content':good},403)
    result=p(client,'POST',path,admin,{'content':bad,'commit':True}); assert result['inserted']==0 and len(result['errors'])==1
    assert len(p(client,'GET','/questions',admin))==before
    result=p(client,'POST',path,admin,{'content':'\ufeff'+good}); assert result['valid']==1 and result['inserted']==0
    assert p(client,'POST',path,admin,{'content':good,'commit':True})['inserted']==1
    assert p(client,'POST',path,admin,{'content':good,'commit':True})['inserted']==0
    p(client,'PUT',f'/admin/concepts/{c["id"]}',admin,body,409)

def test_v03_analytics_versioned(client):
    admin=login(client,'admin'); teacher=login(client,'teacher')
    p(client,'GET','/admin/question-analytics',teacher,expected=403)
    rows=p(client,'GET','/admin/question-analytics',admin)
    assert any(x['attempts']>0 and x['accuracy']==100 for x in rows)
    assert any(x['attempts']==0 and x['accuracy'] is None for x in rows)
    assert len({x['version_id'] for x in rows})==len(rows)


def test_v04_bookmarks_review_and_history(client):
    t=login(client,'teacher'); s=login(client,'student4'); other=login(client,'student5'); admin=login(client,'admin')
    cid=p(client,'GET','/teacher/classes',t)[0]['id']; sid=next(x['id'] for x in p(client,'GET',f'/teacher/classes/{cid}/students',t) if x['username']=='student4')
    questions=p(client,'GET','/questions',t); q=next(x for x in questions if x['kind']=='choice' and sum(y['concept_id']==x['concept_id'] for y in questions)>1)
    aid=p(client,'POST','/teacher/assignments',t,{'classroom_id':cid,'title':'v0.4 복습 테스트','question_ids':[q['id']]},201)['id']; p(client,'POST',f'/teacher/assignments/{aid}/publish',t,{'student_ids':[sid]})
    item=p(client,'GET',f'/student/assignments/{aid}',s)['items'][0]; wrong=next(o['id'] for o in q['options'] if o['id']!=q['answer']); assert not item['bookmarked']
    body={'answers':[{'item_id':item['item_id'],'response':wrong,'elapsed_seconds':12,'bookmarked':True}]}
    p(client,'PUT',f'/student/assignments/{aid}/draft',s,body)
    restored=p(client,'GET',f'/student/assignments/{aid}',s)['items'][0]; assert restored['bookmarked'] and restored['response']==wrong and restored['elapsed_seconds']==12 and 'answer' not in restored
    assert p(client,'POST',f'/student/assignments/{aid}/submit',s,body)['score']==0
    result=p(client,'GET',f'/student/assignments/{aid}',s); ansid=result['items'][0]['answer_id']; assert result['items'][0]['bookmarked']
    before=p(client,'GET','/student/analytics',s); teacher_before=p(client,'GET',f'/teacher/classes/{cid}/analytics',t)
    review=p(client,'GET','/student/review',s); assert any(x['answer_id']==ansid and not x['reviewed'] for x in review)
    assert not any(x['answer_id']==ansid for x in p(client,'GET','/student/review',other)); p(client,'GET','/student/review',t,expected=403)
    p(client,'POST','/student/practice',other,{'source_answer_id':ansid,'mode':'retry'},404)
    retry=p(client,'POST','/student/practice',s,{'source_answer_id':ansid,'mode':'retry'},201); assert retry['question']['version_id']==item['version_id'] and 'answer' not in retry['question']
    assert p(client,'POST','/student/practice',s,{'source_answer_id':ansid,'mode':'retry'},201)['id']==retry['id']
    p(client,'GET',f'/student/practice/{retry["id"]}',other,expected=404)
    p(client,'POST',f'/student/practice/{retry["id"]}/submit',other,{'response':q['answer']},404)
    p(client,'POST',f'/student/practice/{retry["id"]}/submit',s,{'response':'invalid'},422)
    graded=p(client,'POST',f'/student/practice/{retry["id"]}/submit',s,{'response':q['answer'],'elapsed_seconds':8}); assert graded['is_correct'] and graded['question']['answer']==q['answer']
    p(client,'POST',f'/student/practice/{retry["id"]}/submit',s,{'response':q['answer']},409)
    assert next(x for x in p(client,'GET','/student/review',s) if x['answer_id']==ansid)['reviewed']
    similar=p(client,'POST','/student/practice',s,{'source_answer_id':ansid,'mode':'similar'},201); sq=similar['question']; assert sq['id']!=q['id'] and sq['concept_id']==q['concept_id'] and 'answer' not in sq
    target=next(x for x in questions if x['id']==sq['id']); assert target['active'] and target['review_status']=='approved'
    p(client,'POST',f'/student/practice/{similar["id"]}/submit',s,{'response':target['answer'],'elapsed_seconds':5})
    assert p(client,'GET','/student/analytics',s)==before; assert p(client,'GET',f'/teacher/classes/{cid}/analytics',t)==teacher_before
    assert p(client,'GET',f'/student/assignments/{aid}',s)['score']==0
    history=p(client,'GET','/student/history',s); assert any(x['type']=='assignment' and x['assignment_id']==aid and x['correct']==0 for x in history); assert any(x['type']=='retry' and x['id']==retry['id'] and x['correct']==1 for x in history); assert any(x['type']=='similar' and x['id']==similar['id'] for x in history)


def test_v05_reports_scope_and_calculation(client):
    from app.db import SessionLocal
    from app.models import Recipient, Assignment, PracticeAttempt, User, Classroom
    from app.security import hash_password
    from sqlalchemy import select
    t=login(client,'teacher'); s=login(client,'student5'); admin=login(client,'admin')
    sid=p(client,'GET','/auth/me',s)['id']
    c=p(client,'POST','/teacher/classes',t,{'name':'v05 분석 전용','grade':'고1'},201); cid=c['id']
    p(client,'POST',f'/teacher/classes/{cid}/students',t,{'student_id':sid},201)
    questions=p(client,'GET','/questions',t); first=next(x for x in questions if x['kind']=='choice'); q=[first]+[x for x in questions if x['concept_id']==first['concept_id'] and x['kind']=='numeric'][:2]; assert len(q)==3
    path=f'/teacher/classes/{cid}/learning-report'
    empty=p(client,'GET',path,t); assert empty['assessment']['accuracy'] is None and empty['students'][0]['concepts'][0]['state']=='데이터 부족'
    def complete(qs,title,correct,seconds=12):
        a=p(client,'POST','/teacher/assignments',t,{'classroom_id':cid,'title':title,'question_ids':[x['id'] for x in qs]},201)['id']
        p(client,'POST',f'/teacher/assignments/{a}/publish',t,{'student_ids':[sid]})
        items=p(client,'GET',f'/student/assignments/{a}',s)['items']
        answers=[{'item_id':it['item_id'],'response':x['answer'] if correct else (next(o['id'] for o in x['options'] if o['id']!=x['answer']) if x['kind']=='choice' else str(int(x['answer'])+1)),'elapsed_seconds':seconds} for it,x in zip(items,qs)]
        p(client,'POST',f'/student/assignments/{a}/submit',s,{'answers':answers})
        return a
    a1=complete(q,'v05 초기',False); a2=complete(q[:1],'v05 재평가',True,0)
    source=p(client,'GET',f'/student/assignments/{a1}',s)['items'][0]['answer_id']
    pr=p(client,'POST','/student/practice',s,{'source_answer_id':source,'mode':'retry'},201)
    p(client,'POST',f'/student/practice/{pr["id"]}/submit',s,{'response':q[0]['answer'],'elapsed_seconds':7})
    # Set deterministic UTC timestamps across KST midnight, preserve logical order.
    with SessionLocal() as db:
        for aid,stamp in [(a1,'2026-01-01T14:59:00+00:00'),(a2,'2026-01-01T15:01:00+00:00')]:
            db.get(Assignment,aid).published_at=stamp
            db.scalar(select(Recipient).where(Recipient.assignment_id==aid)).submitted_at=stamp
        db.get(PracticeAttempt,pr['id']).submitted_at='2026-01-01T15:02:00+00:00'
        foreign=User(username='other-v05-teacher',name='Other',role='teacher',password_hash=hash_password('mathflow-demo'));db.add(foreign);db.flush();other=Classroom(teacher_id=foreign.id,name='Other classroom',grade='고1');db.add(other);db.flush();other_id=other.id;db.commit()
    d=p(client,'GET',path,t); assert d['assessment']['total']==3 and d['assessment']['correct']==1 and d['assessment']['accuracy']==33.3
    assert d['assessment_events']['total']==4 and d['assessment_events']['timed_count']==3 and d['assessment_events']['avg_seconds']==12
    assert d['practice']['total']==1 and d['practice']['accuracy']==100 and d['participation']['submission_rate']==100
    assert len(d['support'])==1 and d['support'][0]['total']==3
    assert [(x['date'],x['assessment']['total']) for x in d['trend']]==[('2026-01-01',3),('2026-01-02',1)]
    i=next(x for x in d['items'] if x['id']==q[0]['id']); assert i['total']==2 and i['correct']==1 and sum(x['count'] for x in i['options'])==2
    filtered=p(client,'GET',path+'?start=2026-01-02&end=2026-01-02',t); assert filtered['assessment']['total']==1 and filtered['assessment']['accuracy']==100 and filtered['practice']['total']==1 and filtered['participation']['assigned']==1
    detail=p(client,'GET',path+f'?student_id={sid}',t); assert detail['assessment']==d['assessment'] and not detail['items']
    p(client,'GET',path+'?student_id=999999',t,expected=404);p(client,'GET',path,s,expected=403);p(client,'GET',path+'?start=2026-01-02&end=2026-01-01',t,expected=422)
    p(client,'GET',f'/teacher/classes/{other_id}/learning-report',t,expected=404)
    otherh=login(client,'other-v05-teacher');p(client,'GET',path,otherh,expected=404)
    personal=p(client,'GET','/student/learning-report?start=2026-01-01&end=2026-01-02',s);assert personal['assessment']['total']==3 and personal['students'][0]['id']==sid and not personal['items']
    kpi=p(client,'GET','/admin/learning-kpi?start=2026-01-01&end=2026-01-02',admin);assert kpi['assessment']['total']==3 and kpi['activity']['assessed_students']==1 and not kpi['students'] and not kpi['items'] and not kpi['assignments'] and not kpi['support']
    p(client,'GET','/admin/learning-kpi',t,expected=403);p(client,'GET','/student/learning-report',admin,expected=403)


def test_v06_knowledge_map_and_dag(client):
    t=login(client,'teacher'); s=login(client,'student3'); admin=login(client,'admin')
    sid=p(client,'GET','/auth/me',s)['id']; cs=p(client,'GET','/concepts',admin); ids={c['code']:c['id'] for c in cs}
    a,b,c,d,e,f=[ids[f'C{i:03}'] for i in range(1,7)]
    base=p(client,'GET','/admin/knowledge-map',admin); assert not base['diagnoses']; assert {'source':a,'target':b} in base['edges']
    for invalid in ([a],[f],[b,b],[999999]):
        p(client,'PUT',f'/admin/concepts/{a}/prerequisites',admin,{'prerequisite_ids':invalid},422)
    assert p(client,'GET','/admin/knowledge-map',admin)==base
    p(client,'PUT',f'/admin/concepts/{a}/prerequisites',t,{'prerequisite_ids':[]},403)
    p(client,'GET','/admin/knowledge-map',s,expected=403)
    # Change then restore one direct link without changing historical questions.
    original=next(n['prerequisites'] for n in base['nodes'] if n['id']==d)
    changed=p(client,'PUT',f'/admin/concepts/{d}/prerequisites',admin,{'prerequisite_ids':[a]}); assert {'source':a,'target':d} in changed['edges']
    assert all(changed['order'].index(x['source'])<changed['order'].index(x['target']) for x in changed['edges'])
    p(client,'PUT',f'/admin/concepts/{d}/prerequisites',admin,{'prerequisite_ids':original})
    classroom=p(client,'POST','/teacher/classes',t,{'name':'v06 진단 전용'},201)['id']; p(client,'POST',f'/teacher/classes/{classroom}/students',t,{'student_id':sid},201)
    path=f'/teacher/classes/{classroom}/students/{sid}/knowledge-map'
    empty=p(client,'GET',path,t); assert all(n['state']=='데이터 부족' and n['accuracy'] is None for n in empty['nodes']); assert all(not x['candidates'] for x in empty['diagnoses'])
    qs=p(client,'GET','/questions',t); targets=[q for q in qs if q['concept_id']==f][:3]; known=[q for q in qs if q['concept_id']==c][:3]; weak=[q for q in qs if q['concept_id']==e][:3]; chosen=targets+known+weak; assert len(chosen)==9
    aid=p(client,'POST','/teacher/assignments',t,{'classroom_id':classroom,'title':'개념 연결 테스트','question_ids':[q['id'] for q in chosen]},201)['id']; p(client,'POST',f'/teacher/assignments/{aid}/publish',t,{'student_ids':[sid]})
    items=p(client,'GET',f'/student/assignments/{aid}',s)['items']; qmap={q['id']:q for q in chosen}; answers=[{'item_id':it['item_id'],'response':qmap[it['id']]['answer'] if qmap[it['id']]['concept_id']==c else ''} for it in items]; p(client,'POST',f'/student/assignments/{aid}/submit',s,{'answers':answers})
    result=p(client,'GET',path,t); nodes={n['id']:n for n in result['nodes']}; assert nodes[f]['state']=='취약' and nodes[e]['state']=='취약' and nodes[c]['state']=='양호' and nodes[a]['state']=='데이터 부족'
    diag=next(x for x in result['diagnoses'] if x['concept_id']==f); candidates={x['concept_id']:x for x in diag['candidates']}; assert c not in candidates and e in candidates and d in candidates and a in candidates; assert candidates[e]['path']==[e,f] and candidates[d]['action']=='추가 진단'; assert diag['steps'][-1]['concept_id']==f
    assert all(result['order'].index(x['concept_id'])<result['order'].index(y['concept_id']) for x,y in zip(diag['steps'],diag['steps'][1:]))
    personal=p(client,'GET','/student/knowledge-map',s); assert any(n['id']==f and n['total']>=3 for n in personal['nodes'])
    p(client,'GET',path,s,expected=403); p(client,'GET',path.replace(f'/students/{sid}/','/students/999999/'),t,expected=404)
    other=login(client,'other-v05-teacher');p(client,'GET',path,other,expected=404)
    p(client,'GET',path+'?start=2026-01-02&end=2026-01-01',t,expected=422)
    assert all(n['total']==0 for n in p(client,'GET',path+'?end=2000-01-01',t)['nodes'])
    assert 'answer' not in str(result.keys())


def test_v07_adaptive_plan_workflow(client):
    from app.db import SessionLocal
    from app.models import User, Enrollment
    from app.security import hash_password
    with SessionLocal() as db:
        u=User(username='adaptive-test-student',name='Adaptive Student',role='student',password_hash=hash_password('mathflow-demo'));db.add(u);db.commit();sid=u.id
    t=login(client,'teacher');s=login(client,'adaptive-test-student');other=login(client,'student2');foreign=login(client,'other-v05-teacher')
    cid=p(client,'POST','/teacher/classes',t,{'name':'v07 보충학습 검증'},201)['id']
    with SessionLocal() as db: db.add(Enrollment(classroom_id=cid,student_id=sid));db.commit()
    root=f'/teacher/classes/{cid}/students/{sid}'
    qs=p(client,'GET','/questions',t); qmap={q['id']:q for q in qs}; target=next(c['id'] for c in p(client,'GET','/concepts',t) if c['code']=='C006')
    chosen=[q for q in qs if q['concept_id']==target and q['difficulty']==3][:3];assert len(chosen)==3
    aid=p(client,'POST','/teacher/assignments',t,{'classroom_id':cid,'title':'사전 평가','question_ids':[q['id'] for q in chosen]},201)['id'];p(client,'POST',f'/teacher/assignments/{aid}/publish',t,{'student_ids':[sid]})
    body={'baseline_assignment_id':aid,'concept_id':target}
    p(client,'POST',root+'/remediation-preview',t,body,422)
    def submit(assignment,correct):
        items=p(client,'GET',f'/student/assignments/{assignment}',s)['items'];assert all('answer' not in it for it in items)
        return p(client,'POST',f'/student/assignments/{assignment}/submit',s,{'answers':[{'item_id':it['item_id'],'response':qmap[it['id']]['answer'] if correct else '', 'elapsed_seconds':5} for it in items]})
    assert submit(aid,False)['score']==0
    assert next(x for x in p(client,'GET',root+'/remediation-baselines',t) if x['id']==aid)['concepts'][0]['total']==3
    preview=p(client,'POST',root+'/remediation-preview',t,body); assert preview['steps'][-1]['concept_id']==target and len(preview['steps'])>1
    assert preview['pairs'] and len(preview['pairs'])==len(preview['post']);assert all(q['difficulty']==3 and q['id'] not in {x['id'] for x in chosen} for q in preview['post'])
    assert not set(q['version_id'] for q in preview['post']) & set(preview['recommended_version_ids'])
    p(client,'POST',root+'/remediation-preview',foreign,body,404);p(client,'POST',root+'/remediation-preview',s,body,403)
    # Teacher changes selection; invalid post overlap rejected; approval creates a real assignment.
    selected=preview['recommended_version_ids'][:-1];assert selected
    create={**body,'practice_version_ids':selected,'reassessment_version_ids':[q['version_id'] for q in preview['post']]}
    p(client,'POST',root+'/remediation-plans',t,{**create,'practice_version_ids':create['reassessment_version_ids']},422)
    plan=p(client,'POST',root+'/remediation-plans',t,create,201); pid=plan['id']; practice=plan['practice']['id'];assert plan['comparison']['before_accuracy']==0 and plan['comparison']['after_accuracy'] is None
    assert len(plan['selected_practice'])==len(selected)
    p(client,'POST',root+'/remediation-plans',t,create,409)
    p(client,'POST',f'/teacher/remediation-plans/{pid}/release',t,{},409)
    p(client,'POST',f'/teacher/remediation-plans/{pid}/release',foreign,{},404)
    p(client,'GET',f'/student/assignments/{practice}',other,expected=404)
    own=p(client,'GET','/student/remediation-plans',s)[0];assert 'post' not in own and 'pairs' not in own and 'selected_practice' not in own
    assert not any(x['id']==pid for x in p(client,'GET','/student/remediation-plans',other))
    assert submit(practice,True)['score']==len(selected)
    assert p(client,'GET',root+'/remediation-plans',t)[0]['status']=='재평가 배부 가능'
    released=p(client,'POST',f'/teacher/remediation-plans/{pid}/release',t,{});post=released['reassessment']['id'];assert released['status']=='재평가 대기'
    p(client,'POST',f'/teacher/remediation-plans/{pid}/release',t,{},409)
    assert submit(post,True)['score']==len(preview['pairs'])
    final=p(client,'GET',root+'/remediation-plans',t)[0];assert final['status']=='재평가 완료' and final['comparison']['delta']==100 and final['comparison']['after_accuracy']==100
    assert p(client,'GET',f'/student/assignments/{aid}',s)['score']==0
    p(client,'POST',f'/teacher/remediation-plans/{pid}/cancel',t,expected=409)
    assert p(client,'GET','/student/remediation-plans',s)[0]['comparison']==final['comparison']


def test_v07_stale_reserved_question_and_cancellation(client):
    from app.db import SessionLocal
    from app.models import User, Enrollment
    from app.security import hash_password
    with SessionLocal() as db:
        u=User(username='adaptive-test-student2',name='Adaptive Student 2',role='student',password_hash=hash_password('mathflow-demo'));db.add(u);db.commit();sid=u.id
    t=login(client,'teacher');s=login(client,'adaptive-test-student2');admin=login(client,'admin')
    cid=p(client,'POST','/teacher/classes',t,{'name':'v07 취소 검증'},201)['id']
    with SessionLocal() as db: db.add(Enrollment(classroom_id=cid,student_id=sid));db.commit()
    root=f'/teacher/classes/{cid}/students/{sid}'
    qs=p(client,'GET','/questions',t);q=next(q for q in qs if q['concept_id']==6 and q['difficulty']==3);aid=p(client,'POST','/teacher/assignments',t,{'classroom_id':cid,'title':'사전 평가','question_ids':[q['id']]},201)['id'];p(client,'POST',f'/teacher/assignments/{aid}/publish',t,{'student_ids':[sid]});p(client,'POST',f'/student/assignments/{aid}/submit',s,{'answers':[]})
    body={'baseline_assignment_id':aid,'concept_id':q['concept_id']};v=p(client,'POST',root+'/remediation-preview',t,body);assert v['post'] and v['recommended_version_ids']
    create={**body,'practice_version_ids':v['recommended_version_ids'],'reassessment_version_ids':[x['version_id'] for x in v['post']]}
    plan=p(client,'POST',root+'/remediation-plans',t,create,201);pid=plan['id'];practice=plan['practice']['id'];p(client,'POST',f'/student/assignments/{practice}/submit',s,{'answers':[]})
    reserved=v['post'][0]['id'];p(client,'PATCH',f'/admin/questions/{reserved}/deactivate',admin)
    p(client,'POST',f'/teacher/remediation-plans/{pid}/release',t,{},409)
    cancelled=p(client,'POST',f'/teacher/remediation-plans/{pid}/cancel',t);assert cancelled['status']=='취소' and cancelled['practice']['status']=='submitted'
    assert p(client,'GET',f'/student/assignments/{practice}',s)['score']==0
    p(client,'POST',f'/teacher/remediation-plans/{pid}/cancel',t,expected=409)
    p(client,'PATCH',f'/admin/questions/{reserved}/activate',admin)

# Import only after test_workflow configures its temporary database.
from test_workflow import client, login, p

def test_stale_tab_revision(client):
    t=login(client,'teacher'); s=login(client,'student5')
    cid=p(client,'GET','/teacher/classes',t)[0]['id']; sid=p(client,'GET','/auth/me',s)['id']
    q=p(client,'GET','/questions',t)[0]
    a=p(client,'POST','/teacher/assignments',t,{'classroom_id':cid,'title':'v08 동시 편집 테스트','question_ids':[q['id']]},201);aid=a['id']
    p(client,'POST',f'/teacher/assignments/{aid}/publish',t,{'student_ids':[sid]})
    d=p(client,'GET',f'/student/assignments/{aid}',s); it=d['items'][0]; rev=d['revision']; assert rev==0
    body={'revision':rev,'answers':[{'item_id':it['item_id'],'response':q['answer'],'elapsed_seconds':10}]}
    assert p(client,'PUT',f'/student/assignments/{aid}/draft',s,body)['revision']==1
    stale={'revision':rev,'answers':[{'item_id':it['item_id'],'response':'','elapsed_seconds':1}]}
    p(client,'PUT',f'/student/assignments/{aid}/draft',s,stale,409)
    p(client,'POST',f'/student/assignments/{aid}/submit',s,stale,409)
    current=p(client,'GET',f'/student/assignments/{aid}',s); assert current['items'][0]['response']==q['answer'] and current['revision']==1
    body['revision']=1; assert p(client,'POST',f'/student/assignments/{aid}/submit',s,body)['score']==1

def test_numeric_bounds():
    from app.main import answer_correct
    from types import SimpleNamespace
    q=SimpleNamespace(kind='numeric',answer='1/2')
    assert answer_correct(q,'5e-1') and answer_correct(q,'+.5')
    assert not answer_correct(q,'1e99999999999999999') and not answer_correct(q,'1e999')

def test_unpublished_version_policy(client):
    t=login(client,'teacher'); admin=login(client,'admin');cid=p(client,'GET','/teacher/classes',t)[0]['id'];q=p(client,'GET','/questions',t)[-1]
    body={'classroom_id':cid,'title':'v08 문항 변경 테스트','question_ids':[q['id']]}
    a=p(client,'POST','/teacher/assignments',t,body,201);aid=a['id']
    qnew={k:q[k] for k in ['concept_id','kind','prompt','options','answer','explanation','difficulty','source']};qnew['prompt']+=' (검토용)'
    v=p(client,'PUT',f'/admin/questions/{q["id"]}',admin,qnew)
    p(client,'POST',f'/teacher/assignments/{aid}/publish',t,{},409)
    p(client,'PATCH',f'/admin/questions/{q["id"]}/review',admin,{'action':'submit','version':v['version']})
    p(client,'PATCH',f'/admin/questions/{q["id"]}/review',admin,{'action':'approve','version':v['version']})
    p(client,'POST',f'/teacher/assignments/{aid}/publish',t,{},409)
    p(client,'PUT',f'/teacher/assignments/{aid}',t,body)
    d=p(client,'GET',f'/teacher/assignments/{aid}',t);assert d['items'][0]['version_id']==v['version_id']
    p(client,'POST',f'/teacher/assignments/{aid}/publish',t,{})

def test_showcase_isolated(tmp_path):
    import subprocess,sys,sqlite3
    target=tmp_path/'showcase.db'
    result=subprocess.run([sys.executable,'-m','app.demo_data','--output',str(target)],capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    with sqlite3.connect(target) as db:
        assert db.execute('select count(*) from question_versions').fetchone()[0]==60
        assert db.execute("select count(*) from assignment_recipients where status='submitted'").fetchone()[0]>=10
        assert db.execute('select count(*) from remediation_plans where reassessment_assignment_id is not null').fetchone()[0]==1
        assert db.execute('select count(*) from practice_attempts').fetchone()[0]>0
        assert db.execute('pragma foreign_key_check').fetchall()==[]
    before=target.read_bytes();result=subprocess.run([sys.executable,'-m','app.demo_data','--output',str(target)],capture_output=True,text=True)
    assert result.returncode!=0 and target.read_bytes()==before

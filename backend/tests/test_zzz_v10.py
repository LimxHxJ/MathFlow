from test_workflow import client, login, p

def test_enroll_never_logged_in_and_after_logout(client):
    teacher=login(client,'teacher')
    cid=p(client,'POST','/teacher/classes',teacher,{'name':'가입 즉시 등록 검증'},201)['id']
    username='never_online_v10'
    assert p(client,'GET',f'/teacher/demo-students?username={username}',teacher)==[]
    user=p(client,'POST','/auth/register',{},dict(username=username,name='미로그인 학생',password='testpass10',role='student'),201)
    r=client.get(f'/api/v1/teacher/demo-students?username={username}',headers=teacher)
    assert r.status_code==200 and r.headers['cache-control']=='no-store' and r.json()[0]['id']==user['id']
    p(client,'POST',f'/teacher/classes/{cid}/students',teacher,{'student_id':user['id']},201)
    assert user['id'] in [s['id'] for s in p(client,'GET',f'/teacher/classes/{cid}/students',teacher)]
    student={'Authorization':'Bearer '+p(client,'POST','/auth/login',{},dict(username=username,password='testpass10'))['access_token']}
    p(client,'POST','/auth/logout',student,expected=204)
    assert p(client,'GET',f'/teacher/demo-students?username={username}',teacher)[0]['id']==user['id']
    p(client,'GET',f'/teacher/demo-students?username={username}',login(client,'student1'),expected=403)

def test_hosted_invite_required(client,monkeypatch):
    monkeypatch.setenv('MATHFLOW_HOSTED_DEMO','1')
    monkeypatch.setenv('MATHFLOW_DEMO_PASSWORD','private-demo-test-12345')
    body=dict(username='invite_test_v10',name='가상 학생',password='testpass10',role='student')
    p(client,'POST','/auth/register',{},body,403)
    p(client,'POST','/auth/register',{},dict(body,invite_code='wrong'),403)
    p(client,'POST','/auth/register',{},dict(body,invite_code='private-demo-test-12345'),201)

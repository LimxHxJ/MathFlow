from test_workflow import client, login, p


def test_all_students_directory_without_login(client):
    teacher=login(client,'teacher')
    cid=p(client,'POST','/teacher/classes',teacher,{'name':'전체 가입 학생 목록'},201)['id']
    user=p(client,'POST','/auth/register',{},dict(username='directory_student101',name='신규 학생 목록',password='testpass101',role='student'),201)
    other=p(client,'POST','/auth/register',{},dict(username='directory_teacher101',name='신규 교사',password='testpass101',role='teacher'),201)
    res=client.get('/api/v1/teacher/demo-students',headers=teacher)
    assert res.status_code==200 and res.headers['cache-control']=='no-store'
    ids={s['id'] for s in res.json()}
    assert user['id'] in ids and other['id'] not in ids
    assert all(set(s)=={'id','username','name','role'} for s in res.json())
    p(client,'POST',f'/teacher/classes/{cid}/students',teacher,{'student_id':user['id']},201)
    members=p(client,'GET',f'/teacher/classes/{cid}/students',teacher)
    assert user['id'] in {s['id'] for s in members}
    assert user['id'] not in ids-{s['id'] for s in members}
    student=login(client,'student1')
    p(client,'GET','/teacher/demo-students',student,expected=403)

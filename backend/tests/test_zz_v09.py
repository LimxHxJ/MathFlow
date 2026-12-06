from test_workflow import client, login, p

def test_accounts_board_and_scope(client):
    t=login(client,'teacher'); a=login(client,'admin'); other=login(client,'student2')
    b={'username':'newstudent09','name':'신규 학생','password':'testpass09','role':'student'}
    u=p(client,'POST','/auth/register',{},b,201);p(client,'POST','/auth/register',{},b,409)
    p(client,'POST','/auth/register',{},dict(b,username='badadmin09',role='admin'),422)
    s={'Authorization':'Bearer '+p(client,'POST','/auth/login',{},dict(username=b['username'],password=b['password']))['access_token']}
    c=p(client,'POST','/teacher/classes',t,{'name':'v09 통신 테스트'},201)['id'];p(client,'GET',f'/board/classes/{c}/posts',s,expected=404)
    assert p(client,'GET','/teacher/demo-students?username=newstudent09',t)[0]['id']==u['id']
    p(client,'POST',f'/teacher/classes/{c}/students',t,{'student_id':u['id']},201)
    notice=p(client,'POST',f'/board/classes/{c}/posts',t,{'title':'공지','body':'테스트 공지','notice':True},201)
    post=p(client,'POST',f'/board/classes/{c}/posts',s,{'title':'질문','body':'수학 질문'},201)
    p(client,'POST',f'/board/classes/{c}/posts',s,{'title':'공지','body':'권한 확인','notice':True},403)
    assert p(client,'GET',f'/board/classes/{c}/posts',s)[0]['id']==notice['id']
    p(client,'GET',f'/board/posts/{post["id"]}',other,expected=404)
    p(client,'DELETE',f'/board/posts/{notice["id"]}',s,expected=403)
    updated=p(client,'POST',f'/board/posts/{post["id"]}/comments',t,{'body':'답변'},201); assert updated['comments'][0]['body']=='답변'
    p(client,'PUT',f'/board/posts/{post["id"]}',s,{'title':'수정 질문','body':'내용 수정'})
    p(client,'DELETE',f'/teacher/classes/{c}',t,expected=409)
    p(client,'PUT','/auth/profile',s,{'name':'수정된 학생','current_password':'wrong'},403)
    p(client,'PUT','/auth/profile',s,{'name':'수정된 학생','current_password':b['password'],'new_password':'changed09'})
    p(client,'GET','/auth/me',s,expected=401)
    assert p(client,'POST','/auth/login',{},dict(username=b['username'],password='changed09'))['user']['name']=='수정된 학생'
    p(client,'DELETE',f'/board/posts/{post["id"]}/comments/{updated["comments"][0]["id"]}',t,expected=204)
    p(client,'DELETE',f'/board/posts/{post["id"]}',t,expected=204);p(client,'DELETE',f'/board/posts/{notice["id"]}',t,expected=204)
    p(client,'DELETE',f'/teacher/classes/{c}',t,expected=204)

def test_safe_delete(client):
    from app.db import SessionLocal
    from app.highschool_seed import seed_highschool
    t=login(client,'teacher');a=login(client,'admin');s=login(client,'student1')
    c=p(client,'POST','/teacher/classes',t,{'name':'v09 삭제'},201)['id']; sid=p(client,'GET','/teacher/demo-students',t)[0]['id'];p(client,'POST',f'/teacher/classes/{c}/students',t,{'student_id':sid},201)
    q=next(x for x in p(client,'GET','/questions',a) if x['concept_id']>=7 and x['active'] and x['review_status']=='approved')
    # Select an unused generated question by curriculum code, not test-added concepts.
    ids={c['id'] for c in p(client,'GET','/concepts',a) if c['code'].startswith('H')}
    q=next(x for x in p(client,'GET','/questions',a) if x['concept_id'] in ids)
    aid=p(client,'POST','/teacher/assignments',t,{'classroom_id':c,'title':'삭제 전 검증','question_ids':[q['id']]},201)['id']
    p(client,'POST',f'/teacher/assignments/{aid}/publish',t,{})
    p(client,'DELETE',f'/admin/questions/{q["id"]}',a,expected=409)
    p(client,'DELETE',f'/teacher/assignments/{aid}',t,expected=204)
    p(client,'GET',f'/student/assignments/{aid}',s,expected=404)
    p(client,'DELETE',f'/admin/questions/{q["id"]}',a,expected=204)
    with SessionLocal() as db: seed_highschool(db)
    assert q['prompt'] not in [x['prompt'] for x in p(client,'GET','/questions',a)]
    p(client,'DELETE',f'/teacher/classes/{c}',t,expected=204)

def test_graph_layout_and_curriculum(client):
    a=login(client,'admin');s=login(client,'student1'); d=p(client,'GET','/admin/knowledge-map',a)
    assert len({x['course'] for x in d['nodes']})>=7
    nodes=[n for n in d['nodes'] if n['course']=='공통수학Ⅰ'];pos={str(n['id']):{'x':n['id']*10,'y':n['depth']*120+20} for n in nodes};body={'scope':'공통수학Ⅰ','positions':pos}
    p(client,'PUT','/admin/knowledge-map/layout',s,body,403)
    p(client,'PUT','/admin/knowledge-map/layout',a,body)
    assert p(client,'GET','/student/knowledge-map',s)['layouts']['공통수학Ⅰ']==pos
    bad={k:dict(v,y=0) for k,v in pos.items()};p(client,'PUT','/admin/knowledge-map/layout',a,dict(body,positions=bad),422)
    assert p(client,'GET','/admin/knowledge-map',a)['layouts']['공통수학Ⅰ']==pos
    p(client,'DELETE','/admin/knowledge-map/layout?scope=공통수학Ⅰ',a)

"""Local LMS accounts, safe deletion and class communication."""
import re, os, hmac
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, delete, update, or_
from sqlalchemy.exc import IntegrityError
from .db import get_db
from .models import *
from .security import current_user, require, hash_password, verify_password
router=APIRouter(prefix='/api/v1')
def fail(code,msg): raise HTTPException(code,msg)
def public(u): return dict(id=u.id,username=u.username,name=u.name,role=u.role)
class Register(BaseModel):
    username:str=Field(min_length=3,max_length=40)
    name:str=Field(min_length=1,max_length=80)
    password:str=Field(min_length=8,max_length=128)
    role:Literal['teacher','student']
    invite_code:str=Field(default='',max_length=128)
@router.post('/auth/register',status_code=201)
def register(b:Register,db=Depends(get_db)):
    if os.getenv('MATHFLOW_HOSTED_DEMO')=='1':
        secret=os.getenv('MATHFLOW_DEMO_PASSWORD','')
        if not secret or not hmac.compare_digest(b.invite_code.encode(),secret.encode()): fail(403,'시연 초대 코드가 올바르지 않습니다.')
    username=b.username.strip().lower()
    if not re.fullmatch(r'[a-z0-9_]{3,40}',username) or not b.name.strip(): fail(422,'아이디는 영문 소문자·숫자·밑줄 3~40자, 이름은 필수입니다.')
    u=User(username=username,name=b.name.strip(),role=b.role,password_hash=hash_password(b.password));db.add(u)
    try: db.commit()
    except IntegrityError: db.rollback();fail(409,'이미 사용 중인 아이디입니다.')
    return public(u)
class Profile(BaseModel):
    name:str=Field(min_length=1,max_length=80)
    current_password:str=Field(min_length=1,max_length=128)
    new_password:str|None=Field(default=None,min_length=8,max_length=128)
@router.put('/auth/profile')
def profile(b:Profile,u=Depends(current_user),db=Depends(get_db)):
    if not verify_password(b.current_password,u.password_hash): fail(403,'현재 비밀번호가 올바르지 않습니다.')
    if not b.name.strip(): fail(422,'이름을 입력하세요.')
    # Demo accounts are shared and must keep their original credentials.
    if u.username in ['teacher','admin',*[f'student{i}' for i in range(1,6)]]: fail(403,'공용 데모 계정은 변경할 수 없습니다. 신규 계정으로 체험하세요.')
    u.name=b.name.strip()
    if b.new_password:
        u.password_hash=hash_password(b.new_password)
        db.execute(delete(Session).where(Session.user_id==u.id))
    db.commit();return {**public(u),'relogin':bool(b.new_password)}

def owned(db,cid,u):
    c=db.get(Classroom,cid)
    if not c or c.teacher_id!=u.id: fail(404,'담당 학급을 찾을 수 없습니다.')
    return c
@router.delete('/teacher/classes/{cid}',status_code=204)
def delete_class(cid:int,u=Depends(require('teacher')),db=Depends(get_db)):
    c=owned(db,cid,u)
    db.execute(update(Classroom).where(Classroom.id==cid).values(name=Classroom.name));db.expire_all();c=owned(db,cid,u)
    if db.scalar(select(Assignment.id).where(Assignment.classroom_id==cid).limit(1)) or db.scalar(select(BoardPost.id).where(BoardPost.classroom_id==cid).limit(1)) or db.scalar(select(RemediationPlan.id).where(RemediationPlan.classroom_id==cid).limit(1)):
        fail(409,'과제 또는 게시글 기록이 있는 학급은 삭제할 수 없습니다. 기록을 정리하거나 보관하세요.')
    db.execute(delete(Enrollment).where(Enrollment.classroom_id==cid));db.delete(c);db.commit();return Response(status_code=204)
@router.delete('/admin/questions/{qid}',status_code=204)
def delete_question(qid:int,u=Depends(require('admin')),db=Depends(get_db)):
    db.execute(update(Question).where(Question.id==qid).values(active=Question.active))
    q=db.get(Question,qid)
    if not q: fail(404,'문항이 없습니다.')
    versions=list(db.scalars(select(QuestionVersion).where(QuestionVersion.question_id==qid)));ids=[v.id for v in versions]
    if db.scalar(select(AssignmentItem.id).where(AssignmentItem.question_version_id.in_(ids)).limit(1)) or db.scalar(select(PracticeAttempt.id).where(PracticeAttempt.question_version_id.in_(ids)).limit(1)):
        fail(409,'과제·복습에서 사용한 문항은 삭제할 수 없습니다. 비활성화하세요.')
    # Plans can hold reserved question version IDs in JSON, not a foreign key.
    for plan in db.scalars(select(RemediationPlan)):
        if any(v in ids for v in collect_version_ids(plan.snapshot)): fail(409,'학습 계획에서 참조한 문항은 삭제할 수 없습니다.')
    for v in versions:
        if v.seed_key and not db.get(RetiredSeed,v.seed_key): db.add(RetiredSeed(key=v.seed_key))
    db.flush();db.execute(delete(QuestionVersion).where(QuestionVersion.question_id==qid));db.delete(q);db.commit();return Response(status_code=204)
def collect_version_ids(value):
    if isinstance(value,dict):
        for k,v in value.items():
            if k.endswith('version_id') and isinstance(v,int): yield v
            elif k.endswith('version_ids') and isinstance(v,list): yield from (i for i in v if isinstance(i,int))
            else: yield from collect_version_ids(v)
    elif isinstance(value,list):
        for v in value: yield from collect_version_ids(v)

def member(db,cid,u,write=False):
    c=db.get(Classroom,cid)
    if not c or not ((u.role=='teacher' and c.teacher_id==u.id) or (u.role=='student' and db.get(Enrollment,(cid,u.id)))): fail(404,'학급에 접근할 수 없습니다.')
    if write and c.archived: fail(409,'보관된 학급은 읽기 전용입니다.')
    return c
@router.get('/board/classes')
def board_classes(u=Depends(require('teacher','student')),db=Depends(get_db)):
    query=select(Classroom).where(Classroom.teacher_id==u.id) if u.role=='teacher' else select(Classroom).join(Enrollment).where(Enrollment.student_id==u.id)
    return [dict(id=c.id,name=c.name,grade=c.grade,archived=c.archived) for c in db.scalars(query)]
class PostInput(BaseModel):
    title:str=Field(min_length=1,max_length=150)
    body:str=Field(min_length=1,max_length=10000)
    notice:bool=False
class CommentInput(BaseModel):
    body:str=Field(min_length=1,max_length=2000)
def post_json(db,p,u,detail=False):
    author=db.get(User,p.author_id)
    d=dict(id=p.id,title=p.title,body=p.body,notice=p.notice,author=author.name,role=author.role,created_at=p.created_at,can_delete=u.id==p.author_id or u.role=='teacher',can_edit=u.id==p.author_id)
    if detail: d['comments']=[dict(id=c.id,body=c.body,author=db.get(User,c.author_id).name,created_at=c.created_at,can_delete=u.id==c.author_id or u.role=='teacher') for c in db.scalars(select(BoardComment).where(BoardComment.post_id==p.id).order_by(BoardComment.id))]
    return d
@router.get('/board/classes/{cid}/posts')
def posts(cid:int,u=Depends(require('teacher','student')),db=Depends(get_db)):
    member(db,cid,u);return [post_json(db,p,u) for p in db.scalars(select(BoardPost).where(BoardPost.classroom_id==cid).order_by(BoardPost.notice.desc(),BoardPost.id.desc()))]
@router.post('/board/classes/{cid}/posts',status_code=201)
def create_post(cid:int,b:PostInput,u=Depends(require('teacher','student')),db=Depends(get_db)):
    member(db,cid,u,True)
    if b.notice and u.role!='teacher': fail(403,'공지사항은 담당 교사만 작성할 수 있습니다.')
    if not b.title.strip() or not b.body.strip(): fail(422,'제목과 내용을 입력하세요.')
    p=BoardPost(classroom_id=cid,author_id=u.id,title=b.title.strip(),body=b.body.strip(),notice=b.notice);db.add(p);db.commit();return post_json(db,p,u)
def get_post(db,pid,u,write=False):
    p=db.get(BoardPost,pid)
    if not p: fail(404,'게시글이 없습니다.')
    member(db,p.classroom_id,u,write);return p
@router.get('/board/posts/{pid}')
def detail(pid:int,u=Depends(require('teacher','student')),db=Depends(get_db)):
    return post_json(db,get_post(db,pid,u),u,True)
@router.put('/board/posts/{pid}')
def edit_post(pid:int,b:PostInput,u=Depends(require('teacher','student')),db=Depends(get_db)):
    p=get_post(db,pid,u,True)
    if p.author_id!=u.id or (b.notice and u.role!='teacher'): fail(403,'수정 권한이 없습니다.')
    if not b.title.strip() or not b.body.strip(): fail(422,'제목과 내용을 입력하세요.')
    p.title=b.title.strip();p.body=b.body.strip();p.notice=b.notice;db.commit();return post_json(db,p,u,True)
@router.delete('/board/posts/{pid}',status_code=204)
def remove_post(pid:int,u=Depends(require('teacher','student')),db=Depends(get_db)):
    p=get_post(db,pid,u,True)
    if p.author_id!=u.id and u.role!='teacher': fail(403,'삭제 권한이 없습니다.')
    db.execute(delete(BoardComment).where(BoardComment.post_id==pid));db.delete(p);db.commit();return Response(status_code=204)
@router.post('/board/posts/{pid}/comments',status_code=201)
def comment(pid:int,b:CommentInput,u=Depends(require('teacher','student')),db=Depends(get_db)):
    p=get_post(db,pid,u,True)
    if not b.body.strip(): fail(422,'댓글을 입력하세요.')
    db.add(BoardComment(post_id=pid,author_id=u.id,body=b.body.strip()));db.commit();return post_json(db,p,u,True)
@router.delete('/board/posts/{pid}/comments/{comment_id}',status_code=204)
def remove_comment(pid:int,comment_id:int,u=Depends(require('teacher','student')),db=Depends(get_db)):
    get_post(db,pid,u,True);c=db.get(BoardComment,comment_id)
    if not c or c.post_id!=pid: fail(404,'댓글이 없습니다.')
    if c.author_id!=u.id and u.role!='teacher': fail(403,'삭제 권한이 없습니다.')
    db.delete(c);db.commit();return Response(status_code=204)

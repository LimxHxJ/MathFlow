from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fractions import Fraction
from typing import Literal
from fastapi import FastAPI, Depends, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, func, update, delete, or_
from sqlalchemy.orm import Session as DBSession
from .db import Base, engine, SessionLocal, get_db, POSTGRES
from .models import *
from .security import current_user, require, verify_password, issue, bearer, digest, hash_password
from .seed import seed
from .migrate import migrate
from .cms_seed import seed_cms
import csv, io, json, re, os
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

def validate_hosted_config():
    if os.getenv('VERCEL')=='1':
        if not POSTGRES or os.getenv('MATHFLOW_HOSTED_DEMO')!='1':
            raise RuntimeError('Vercel requires PostgreSQL and hosted demo mode.')
        secret=os.getenv('MATHFLOW_DEMO_PASSWORD','')
        if not 16 <= len(secret) <= 128 or secret=='mathflow-demo':
            raise RuntimeError('Hosted demo requires a private 16–128 character password.')

validate_hosted_config()

@asynccontextmanager
async def lifespan(app):
    hosted=os.getenv('MATHFLOW_HOSTED_DEMO')=='1'
    secret=os.getenv('MATHFLOW_DEMO_PASSWORD','')
    if hosted and (len(secret)<16 or len(secret)>128 or secret=='mathflow-demo'):
        raise RuntimeError('Hosted demo requires MATHFLOW_DEMO_PASSWORD (16–128 characters).')
    if POSTGRES:
        # Hosted schema and sample data are initialized separately, never on request startup.
        yield
        return
    Base.metadata.create_all(engine)
    migrate(engine)
    with SessionLocal() as db:
        seed(db)
        seed_cms(db)
        from .highschool_seed import seed_highschool
        seed_highschool(db)
        if hosted:
            # Only explicitly designated synthetic demo deployments use this policy.
            names=['teacher','admin',*[f'student{i}' for i in range(1,6)]]
            users=list(db.scalars(select(User).where(User.username.in_(names))))
            if any(not verify_password(secret,u.password_hash) for u in users):
                hashed=hash_password(secret)
                for u in users: u.password_hash=hashed
                db.execute(delete(Session).where(Session.user_id.in_([u.id for u in users])))
                db.commit()
    migrate(engine)
    yield

app = FastAPI(title='MathFlow API', version='1.0.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in os.getenv('MATHFLOW_CORS_ORIGINS','http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173').split(',') if x.strip()],allow_methods=['*'],allow_headers=['*'])
from fastapi import APIRouter
r=APIRouter(prefix='/api/v1')

def fail(code, message): raise HTTPException(code,message)
def user_json(u): return {'id':u.id,'username':u.username,'name':u.name,'role':u.role}
def class_json(c): return {'id':c.id,'name':c.name,'grade':c.grade,'archived':c.archived}
def own_class(db,id,u):
    c=db.get(Classroom,id)
    if not c or c.teacher_id!=u.id: fail(404,'학급을 찾을 수 없습니다.')
    return c

def own_assignment(db,id,u):
    a=db.get(Assignment,id)
    if not a: fail(404,'과제를 찾을 수 없습니다.')
    own_class(db,a.classroom_id,u)
    return a

def items(db,id): return db.execute(select(AssignmentItem,QuestionVersion).join(QuestionVersion,AssignmentItem.question_version_id==QuestionVersion.id).where(AssignmentItem.assignment_id==id).order_by(AssignmentItem.position)).all()
def assignment_json(a): return {'id':a.id,'classroom_id':a.classroom_id,'title':a.title,'status':a.status,'due_at':a.due_at,'created_at':a.created_at}
def rec_json(rec,a): return {**assignment_json(a),'assignment_id':a.id,'recipient_id':rec.id,'revision':rec.revision,'status':rec.status,'score':rec.score,'submitted_at':rec.submitted_at,'closed': bool(a.due_at and a.due_at<=now()) or a.status=='archived'}
def question_json(v, include_answer=True):
    result={'id':v.question_id,'version_id':v.id,'version':v.version,'concept_id':v.concept_id,'kind':v.kind,'prompt':v.prompt,'options':v.options,'difficulty':v.difficulty,'source':v.source}
    if include_answer: result.update(answer=v.answer,explanation=v.explanation,intent=v.intent,expected_seconds=v.expected_seconds,review_status=v.review_status,review_note=v.review_note,reviewed_at=v.reviewed_at)
    return result

def latest(db,id): return db.scalar(select(QuestionVersion).where(QuestionVersion.question_id==id).order_by(QuestionVersion.version.desc()).limit(1))
def recipient(db,id,u):
    rec=db.scalar(select(Recipient).where(Recipient.assignment_id==id,Recipient.student_id==u.id))
    if not rec: fail(404,'배정된 과제를 찾을 수 없습니다.')
    return rec,db.get(Assignment,id)
def editable(rec,a):
    if rec.status=='submitted': fail(409,'이미 제출한 과제입니다.')
    if a.status!='published' or (a.due_at and a.due_at<=now()): fail(409,'과제가 마감되었습니다.')
def numeric_value(value):
    value=value.strip()
    if len(value)>100 or not re.fullmatch(r'[+-]?(?:[0-9]+/[0-9]+|(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?)',value):
        raise ValueError('Invalid numeric answer')
    if 'e' in value.lower() and abs(int(value.lower().split('e')[1]))>100:
        raise ValueError('Exponent too large')
    return Fraction(value)

def answer_correct(v,response):
    if not response.strip(): return False
    if v.kind=='numeric':
        try: return numeric_value(response)==numeric_value(v.answer)
        except (ValueError,ZeroDivisionError): return False
    return response.strip()==v.answer

def analytics(db, student_ids):
    rows=db.execute(select(Recipient.student_id,QuestionVersion.concept_id,QuestionVersion.question_id,Answer.is_correct,Recipient.submitted_at,Recipient.id).join(Answer,Answer.recipient_id==Recipient.id).join(AssignmentItem,AssignmentItem.id==Answer.item_id).join(QuestionVersion,QuestionVersion.id==AssignmentItem.question_version_id).where(Recipient.student_id.in_(student_ids),Recipient.status=='submitted').order_by(Recipient.submitted_at.desc(),Recipient.id.desc())).all()
    seen=set(); by={}; by_student={}
    for sid,cid,qid,correct,*_ in rows:
        if (sid,qid) in seen: continue
        seen.add((sid,qid)); by.setdefault(cid,[0,0]); by[cid][0]+=int(bool(correct)); by[cid][1]+=1
        by_student.setdefault(sid,[0,0]); by_student[sid][0]+=int(bool(correct)); by_student[sid][1]+=1
    concepts=[]
    for c in db.scalars(select(Concept).order_by(Concept.id)):
        correct,total=by.get(c.id,[0,0]); acc=round(100*correct/total,1) if total else None
        state='데이터 부족' if total<3 else '취약' if acc<40 else '복습 필요' if acc<60 else '보통' if acc<80 else '양호'
        concepts.append({'id':c.id,'name':c.name,'unit':c.unit,'correct':correct,'total':total,'accuracy':acc,'state':state})
    return concepts,by_student

class Login(BaseModel):
    username: str=Field(max_length=80)
    password: str=Field(max_length=128)
class ClassInput(BaseModel):
    name: str=Field(min_length=1,max_length=100)
    grade: str=Field(default='고등학교 1학년',min_length=1,max_length=30)
class EnrollmentInput(BaseModel): student_id: int
class Option(BaseModel):
    id: str=Field(min_length=1,max_length=20)
    text: str=Field(min_length=1,max_length=500)
class QuestionInput(BaseModel):
    concept_id: int
    kind: Literal['choice','numeric','boolean']
    prompt: str=Field(min_length=1,max_length=4000)
    options: list[Option]=Field(default_factory=list,max_length=10)
    answer: str=Field(min_length=1,max_length=100)
    explanation: str=Field(min_length=1,max_length=4000)
    difficulty: int=Field(ge=1,le=5)
    source: str=Field(default='자체 제작',max_length=200)
    intent: str=Field(default='',max_length=1000)
    expected_seconds: int=Field(default=60,ge=1,le=3600)
class AssignmentInput(BaseModel):
    classroom_id: int
    title: str=Field(min_length=1,max_length=150)
    question_ids: list[int]=Field(min_length=1,max_length=100)
    due_at: datetime | None=None
class DueInput(BaseModel):
    due_at: datetime
class PublishInput(BaseModel): student_ids: list[int] | None=None
class AnswerInput(BaseModel):
    item_id: int
    response: str=Field(default='',max_length=100)
    elapsed_seconds: int=Field(default=0,ge=0,le=86400)
    bookmarked: bool | None=None
class DraftInput(BaseModel):
    answers: list[AnswerInput]=Field(max_length=100)
    revision: int | None = Field(default=None,ge=0)

@r.get('/health')
def health():
    if POSTGRES:
        from sqlalchemy.exc import SQLAlchemyError
        try:
            with SessionLocal() as db:
                if not db.scalar(select(User.id).limit(1)): fail(503,'Database initialization required.')
        except SQLAlchemyError: fail(503,'Database unavailable or not initialized.')
    return {'status':'ok','version':'1.0.0','showcase':os.getenv('MATHFLOW_SHOWCASE')=='1'}
@r.post('/auth/login')
def login(body:Login,db:DBSession=Depends(get_db)):
    u=db.scalar(select(User).where(User.username==body.username))
    if not u or not verify_password(body.password,u.password_hash): fail(401,'계정 또는 비밀번호가 올바르지 않습니다.')
    return {'access_token':issue(db,u),'token_type':'bearer','user':user_json(u)}
@r.get('/auth/me')
def me(u=Depends(current_user)): return user_json(u)
@r.post('/auth/logout',status_code=204)
def logout(u=Depends(current_user),cred=Depends(bearer),db:DBSession=Depends(get_db)):
    db.execute(delete(Session).where(Session.token_hash==digest(cred.credentials))); db.commit(); return Response(status_code=204)
@r.get('/concepts')
def concepts(u=Depends(current_user),db:DBSession=Depends(get_db)):
    rows=list(db.scalars(select(Concept).order_by(Concept.id)))
    prerequisites={}
    for cid,pid in db.execute(select(Prerequisite.concept_id,Prerequisite.prerequisite_id).order_by(Prerequisite.concept_id,Prerequisite.prerequisite_id)):
        prerequisites.setdefault(cid,[]).append(pid)
    return [{'id':c.id,'code':c.code,'name':c.name,'unit':c.unit,'course':c.course,'grade':c.grade,'school_level':c.school_level,'subunit':c.subunit,'prerequisites':prerequisites.get(c.id,[])} for c in rows]
@r.get('/teacher/classes')
def classes(u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    return [{**class_json(c),'student_count':db.scalar(select(func.count()).select_from(Enrollment).where(Enrollment.classroom_id==c.id))} for c in db.scalars(select(Classroom).where(Classroom.teacher_id==u.id))]
@r.post('/teacher/classes',status_code=201)
def create_class(body:ClassInput,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    if not body.name.strip() or not body.grade.strip(): fail(422,'학급명과 학년을 입력하세요.')
    c=Classroom(teacher_id=u.id,name=body.name.strip(),grade=body.grade.strip()); db.add(c); db.commit(); return class_json(c)
@r.get('/teacher/classes/{cid}/students')
def class_students(cid:int,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    own_class(db,cid,u)
    return [user_json(s) for s in db.scalars(select(User).join(Enrollment,Enrollment.student_id==User.id).where(Enrollment.classroom_id==cid))]
@r.get('/teacher/demo-students')
def demo_students(response:Response,username:str="",u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    response.headers['Cache-Control']='no-store'
    # Search persisted accounts, never sessions or online presence.
    # Local/invited synthetic demo: list all persisted student accounts. No session join.
    stmt=select(User).where(User.role=='student')
    if username.strip(): stmt=stmt.where(User.username==username.strip().lower())
    return [user_json(s) for s in db.scalars(stmt.order_by(User.id))]
@r.post('/teacher/classes/{cid}/students',status_code=201)
def enroll(cid:int,body:EnrollmentInput,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    c=own_class(db,cid,u)
    if c.archived: fail(409,'보관된 학급입니다.')
    s=db.get(User,body.student_id)
    if not s or s.role!='student': fail(422,'학생 계정만 등록 가능합니다.')
    if db.get(Enrollment,(cid,s.id)): fail(409,'이미 등록된 학생입니다.')
    db.add(Enrollment(classroom_id=cid,student_id=s.id)); db.commit(); return user_json(s)
@r.get('/questions')
def questions(concept_id:int|None=None,difficulty:int|None=None,u=Depends(require('teacher','admin')),db:DBSession=Depends(get_db)):
    # Select latest version before applying review and content filters.
    newest=select(QuestionVersion.question_id,func.max(QuestionVersion.version).label('version')).group_by(QuestionVersion.question_id).subquery()
    stmt=(select(Question,QuestionVersion)
          .join(newest,newest.c.question_id==Question.id)
          .join(QuestionVersion,(QuestionVersion.question_id==newest.c.question_id)&(QuestionVersion.version==newest.c.version))
          .order_by(Question.id))
    if u.role!='admin': stmt=stmt.where(Question.active.is_(True))
    if u.role=='teacher': stmt=stmt.where(QuestionVersion.review_status=='approved')
    if concept_id: stmt=stmt.where(QuestionVersion.concept_id==concept_id)
    if difficulty: stmt=stmt.where(QuestionVersion.difficulty==difficulty)
    return [{**question_json(v),'active':q.active} for q,v in db.execute(stmt)]

def validate_question(db,b):
    if not all(x.strip() for x in (b.prompt,b.answer,b.explanation,b.source)): fail(422,'문제, 정답, 해설, 출처를 입력하세요.')
    if not db.get(Concept,b.concept_id): fail(422,'유효하지 않은 개념입니다.')
    if b.kind=='choice' and (len(b.options)<2 or len({o.id for o in b.options})!=len(b.options) or b.answer not in {o.id for o in b.options}): fail(422,'선택지와 정답 ID를 확인하세요.')
    if b.kind=='numeric':
        try: numeric_value(b.answer)
        except (ValueError,ZeroDivisionError): fail(422,'정수, 소수 또는 분수 정답을 입력하세요.')
    if b.kind=='boolean' and b.answer not in ['true','false']: fail(422,'정답은 true 또는 false입니다.')
    if b.kind!='choice' and b.options: fail(422,'선택형 외에는 선택지를 입력하지 않습니다.')
@r.post('/admin/questions',status_code=201)
def create_question(body:QuestionInput,u=Depends(require('admin')),db:DBSession=Depends(get_db)):
    validate_question(db,body); q=Question(); db.add(q); db.flush(); v=QuestionVersion(question_id=q.id,version=1,review_status='draft',**body.model_dump()); db.add(v); db.commit(); return question_json(v)
@r.put('/admin/questions/{qid}')
def revise_question(qid:int,body:QuestionInput,u=Depends(require('admin')),db:DBSession=Depends(get_db)):
    q=db.get(Question,qid)
    if not q: fail(404,'문항이 없습니다.')
    validate_question(db,body); v=QuestionVersion(question_id=q.id,version=latest(db,q.id).version+1,review_status='draft',**body.model_dump()); db.add(v); db.commit(); return question_json(v)
@r.patch('/admin/questions/{qid}/deactivate')
def deactivate(qid:int,u=Depends(require('admin')),db:DBSession=Depends(get_db)):
    q=db.get(Question,qid)
    if not q: fail(404,'문항이 없습니다.')
    q.active=False; db.commit(); return {'id':qid,'active':False}
@r.get('/teacher/assignments')
def teacher_assignments(u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    return [assignment_json(a) for a in db.scalars(select(Assignment).join(Classroom,Classroom.id==Assignment.classroom_id).where(Classroom.teacher_id==u.id).order_by(Assignment.id.desc()))]
@r.post('/teacher/assignments',status_code=201)
def create_assignment(body:AssignmentInput,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    c=own_class(db,body.classroom_id,u)
    if c.archived: fail(409,'보관된 학급입니다.')
    if not body.title.strip() or len(set(body.question_ids))!=len(body.question_ids): fail(422,'과제명 및 문항 중복을 확인하세요.')
    due=None
    if body.due_at:
        if body.due_at.tzinfo is None: fail(422,'마감일에 시간대가 필요합니다.')
        due=body.due_at.astimezone(timezone.utc).isoformat(timespec='seconds')
        if due<=now(): fail(422,'마감일은 미래여야 합니다.')
    versions=[]
    for qid in body.question_ids:
        q=db.get(Question,qid)
        if not q or not q.active or latest(db,qid).review_status!='approved': fail(422,'승인된 활성 문항만 선택하세요.')
        versions.append(latest(db,qid))
    a=Assignment(classroom_id=c.id,title=body.title.strip(),due_at=due); db.add(a); db.flush()
    db.add_all([AssignmentItem(assignment_id=a.id,question_version_id=v.id,position=i) for i,v in enumerate(versions,1)]); db.commit(); return assignment_json(a)
@r.post('/teacher/assignments/{aid}/publish')
def publish(aid:int,body:PublishInput,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    a=own_assignment(db,aid,u)
    if own_class(db,a.classroom_id,u).archived: fail(409,'보관된 학급입니다.')
    if a.status!='draft' or (a.due_at and a.due_at<=now()): fail(409,'배부 가능한 과제가 아닙니다.')
    if any(not db.get(Question,v.question_id).active or v.review_status!='approved' or latest(db,v.question_id).id!=v.id for _,v in items(db,aid)): fail(409,'문항이 변경되었거나 비활성 상태입니다. 초안을 수정하여 최신 승인 문항으로 갱신하세요.')
    enrolled=set(db.scalars(select(Enrollment.student_id).where(Enrollment.classroom_id==a.classroom_id)))
    target=enrolled if body.student_ids is None else set(body.student_ids)
    if not target or not target<=enrolled: fail(422,'학급 소속 학생을 선택하세요.')
    if db.execute(update(Assignment).where(Assignment.id==aid,Assignment.status=='draft').values(status='published',published_at=now())).rowcount!=1: fail(409,'이미 배부되었습니다.')
    db.add_all([Recipient(assignment_id=aid,student_id=s) for s in sorted(target)]); db.commit(); return assignment_json(db.get(Assignment,aid))
@r.get('/teacher/assignments/{aid}')
def teacher_detail(aid:int,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    a=own_assignment(db,aid,u)
    recs=db.execute(select(Recipient,User).join(User,User.id==Recipient.student_id).where(Recipient.assignment_id==aid)).all()
    return {**assignment_json(a),'items':[{'item_id':i.id,**question_json(v)} for i,v in items(db,aid)],'recipients':[{**rec_json(rec,a),'student_id':s.id,'name':s.name} for rec,s in recs]}
@r.get('/student/assignments')
def student_assignments(u=Depends(require('student')),db:DBSession=Depends(get_db)):
    return [rec_json(rec,a) for rec,a in db.execute(select(Recipient,Assignment).join(Assignment,Assignment.id==Recipient.assignment_id).where(Recipient.student_id==u.id).order_by(Assignment.id.desc()))]
@r.get('/student/assignments/{aid}')
def student_detail(aid:int,u=Depends(require('student')),db:DBSession=Depends(get_db)):
    rec,a=recipient(db,aid,u); saved={x.item_id:x for x in db.scalars(select(Answer).where(Answer.recipient_id==rec.id))}
    completed=rec.status=='submitted'; result=[]
    for i,v in items(db,aid):
        ans=saved.get(i.id); row={'item_id':i.id,**question_json(v,completed),'response':ans.response if ans else '', 'elapsed_seconds':ans.elapsed_seconds if ans else 0, 'bookmarked':ans.bookmarked if ans else False}
        if completed: row['is_correct']=ans.is_correct if ans else False; row['answer_id']=ans.id if ans else None
        result.append(row)
    return {**rec_json(rec,a),'items':result}

def persist_answers(db,rec,a,body,complete=False):
    editable(rec,a); versions={i.id:v for i,v in items(db,a.id)}; incoming={x.item_id:x for x in body.answers}
    if len(incoming)!=len(body.answers) or not set(incoming)<=versions.keys(): fail(422,'유효하지 않은 문항 ID입니다.')
    for item_id,x in incoming.items():
        v=versions[item_id]
        if x.response and v.kind=='choice' and x.response not in {o['id'] for o in v.options}: fail(422,'유효하지 않은 선택지입니다.')
        if x.response and v.kind=='boolean' and x.response not in ['true','false']: fail(422,'유효하지 않은 OX 답안입니다.')
    # Claim row in same transaction; SQLite serializes writes. Conditional update prevents double submission.
    status='submitted' if complete else 'in_progress'
    claim=update(Recipient).where(Recipient.id==rec.id,Recipient.status!='submitted',Recipient.assignment_id.in_(select(Assignment.id).where(Assignment.id==a.id,Assignment.status=='published',((Assignment.due_at==None)|(Assignment.due_at>now())))))
    if body.revision is not None: claim=claim.where(Recipient.revision==body.revision)
    if db.execute(claim.values(status=status,revision=Recipient.revision+1)).rowcount!=1: fail(409,'다른 탭에서 저장했거나 과제 상태가 변경되었습니다. 현재 답안을 별도로 보존한 후 새로고침하세요.')
    db.refresh(rec)
    saved={x.item_id:x for x in db.scalars(select(Answer).where(Answer.recipient_id==rec.id))}
    for item_id,v in versions.items():
        x=incoming.get(item_id); ans=saved.get(item_id)
        if not x and not complete: continue
        if not ans: ans=Answer(recipient_id=rec.id,item_id=item_id,response='',elapsed_seconds=0); db.add(ans)
        if x:
            ans.response=x.response; ans.elapsed_seconds=x.elapsed_seconds
            if x.bookmarked is not None: ans.bookmarked=x.bookmarked
        if complete: ans.is_correct=answer_correct(v,ans.response)
        saved[item_id]=ans
    if complete:
        rec.score=sum(bool(ans.is_correct) for ans in saved.values()); rec.submitted_at=now()
    db.commit()
    return {'status':status,'score':rec.score,'total':len(versions),'revision':rec.revision}
@r.put('/student/assignments/{aid}/draft')
def save_draft(aid:int,body:DraftInput,u=Depends(require('student')),db:DBSession=Depends(get_db)):
    rec,a=recipient(db,aid,u); return persist_answers(db,rec,a,body)
@r.post('/student/assignments/{aid}/submit')
def submit(aid:int,body:DraftInput,u=Depends(require('student')),db:DBSession=Depends(get_db)):
    rec,a=recipient(db,aid,u); return persist_answers(db,rec,a,body,True)
@r.get('/teacher/classes/{cid}/analytics')
def teacher_analytics(cid:int,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    own_class(db,cid,u); students=list(db.scalars(select(User).join(Enrollment,Enrollment.student_id==User.id).where(Enrollment.classroom_id==cid)))
    # restrict analysis to this classroom, even when a student is enrolled elsewhere
    rows=db.execute(select(Recipient.student_id,QuestionVersion.concept_id,QuestionVersion.question_id,Answer.is_correct,Recipient.submitted_at,Recipient.id).join(Assignment,Assignment.id==Recipient.assignment_id).join(Answer,Answer.recipient_id==Recipient.id).join(AssignmentItem,AssignmentItem.id==Answer.item_id).join(QuestionVersion,QuestionVersion.id==AssignmentItem.question_version_id).where(Assignment.classroom_id==cid,Recipient.student_id.in_([s.id for s in students]),Recipient.status=='submitted').order_by(Recipient.submitted_at.desc(),Recipient.id.desc())).all()
    by={}; per={}; seen=set()
    for sid,cid2,qid,correct,*_ in rows:
        if (sid,qid) in seen: continue
        seen.add((sid,qid)); by.setdefault(cid2,[0,0]); by[cid2][0]+=int(bool(correct)); by[cid2][1]+=1; per.setdefault(sid,[0,0]); per[sid][0]+=int(bool(correct)); per[sid][1]+=1
    concepts_out=[]
    for c in db.scalars(select(Concept).order_by(Concept.id)):
        n,t=by.get(c.id,[0,0]); concepts_out.append({'id':c.id,'name':c.name,'correct':n,'total':t,'accuracy':round(100*n/t,1) if t else None})
    allrec=db.execute(select(Recipient).join(Assignment,Assignment.id==Recipient.assignment_id).where(Assignment.classroom_id==cid)).scalars().all()
    n=sum(x[0] for x in per.values()); t=sum(x[1] for x in per.values()); submitted=sum(x.status=='submitted' for x in allrec)
    return {'student_count':len(students),'assigned_count':len(allrec),'submitted_count':submitted,'submission_rate':round(100*submitted/len(allrec),1) if allrec else None,'accuracy':round(100*n/t,1) if t else None,'concepts':concepts_out,'students':[{'id':s.id,'name':s.name,'correct':per.get(s.id,[0,0])[0],'total':per.get(s.id,[0,0])[1],'accuracy':round(100*per[s.id][0]/per[s.id][1],1) if s.id in per else None} for s in students]}
@r.get('/student/analytics')
def student_analytics(u=Depends(require('student')),db:DBSession=Depends(get_db)):
    concepts,by_student=analytics(db,[u.id]); n,t=by_student.get(u.id,[0,0]); return {'correct':n,'total':t,'accuracy':round(100*n/t,1) if t else None,'concepts':concepts}
# v0.2 operational controls; no schema migration needed.
@r.put('/teacher/classes/{cid}')
def update_class(cid:int,body:ClassInput,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    c=own_class(db,cid,u)
    if c.archived: fail(409,'학급을 복원한 후 수정하세요.')
    if not body.name.strip() or not body.grade.strip(): fail(422,'학급명과 학년을 입력하세요.')
    c.name=body.name.strip(); c.grade=body.grade.strip(); db.commit(); return class_json(c)

@r.patch('/teacher/classes/{cid}/archive')
def archive_class(cid:int,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    c=own_class(db,cid,u)
    if db.scalar(select(Assignment.id).where(Assignment.classroom_id==cid,Assignment.status=='draft').limit(1)):
        fail(409,'작성 중인 과제를 삭제하거나 배부 후 종료하세요.')
    if db.scalar(select(Recipient.id).join(Assignment,Assignment.id==Recipient.assignment_id).where(Assignment.classroom_id==cid,Assignment.status=='published',Recipient.status!='submitted',((Assignment.due_at==None)|(Assignment.due_at>now()))).limit(1)):
        fail(409,'진행 중인 미제출 과제가 있습니다. 먼저 과제를 종료하세요.')
    c.archived=True; db.commit(); return class_json(c)

@r.patch('/teacher/classes/{cid}/restore')
def restore_class(cid:int,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    c=own_class(db,cid,u); c.archived=False; db.commit(); return class_json(c)

@r.delete('/teacher/classes/{cid}/students/{sid}',status_code=204)
def unenroll(cid:int,sid:int,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    c=own_class(db,cid,u)
    if c.archived: fail(409,'보관된 학급입니다.')
    e=db.get(Enrollment,(cid,sid))
    if not e: fail(404,'등록된 학생이 아닙니다.')
    if db.scalar(select(Recipient.id).join(Assignment,Assignment.id==Recipient.assignment_id).where(Assignment.classroom_id==cid,Recipient.student_id==sid).limit(1)):
        fail(409,'과제 배정 이력이 있는 학생은 학습 기록 보존을 위해 등록 해제할 수 없습니다.')
    db.delete(e); db.commit(); return Response(status_code=204)

@r.put('/teacher/assignments/{aid}')
def update_assignment(aid:int,body:AssignmentInput,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    a=own_assignment(db,aid,u)
    if a.status!='draft': fail(409,'배부 이후에는 문항과 과제명을 변경할 수 없습니다.')
    if own_class(db,a.classroom_id,u).archived or own_class(db,body.classroom_id,u).archived: fail(409,'보관된 학급입니다.')
    if not body.title.strip() or len(set(body.question_ids))!=len(body.question_ids): fail(422,'과제명 및 문항 중복을 확인하세요.')
    due=None
    if body.due_at:
        if body.due_at.tzinfo is None: fail(422,'마감일에 시간대가 필요합니다.')
        due=body.due_at.astimezone(timezone.utc).isoformat(timespec='seconds')
        if due<=now(): fail(422,'마감일은 미래여야 합니다.')
    versions=[]
    for qid in body.question_ids:
        q=db.get(Question,qid)
        if not q or not q.active or latest(db,qid).review_status!='approved': fail(422,'승인된 활성 문항만 선택하세요.')
        versions.append(latest(db,qid))
    if db.execute(update(Assignment).where(Assignment.id==aid,Assignment.status=='draft').values(classroom_id=body.classroom_id,title=body.title.strip(),due_at=due)).rowcount!=1: fail(409,'이미 배부된 과제입니다.')
    db.execute(delete(AssignmentItem).where(AssignmentItem.assignment_id==aid))
    db.add_all([AssignmentItem(assignment_id=aid,question_version_id=v.id,position=i) for i,v in enumerate(versions,1)])
    db.commit(); return assignment_json(db.get(Assignment,aid))

@r.delete('/teacher/assignments/{aid}',status_code=204)
def delete_assignment(aid:int,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    a=own_assignment(db,aid,u)
    db.execute(update(Assignment).where(Assignment.id==aid).values(title=Assignment.title));db.expire_all()
    a=own_assignment(db,aid,u)
    recs=list(db.scalars(select(Recipient).where(Recipient.assignment_id==aid)))
    ids=[r.id for r in recs]
    if any(r.status!='assigned' for r in recs) or db.scalar(select(Answer.id).where(Answer.recipient_id.in_(ids)).limit(1)):
        fail(409,'풀이 또는 제출 기록이 있는 과제는 삭제할 수 없습니다. 종료 및 보관하세요.')
    if db.scalar(select(RemediationPlan.id).where(or_(RemediationPlan.baseline_recipient_id.in_(ids),RemediationPlan.practice_assignment_id==aid,RemediationPlan.reassessment_assignment_id==aid)).limit(1)):
        fail(409,'맞춤형 학습 계획에 연결된 과제는 삭제할 수 없습니다.')
    db.execute(delete(Recipient).where(Recipient.assignment_id==aid))
    db.execute(delete(AssignmentItem).where(AssignmentItem.assignment_id==aid))
    db.delete(a);db.commit();return Response(status_code=204)

@r.patch('/teacher/assignments/{aid}/due')
def extend_due(aid:int,body:DueInput,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    a=own_assignment(db,aid,u)
    if a.status!='published' or own_class(db,a.classroom_id,u).archived: fail(409,'활성 학급의 배부된 과제만 연장할 수 있습니다.')
    if body.due_at.tzinfo is None: fail(422,'마감일에 시간대가 필요합니다.')
    due=body.due_at.astimezone(timezone.utc).isoformat(timespec='seconds')
    if not a.due_at or due<=a.due_at or due<=now(): fail(422,'기존 마감일보다 늦은 미래 시각을 입력하세요. 마감 없는 과제는 연장할 수 없습니다.')
    if db.execute(update(Assignment).where(Assignment.id==aid,Assignment.status=='published',Assignment.due_at<due).values(due_at=due)).rowcount!=1: fail(409,'과제 상태가 변경되었습니다.')
    db.commit(); return assignment_json(db.get(Assignment,aid))

@r.patch('/teacher/assignments/{aid}/archive')
def archive_assignment(aid:int,u=Depends(require('teacher')),db:DBSession=Depends(get_db)):
    a=own_assignment(db,aid,u)
    if a.status!='published': fail(409,'배부된 과제만 종료할 수 있습니다.')
    if db.execute(update(Assignment).where(Assignment.id==aid,Assignment.status=='published').values(status='archived')).rowcount!=1: fail(409,'과제 상태가 변경되었습니다.')
    db.commit(); return assignment_json(db.get(Assignment,aid))

class ReviewInput(BaseModel):
    action: Literal['submit','approve','reject']
    note: str=Field(default='',max_length=1000)
    version: int=Field(ge=1)

class ConceptInput(BaseModel):
    code: str=Field(min_length=1,max_length=30,pattern=r'^[A-Za-z0-9_-]+$')
    name: str=Field(min_length=1,max_length=100)
    school_level: str=Field(min_length=1,max_length=30)
    grade: str=Field(min_length=1,max_length=30)
    course: str=Field(min_length=1,max_length=80)
    unit: str=Field(min_length=1,max_length=100)
    subunit: str=Field(min_length=1,max_length=100)

@r.post('/admin/concepts',status_code=201)
def add_concept(body:ConceptInput,u=Depends(require('admin')),db:DBSession=Depends(get_db)):
    values={k:v.strip() for k,v in body.model_dump().items()}
    if not all(values.values()): fail(422,'모든 분류 항목을 입력하세요.')
    if db.scalar(select(Concept.id).where(Concept.code==values['code'])): fail(409,'이미 사용 중인 개념 코드입니다.')
    c=Concept(**values); db.add(c); db.commit(); return {'id':c.id,**values}

@r.put('/admin/concepts/{cid}')
def edit_concept(cid:int,body:ConceptInput,u=Depends(require('admin')),db:DBSession=Depends(get_db)):
    c=db.get(Concept,cid)
    if not c: fail(404,'개념이 없습니다.')
    values={k:v.strip() for k,v in body.model_dump().items()}
    if not all(values.values()): fail(422,'모든 분류 항목을 입력하세요.')
    if c.code!=values['code']: fail(422,'개념 코드는 변경할 수 없습니다.')
    # Preserve historical concept classification; a new concept may be created instead.
    if db.scalar(select(QuestionVersion.id).where(QuestionVersion.concept_id==cid).limit(1)): fail(409,'문항에 연결된 개념은 변경할 수 없습니다. 새 개념을 등록하세요.')
    for k,v in values.items(): setattr(c,k,v)
    db.commit(); return {'id':c.id,**values}

@r.get('/admin/questions/{qid}/versions')
def question_history(qid:int,u=Depends(require('admin')),db:DBSession=Depends(get_db)):
    if not db.get(Question,qid): fail(404,'문항이 없습니다.')
    return [question_json(v) for v in db.scalars(select(QuestionVersion).where(QuestionVersion.question_id==qid).order_by(QuestionVersion.version.desc()))]

@r.patch('/admin/questions/{qid}/review')
def review_question(qid:int,body:ReviewInput,u=Depends(require('admin')),db:DBSession=Depends(get_db)):
    v=latest(db,qid)
    if not v: fail(404,'문항이 없습니다.')
    if v.version!=body.version: fail(409,'최신 버전을 다시 조회하세요.')
    allowed={'submit':('draft','pending'),'approve':('pending','approved'),'reject':('pending','rejected')}
    old,new=allowed[body.action]
    if v.review_status!=old: fail(409,'현재 검수 상태에서 수행할 수 없는 작업입니다.')
    if body.action=='reject' and not body.note.strip(): fail(422,'반려 사유를 입력하세요.')
    if db.execute(update(QuestionVersion).where(QuestionVersion.id==v.id,QuestionVersion.review_status==old).values(review_status=new,review_note=body.note.strip(),reviewed_at=now() if body.action!='submit' else None)).rowcount!=1: fail(409,'검수 상태가 변경되었습니다.')
    db.commit(); db.refresh(v); return question_json(v)

@r.patch('/admin/questions/{qid}/activate')
def activate(qid:int,u=Depends(require('admin')),db:DBSession=Depends(get_db)):
    q=db.get(Question,qid)
    if not q: fail(404,'문항이 없습니다.')
    if latest(db,qid).review_status!='approved': fail(409,'승인된 문항만 활성화할 수 있습니다.')
    q.active=True; db.commit(); return {'id':qid,'active':True}

class CSVInput(BaseModel):
    content: str=Field(min_length=1,max_length=500000)
    commit: bool=False

CSV_FIELDS=['concept_code','kind','prompt','options','answer','explanation','difficulty','source','intent','expected_seconds']
@r.post('/admin/questions/import-csv')
def import_csv(body:CSVInput,u=Depends(require('admin')),db:DBSession=Depends(get_db)):
    errors=[]; valid=[]; count=0
    known={c.code:c.id for c in db.scalars(select(Concept))}
    seen=set(db.execute(select(QuestionVersion.concept_id,QuestionVersion.prompt)).all())
    try:
        reader=csv.DictReader(io.StringIO(body.content.lstrip('\ufeff'),newline=''),strict=True)
        if not reader.fieldnames or len(reader.fieldnames)!=len(CSV_FIELDS) or set(reader.fieldnames)!=set(CSV_FIELDS): fail(422,'CSV 헤더가 템플릿과 일치해야 합니다.')
        for row in reader:
            count+=1
            if count>500: fail(422,'한 번에 최대 500문항까지 등록할 수 있습니다.')
            line=reader.line_num
            try:
                if None in row or any(v is None for v in row.values()): raise ValueError('열 개수가 맞지 않습니다.')
                code=row['concept_code'].strip()
                if code not in known: raise ValueError('알 수 없는 개념 코드입니다.')
                options=json.loads(row['options'] or '[]')
                b=QuestionInput(concept_id=known[code],kind=row['kind'].strip(),prompt=row['prompt'].strip(),options=options,answer=row['answer'].strip(),explanation=row['explanation'].strip(),difficulty=int(row['difficulty']),source=row['source'].strip() or '자체 제작',intent=row['intent'].strip(),expected_seconds=int(row['expected_seconds'] or '60'))
                validate_question(db,b)
                key=(b.concept_id,b.prompt)
                if key in seen: raise ValueError('이미 존재하거나 파일 내 중복된 문항입니다.')
                seen.add(key); valid.append(b)
            except (ValueError,TypeError,ValidationError,HTTPException) as e:
                errors.append({'row':line,'message':str(e.detail if isinstance(e,HTTPException) else e)[:400]})
    except csv.Error as e: fail(422,f'CSV 형식 오류: {e}')
    if not count: fail(422,'등록할 문항이 없습니다.')
    if body.commit and not errors:
        for b in valid:
            q=Question(active=True); db.add(q); db.flush()
            db.add(QuestionVersion(question_id=q.id,version=1,review_status='draft',**b.model_dump()))
        db.commit()
    return {'total':count,'valid':len(valid),'errors':errors,'inserted':len(valid) if body.commit and not errors else 0}

@r.get('/admin/question-analytics')
def question_analytics(u=Depends(require('admin')),db:DBSession=Depends(get_db)):
    # Aggregate only completed submissions, per exact version. No personal data returned.
    results=[]
    stats={vid:(n,correct,seconds) for vid,n,correct,seconds in db.execute(select(AssignmentItem.question_version_id,func.count(Answer.id),func.sum(Answer.is_correct.cast(Integer)),func.avg(Answer.elapsed_seconds)).join(Answer,Answer.item_id==AssignmentItem.id).join(Recipient,Recipient.id==Answer.recipient_id).where(Recipient.status=='submitted').group_by(AssignmentItem.question_version_id))}
    usage=dict(db.execute(select(AssignmentItem.question_version_id,func.count(AssignmentItem.id)).join(Assignment,Assignment.id==AssignmentItem.assignment_id).where(Assignment.status.in_(['published','archived'])).group_by(AssignmentItem.question_version_id)).all())
    for v in db.scalars(select(QuestionVersion).order_by(QuestionVersion.question_id,QuestionVersion.version.desc())):
        n,c,sec=stats.get(v.id,(0,0,None)); results.append({'id':v.question_id,'version_id':v.id,'version':v.version,'prompt':v.prompt,'concept_id':v.concept_id,'difficulty':v.difficulty,'review_status':v.review_status,'assignment_count':usage.get(v.id,0),'attempts':n,'correct':int(c or 0),'accuracy':round(100*c/n,1) if n else None,'avg_seconds':round(sec,1) if sec is not None else None})
    return results


# v0.4 — formative practice is deliberately separate from graded assignment records.
class PracticeCreate(BaseModel):
    source_answer_id: int
    mode: Literal['retry','similar']
class PracticeResponse(BaseModel):
    response: str=Field(default='',max_length=100)
    elapsed_seconds: int=Field(default=0,ge=0,le=86400)

def wrong_answer(db, aid, u):
    row=db.execute(select(Answer,Recipient,Assignment,QuestionVersion).join(Recipient,Recipient.id==Answer.recipient_id).join(Assignment,Assignment.id==Recipient.assignment_id).join(AssignmentItem,AssignmentItem.id==Answer.item_id).join(QuestionVersion,QuestionVersion.id==AssignmentItem.question_version_id).where(Answer.id==aid,Recipient.student_id==u.id,Recipient.status=='submitted',Answer.is_correct==False)).first()
    if not row: fail(404,'오답 기록을 찾을 수 없습니다.')
    return row

def practice_json(db,p):
    v=db.get(QuestionVersion,p.question_version_id)
    completed=p.status=='submitted'
    return {'id':p.id,'source_answer_id':p.source_answer_id,'mode':p.mode,'status':p.status,'question':question_json(v,completed),'response':p.response,'elapsed_seconds':p.elapsed_seconds,'is_correct':p.is_correct if completed else None,'created_at':p.created_at,'submitted_at':p.submitted_at}

def own_practice(db,pid,u):
    p=db.get(PracticeAttempt,pid)
    if not p or p.student_id!=u.id: fail(404,'복습 기록을 찾을 수 없습니다.')
    return p

@r.get('/student/review')
def review_list(u=Depends(require('student')),db:DBSession=Depends(get_db)):
    rows=db.execute(select(Answer,Recipient,Assignment,QuestionVersion,Concept).join(Recipient,Recipient.id==Answer.recipient_id).join(Assignment,Assignment.id==Recipient.assignment_id).join(AssignmentItem,AssignmentItem.id==Answer.item_id).join(QuestionVersion,QuestionVersion.id==AssignmentItem.question_version_id).join(Concept,Concept.id==QuestionVersion.concept_id).where(Recipient.student_id==u.id,Recipient.status=='submitted',Answer.is_correct==False).order_by(Recipient.submitted_at.desc(),Answer.id.desc())).all()
    history={}
    for p in db.scalars(select(PracticeAttempt).where(PracticeAttempt.student_id==u.id).order_by(PracticeAttempt.id.desc())):
        history.setdefault(p.source_answer_id,[]).append(p)
    out=[]
    for ans,rec,a,v,c in rows:
        attempts=history.get(ans.id,[]); latest_retry=next((p for p in attempts if p.mode=='retry' and p.status=='submitted'),None)
        out.append({'answer_id':ans.id,'assignment_id':a.id,'assignment_title':a.title,'submitted_at':rec.submitted_at,'concept_name':c.name,'question':question_json(v),'response':ans.response,'elapsed_seconds':ans.elapsed_seconds,'reviewed':bool(latest_retry and latest_retry.is_correct),'practice_count':sum(p.status=='submitted' for p in attempts),'pending':[{'id':p.id,'mode':p.mode} for p in attempts if p.status=='in_progress']})
    return out

@r.post('/student/practice',status_code=201)
def start_practice(body:PracticeCreate,u=Depends(require('student')),db:DBSession=Depends(get_db)):
    ans,rec,a,v=wrong_answer(db,body.source_answer_id,u)
    pending=db.scalar(select(PracticeAttempt).where(PracticeAttempt.student_id==u.id,PracticeAttempt.source_answer_id==ans.id,PracticeAttempt.mode==body.mode,PracticeAttempt.status=='in_progress').order_by(PracticeAttempt.id.desc()).limit(1))
    if pending: return practice_json(db,pending)
    chosen=v
    if body.mode=='similar':
        used=set(db.scalars(select(QuestionVersion.question_id).join(PracticeAttempt,PracticeAttempt.question_version_id==QuestionVersion.id).where(PracticeAttempt.student_id==u.id,PracticeAttempt.source_answer_id==ans.id)))
        candidates=[]
        for q in db.scalars(select(Question).where(Question.active==True,Question.id!=v.question_id)):
            w=latest(db,q.id)
            if w and w.review_status=='approved' and w.concept_id==v.concept_id: candidates.append(w)
        if not candidates: fail(409,'같은 개념의 승인된 유사 문항이 없습니다.')
        chosen=min(candidates,key=lambda w:(w.question_id in used,abs(w.difficulty-v.difficulty),w.question_id))
    p=PracticeAttempt(student_id=u.id,source_answer_id=ans.id,question_version_id=chosen.id,mode=body.mode)
    db.add(p); db.commit(); return practice_json(db,p)

@r.get('/student/practice/{pid}')
def get_practice(pid:int,u=Depends(require('student')),db:DBSession=Depends(get_db)):
    return practice_json(db,own_practice(db,pid,u))

@r.post('/student/practice/{pid}/submit')
def submit_practice(pid:int,body:PracticeResponse,u=Depends(require('student')),db:DBSession=Depends(get_db)):
    p=own_practice(db,pid,u); v=db.get(QuestionVersion,p.question_version_id)
    if p.status=='submitted': fail(409,'이미 완료한 복습입니다.')
    response=body.response.strip()
    if not response: fail(422,'답안을 입력하세요.')
    if v.kind=='choice' and response not in {o['id'] for o in v.options}: fail(422,'유효하지 않은 선택지입니다.')
    if v.kind=='boolean' and response not in ['true','false']: fail(422,'유효하지 않은 OX 답안입니다.')
    if db.execute(update(PracticeAttempt).where(PracticeAttempt.id==pid,PracticeAttempt.status=='in_progress').values(status='submitted',response=response,elapsed_seconds=body.elapsed_seconds,is_correct=answer_correct(v,response),submitted_at=now())).rowcount!=1: fail(409,'이미 완료한 복습입니다.')
    db.commit(); db.refresh(p); return practice_json(db,p)

@r.get('/student/history')
def learning_history(u=Depends(require('student')),db:DBSession=Depends(get_db)):
    rows=[]
    for rec,a in db.execute(select(Recipient,Assignment).join(Assignment,Assignment.id==Recipient.assignment_id).where(Recipient.student_id==u.id,Recipient.status=='submitted')):
        records=list(db.scalars(select(Answer).where(Answer.recipient_id==rec.id)))
        total=len(items(db,a.id)); score=rec.score or 0
        rows.append({'id':rec.id,'assignment_id':a.id,'type':'assignment','title':a.title,'submitted_at':rec.submitted_at,'correct':score,'total':total,'accuracy':round(100*score/total,1) if total else None,'elapsed_seconds':sum(x.elapsed_seconds for x in records)})
    for p in db.scalars(select(PracticeAttempt).where(PracticeAttempt.student_id==u.id,PracticeAttempt.status=='submitted')):
        v=db.get(QuestionVersion,p.question_version_id); c=db.get(Concept,v.concept_id)
        rows.append({'id':p.id,'type':p.mode,'title':c.name+' · '+('오답 다시 풀기' if p.mode=='retry' else '유사 문제 복습'),'submitted_at':p.submitted_at,'correct':int(bool(p.is_correct)),'total':1,'accuracy':100 if p.is_correct else 0,'elapsed_seconds':p.elapsed_seconds})
    return sorted(rows,key=lambda x:(x['submitted_at'] or '',x['id']),reverse=True)


app.include_router(r)
from .learning_analytics import router as analytics_router
app.include_router(analytics_router)

from .knowledge_map import router as knowledge_router
app.include_router(knowledge_router)
from .adaptive_learning import router as adaptive_router
app.include_router(adaptive_router)
from .community import router as community_router
app.include_router(community_router)

if os.getenv('MATHFLOW_SERVE_UI')=='1':
    dist=Path(__file__).resolve().parents[2]/'frontend'/'dist'
    if not (dist/'index.html').is_file():
        raise RuntimeError('Run npm install and npm run build in frontend first.')
    app.mount('/',StaticFiles(directory=dist,html=True),name='frontend')

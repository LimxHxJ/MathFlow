"""Teacher-approved remediation and matched, separate reassessment.
No generated answers, external AI API, or inferred mastery claims.
"""
from collections import Counter
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update, func
from sqlalchemy.orm import Session
from .db import get_db
from .models import (Classroom, Enrollment, User, Assignment, AssignmentItem, Recipient, Answer,
                     Question, QuestionVersion, PracticeAttempt, Concept, RemediationPlan, now)
from .security import require
from .knowledge_map import payload
from .learning_analytics import report, ratio

router=APIRouter(prefix='/api/v1')
NOTE='같은 개념·설정 난이도의 서로 다른 문항 비교이며 동등화 검증은 하지 않았습니다. 점수 차이는 교육 효과나 숙련도의 인과적 증거가 아닙니다.'

class PlanInput(BaseModel):
    baseline_assignment_id:int
    concept_id:int
class CreatePlan(PlanInput):
    practice_version_ids:list[int]=Field(min_length=1,max_length=30)
    reassessment_version_ids:list[int]=Field(min_length=1,max_length=5)
    due_at:datetime|None=None
class ReleaseInput(BaseModel):
    due_at:datetime|None=None


def fail(status,message): raise HTTPException(status,message)
def scope(db,cid,sid,u,active=False):
    c=db.get(Classroom,cid)
    if not c or c.teacher_id!=u.id or not db.get(Enrollment,(cid,sid)):
        fail(404,'담당 학급의 학생을 찾을 수 없습니다.')
    if active and c.archived: fail(409,'보관된 학급입니다.')
    return c

def due(value):
    if value is None: return None
    if value.tzinfo is None: fail(422,'마감일에 시간대가 필요합니다.')
    stamp=value.astimezone(timezone.utc).isoformat(timespec='seconds')
    if stamp<=now(): fail(422,'마감일은 미래여야 합니다.')
    return stamp

def latest_bank(db):
    sub=select(QuestionVersion.question_id,func.max(QuestionVersion.version).label('ver')).group_by(QuestionVersion.question_id).subquery()
    return list(db.scalars(select(QuestionVersion).join(sub,(sub.c.question_id==QuestionVersion.question_id)&(sub.c.ver==QuestionVersion.version)).join(Question,Question.id==QuestionVersion.question_id).where(Question.active==True,QuestionVersion.review_status=='approved').order_by(QuestionVersion.id)))

def exposed(db,sid):
    # Even allocated but unsubmitted items can already have been seen.
    ids=set(db.scalars(select(QuestionVersion.question_id).join(AssignmentItem,AssignmentItem.question_version_id==QuestionVersion.id).join(Recipient,Recipient.assignment_id==AssignmentItem.assignment_id).where(Recipient.student_id==sid)))
    ids.update(db.scalars(select(QuestionVersion.question_id).join(PracticeAttempt,PracticeAttempt.question_version_id==QuestionVersion.id).where(PracticeAttempt.student_id==sid)))
    return ids

def assessment_rows(db,rid):
    return list(db.execute(select(Answer,AssignmentItem,QuestionVersion).join(AssignmentItem,AssignmentItem.id==Answer.item_id).join(QuestionVersion,QuestionVersion.id==AssignmentItem.question_version_id).where(Answer.recipient_id==rid).order_by(AssignmentItem.position)))

def q_json(v,names,reason=''):
    return dict(id=v.question_id,version_id=v.id,version=v.version,concept_id=v.concept_id,concept=names[v.concept_id],difficulty=v.difficulty,kind=v.kind,prompt=v.prompt,options=v.options,answer=v.answer,explanation=v.explanation,reason=reason)

def build_preview(db,cid,sid,body):
    rec=db.scalar(select(Recipient).join(Assignment,Assignment.id==Recipient.assignment_id).where(Recipient.student_id==sid,Recipient.assignment_id==body.baseline_assignment_id,Recipient.status=='submitted',Assignment.classroom_id==cid))
    if not rec: fail(422,'담당 학생이 제출한 사전 평가를 선택하세요.')
    base=[(a,i,v) for a,i,v in assessment_rows(db,rec.id) if v.concept_id==body.concept_id]
    if not base: fail(422,'사전 평가에 해당 목표 개념의 문항이 없습니다.')
    map_data=payload(db,report(db,classroom_id=cid,student_id=sid)['concepts'])
    names={n['id']:n['name'] for n in map_data['nodes']}; nodes={n['id']:n for n in map_data['nodes']}
    target=nodes[body.concept_id]; diag=next((d for d in map_data['diagnoses'] if d['concept_id']==body.concept_id),None)
    steps=diag['steps'] if diag else [dict(concept_id=target['id'],name=target['name'],state=target['state'],total=target['total'],correct=target['correct'],accuracy=target['accuracy'],action='응용 학습',reason='현재 기준에서 취약 후보가 아니지만 교사가 학습 목표로 선택했습니다.')]
    bank=latest_bank(db); seen=exposed(db,sid); reserved=set(); pairs=[]; post=[]
    # Matching does not consult baseline correctness when choosing pairs.
    for a,i,v in base:
        matches=[q for q in bank if q.concept_id==v.concept_id and q.difficulty==v.difficulty and q.question_id not in seen|reserved]
        if not matches: continue
        q=min(matches,key=lambda q:(q.kind!=v.kind,q.id))
        reserved.add(q.question_id); post.append(q_json(q,names,'사전 평가와 동일 개념·설정 난이도, 미노출 문항'))
        pairs.append(dict(answer_id=a.id,baseline_question_id=v.question_id,baseline_version_id=v.id,baseline_kind=v.kind,difficulty=v.difficulty,correct=bool(a.is_correct),post_version_id=q.id,post_kind=q.kind))
        if len(pairs)>=5: break
    # Practice candidates include known questions as fallback, but never reserved post.
    candidates=[]; chosen=[]; warnings=[]
    for step in steps:
        s=nodes[step['concept_id']]; acc=s['accuracy']; level=2 if s['total']<3 else 1 if acc<40 else 2 if acc<60 else 3 if acc<80 else 4
        eligible=[q for q in bank if q.concept_id==s['id'] and q.question_id not in reserved]
        eligible.sort(key=lambda q:(q.question_id in seen,abs(q.difficulty-level),q.id))
        if not eligible: warnings.append(f"{s['name']}: 보충 문항 없음")
        for q in eligible:
            reason=f"{s['state']} · {s['correct']}/{s['total']} 정답 · 권장 난이도 {level} · {'기존 문항 복습' if q.question_id in seen else '미노출 문항 우선'}"
            candidates.append(q_json(q,names,reason))
        chosen.extend(q.id for q in eligible[:min(2,len(eligible))])
    chosen=chosen[:30]
    if not pairs: warnings.append('미노출 동일 난이도 재평가 문항이 없습니다. 문항은행에 추가하거나 다른 사전 평가를 선택하세요.')
    elif len(pairs)<3: warnings.append('비교 문항이 3개 미만입니다. 점수 변화 해석에 주의하세요.')
    if len(pairs)<len(base): warnings.append(f'목표 개념 사전 평가 {len(base)}문항 중 {len(pairs)}문항만 매칭했습니다. 비교에는 매칭된 문항만 사용합니다.')
    if any(p['baseline_kind']!=p['post_kind'] for p in pairs): warnings.append('일부 재평가 문항 유형이 사전 평가와 다릅니다.')
    return rec,dict(baseline_assignment_id=rec.assignment_id,concept_id=body.concept_id,concept=target['name'],steps=steps,candidates=candidates,recommended_version_ids=chosen,post=post,pairs=pairs,baseline_total=len(base),warnings=warnings,note=NOTE)

def make_assignment(db,cid,sid,title,versions,deadline):
    a=Assignment(classroom_id=cid,title=title[:150],due_at=deadline,status='published',published_at=now());db.add(a);db.flush()
    db.add_all([AssignmentItem(assignment_id=a.id,question_version_id=vid,position=i) for i,vid in enumerate(versions,1)])
    db.add(Recipient(assignment_id=a.id,student_id=sid)); db.flush();return a.id

def status_of(db,aid,sid):
    if aid is None:return None
    a=db.get(Assignment,aid); r=db.scalar(select(Recipient).where(Recipient.assignment_id==aid,Recipient.student_id==sid))
    return dict(id=aid,title=a.title,status=r.status,score=r.score,closed=a.status=='archived' or bool(a.due_at and a.due_at<=now()),due_at=a.due_at,submitted_at=r.submitted_at,recipient_id=r.id)

def plan_json(db,p,teacher=False):
    snap=p.snapshot; practice=status_of(db,p.practice_assignment_id,p.student_id); post=status_of(db,p.reassessment_assignment_id,p.student_id)
    state='취소' if p.cancelled else '재평가 완료' if post and post['status']=='submitted' else '재평가 종료' if post and post['closed'] else '재평가 대기' if post else '재평가 배부 가능' if practice['status']=='submitted' else '보충학습 종료' if practice['closed'] else '보충학습 진행'
    pairs=snap['pairs']; n=len(pairs); before=sum(x['correct'] for x in pairs); after=None
    if post and post['status']=='submitted':
        results={v.id:bool(a.is_correct) for a,_,v in assessment_rows(db,post['recipient_id'])}
        if all(x['post_version_id'] in results for x in pairs): after=sum(results[x['post_version_id']] for x in pairs)
    out=dict(id=p.id,student_id=p.student_id,concept_id=p.concept_id,concept=snap['concept'],baseline_assignment_id=snap['baseline_assignment_id'],practice=practice,reassessment=post,status=state,steps=snap['steps'],warnings=snap['warnings'],created_at=p.created_at,comparison=dict(total=n,before_correct=before,before_accuracy=ratio(before,n),after_correct=after,after_accuracy=ratio(after,n) if after is not None else None,delta=round(100*(after-before)/n,1) if after is not None and n else None,difficulty_counts=dict(Counter(x['difficulty'] for x in pairs)),baseline_total=snap['baseline_total'],note=NOTE))
    if teacher:out.update(pairs=pairs,post=snap['post'],selected_practice=snap['selected_practice'],student_name=db.get(User,p.student_id).name)
    return out

def teacher_plan(db,pid,u):
    p=db.get(RemediationPlan,pid)
    if not p:fail(404,'학습 계획을 찾을 수 없습니다.')
    scope(db,p.classroom_id,p.student_id,u)
    return p

@router.get('/teacher/classes/{cid}/students/{sid}/remediation-baselines')
def baselines(cid:int,sid:int,u=Depends(require('teacher')),db:Session=Depends(get_db)):
    scope(db,cid,sid,u)
    result=[]
    for r,a in db.execute(select(Recipient,Assignment).join(Assignment,Assignment.id==Recipient.assignment_id).where(Recipient.student_id==sid,Recipient.status=='submitted',Assignment.classroom_id==cid).order_by(Recipient.submitted_at.desc(),Recipient.id.desc())):
        counts=Counter(v.concept_id for _,_,v in assessment_rows(db,r.id));result.append(dict(id=a.id,title=a.title,submitted_at=r.submitted_at,concepts=[dict(id=i,name=db.get(Concept,i).name,total=n) for i,n in counts.items()]))
    return result

@router.post('/teacher/classes/{cid}/students/{sid}/remediation-preview')
def preview(cid:int,sid:int,body:PlanInput,u=Depends(require('teacher')),db:Session=Depends(get_db)):
    scope(db,cid,sid,u,True);return build_preview(db,cid,sid,body)[1]

@router.post('/teacher/classes/{cid}/students/{sid}/remediation-plans',status_code=201)
def create(cid:int,sid:int,body:CreatePlan,u=Depends(require('teacher')),db:Session=Depends(get_db)):
    scope(db,cid,sid,u,True)
    # Serialize against another teacher approval, assignment and bank writes (SQLite).
    db.execute(update(Classroom).where(Classroom.id==cid).values(name=Classroom.name));db.expire_all();scope(db,cid,sid,u,True)
    rec,snap=build_preview(db,cid,sid,body)
    if db.scalar(select(RemediationPlan.id).where(RemediationPlan.baseline_recipient_id==rec.id,RemediationPlan.concept_id==body.concept_id,RemediationPlan.cancelled==False)):
        fail(409,'이미 이 사전 평가와 개념에 대한 계획이 있습니다.')
    candidates={q['version_id']:q for q in snap['candidates']};ids=body.practice_version_ids
    if len(ids)!=len(set(ids)) or not set(ids)<=set(candidates):fail(422,'현재 추천 후보 내에서 중복 없이 보충 문항을 선택하세요.')
    if [q['version_id'] for q in snap['post']]!=body.reassessment_version_ids:fail(409,'재평가 문항 후보가 변경되었습니다. 다시 미리보기를 확인하세요.')
    # Keep chosen practice in topological step order, regardless of UI selection order.
    order={s['concept_id']:i for i,s in enumerate(snap['steps'])}; ids=sorted(ids,key=lambda i:order[candidates[i]['concept_id']])
    aid=make_assignment(db,cid,sid,f"[보충학습] {snap['concept']}",ids,due(body.due_at))
    snap['selected_practice']=[candidates[i] for i in ids];snap.pop('candidates');snap.pop('recommended_version_ids')
    p=RemediationPlan(classroom_id=cid,student_id=sid,concept_id=body.concept_id,baseline_recipient_id=rec.id,practice_assignment_id=aid,snapshot=snap);db.add(p);db.commit();return plan_json(db,p,True)

@router.get('/teacher/classes/{cid}/students/{sid}/remediation-plans')
def teacher_list(cid:int,sid:int,u=Depends(require('teacher')),db:Session=Depends(get_db)):
    scope(db,cid,sid,u);return [plan_json(db,p,True) for p in db.scalars(select(RemediationPlan).where(RemediationPlan.classroom_id==cid,RemediationPlan.student_id==sid).order_by(RemediationPlan.id.desc()))]

@router.post('/teacher/remediation-plans/{pid}/release')
def release(pid:int,body:ReleaseInput,u=Depends(require('teacher')),db:Session=Depends(get_db)):
    p=teacher_plan(db,pid,u);db.execute(update(RemediationPlan).where(RemediationPlan.id==pid).values(cancelled=RemediationPlan.cancelled));db.expire_all();p=teacher_plan(db,pid,u);scope(db,p.classroom_id,p.student_id,u,True)
    if p.cancelled or p.reassessment_assignment_id or status_of(db,p.practice_assignment_id,p.student_id)['status']!='submitted':fail(409,'보충학습 제출 후 한 번만 재평가를 배부할 수 있습니다.')
    bank={v.id:v for v in latest_bank(db)}; seen=exposed(db,p.student_id); vids=[q['version_id'] for q in p.snapshot['post']]
    if any(v not in bank or bank[v].question_id in seen for v in vids):fail(409,'예약 재평가 문항이 변경되었거나 다른 학습에서 노출되었습니다. 기존 계획을 취소하고 새 계획을 구성하세요.')
    p.reassessment_assignment_id=make_assignment(db,p.classroom_id,p.student_id,f"[재평가] {p.snapshot['concept']}",vids,due(body.due_at));db.commit();return plan_json(db,p,True)

@router.post('/teacher/remediation-plans/{pid}/cancel')
def cancel(pid:int,u=Depends(require('teacher')),db:Session=Depends(get_db)):
    p=teacher_plan(db,pid,u);db.execute(update(RemediationPlan).where(RemediationPlan.id==pid).values(cancelled=RemediationPlan.cancelled));db.expire_all();p=teacher_plan(db,pid,u)
    if p.cancelled or (p.reassessment_assignment_id and status_of(db,p.reassessment_assignment_id,p.student_id)['status']=='submitted'):fail(409,'이미 종료된 계획입니다.')
    p.cancelled=True
    for aid in (p.practice_assignment_id,p.reassessment_assignment_id):
        if aid and status_of(db,aid,p.student_id)['status']!='submitted':db.get(Assignment,aid).status='archived'
    db.commit();return plan_json(db,p,True)

@router.get('/student/remediation-plans')
def student_plans(u=Depends(require('student')),db:Session=Depends(get_db)):
    return [plan_json(db,p) for p in db.scalars(select(RemediationPlan).where(RemediationPlan.student_id==u.id).order_by(RemediationPlan.id.desc()))]

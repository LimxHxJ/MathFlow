"""Read-only analytics. Assessment and practice are deliberately separate.
Dates are Korea Standard Time (UTC+09:00), inclusive. No third-party API.
"""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from .models import (User, Classroom, Enrollment, Assignment, AssignmentItem,
                     Recipient, Answer, PracticeAttempt, Concept, QuestionVersion)
from .security import require

router = APIRouter(prefix='/api/v1')
KST = timezone(timedelta(hours=9))

def day(value):
    if not value: return None
    stamp = datetime.fromisoformat(value)
    return stamp.astimezone(KST).date().isoformat()

def bounds(start, end):
    if start and end and start > end:
        raise HTTPException(422, '시작일은 종료일보다 늦을 수 없습니다.')
    def within(value):
        d=day(value)
        return bool(d and (not start or d >= start.isoformat()) and (not end or d <= end.isoformat()))
    return within

def ratio(n, d): return round(100*n/d, 1) if d else None

def stats(rows):
    n=len(rows); correct=sum(bool(r['correct']) for r in rows)
    timed=[r['seconds'] for r in rows if r['seconds']>0]
    return {'total':n,'correct':correct,'accuracy':ratio(correct,n),
            'timed_count':len(timed),'avg_seconds':round(sum(timed)/len(timed),1) if timed else None,
            'elapsed_seconds':sum(timed),'blank_count':sum(not r['response'].strip() for r in rows)}

def state(s):
    if s['total']<3: return '데이터 부족'
    a=s['accuracy']
    return '취약' if a<40 else '복습 필요' if a<60 else '보통' if a<80 else '양호'

def grouped(rows, key):
    result=defaultdict(list)
    for row in rows: result[key(row)].append(row)
    return result

def latest_rows(rows):
    # Deduplicate per student and logical question within the selected period.
    result={}
    for row in sorted(rows,key=lambda r:(r['submitted_at'],r['recipient_id'],r['answer_id'])):
        result[(row['student_id'],row['question_id'])]=row
    return list(result.values())

def report(db, start=None, end=None, classroom_id=None, student_id=None, aggregate_only=False):
    within=bounds(start,end)
    rec_query=select(Recipient, Assignment).join(Assignment, Assignment.id==Recipient.assignment_id)
    if classroom_id is not None: rec_query=rec_query.where(Assignment.classroom_id==classroom_id)
    if student_id is not None: rec_query=rec_query.where(Recipient.student_id==student_id)
    recs=list(db.execute(rec_query))
    cohort=[(r,a) for r,a in recs if within(a.published_at)]
    rec_ids={r.id for r,a in recs if r.status=='submitted' and within(r.submitted_at)}
    rows=[]; versions={}
    if rec_ids:
        q=select(Answer,Recipient,AssignmentItem,QuestionVersion).join(Recipient,Recipient.id==Answer.recipient_id).join(AssignmentItem,AssignmentItem.id==Answer.item_id).join(QuestionVersion,QuestionVersion.id==AssignmentItem.question_version_id).where(Recipient.id.in_(rec_ids))
        for ans,rec,item,v in db.execute(q):
            versions[v.id]=v
            rows.append(dict(answer_id=ans.id,recipient_id=rec.id,student_id=rec.student_id,assignment_id=rec.assignment_id,question_id=v.question_id,version_id=v.id,concept_id=v.concept_id,difficulty=v.difficulty,correct=bool(ans.is_correct),response=ans.response or '',seconds=ans.elapsed_seconds,submitted_at=rec.submitted_at))
    # Scope teacher practice through its original assessment, not student membership alone.
    pq=select(PracticeAttempt,QuestionVersion).join(QuestionVersion,QuestionVersion.id==PracticeAttempt.question_version_id).join(Answer,Answer.id==PracticeAttempt.source_answer_id).join(Recipient,Recipient.id==Answer.recipient_id).join(Assignment,Assignment.id==Recipient.assignment_id).where(PracticeAttempt.status=='submitted',PracticeAttempt.student_id==Recipient.student_id)
    if classroom_id is not None: pq=pq.where(Assignment.classroom_id==classroom_id)
    if student_id is not None: pq=pq.where(PracticeAttempt.student_id==student_id)
    practice=[]
    for p,v in db.execute(pq):
        if within(p.submitted_at): practice.append(dict(student_id=p.student_id,concept_id=v.concept_id,correct=bool(p.is_correct),response=p.response or '',seconds=p.elapsed_seconds,mode=p.mode,submitted_at=p.submitted_at))
    concepts=list(db.scalars(select(Concept).order_by(Concept.id)))
    if classroom_id is not None:
        sq=select(User).join(Enrollment,Enrollment.student_id==User.id).where(Enrollment.classroom_id==classroom_id)
    else: sq=select(User).where(User.role=='student')
    if student_id is not None: sq=sq.where(User.id==student_id)
    students=list(db.scalars(sq.order_by(User.id))) if not aggregate_only else []
    observed=latest_rows(rows); by_c=grouped(observed,lambda r:r['concept_id']); all_c=grouped(rows,lambda r:r['concept_id']); by_s=grouped(observed,lambda r:r['student_id']); by_ps=grouped(practice,lambda r:r['student_id']); by_cohort=defaultdict(list)
    for r,a in cohort: by_cohort[r.student_id].append(r)
    def participation(rr):
        n=len(rr); submitted=sum(r.status=='submitted' for r in rr)
        return {'assigned':n,'submitted':submitted,'submission_rate':ratio(submitted,n),'in_progress':sum(r.status=='in_progress' for r in rr),'not_started':sum(r.status=='assigned' for r in rr)}
    def concept_summary(c, data, events):
        s=stats(data); t=stats(events)
        return {'id':c.id,'name':c.name,'unit':c.unit,**s,'state':state(s),'event_total':t['total'],'event_avg_seconds':t['avg_seconds'],'event_timed_count':t['timed_count']}
    cs=[concept_summary(c,by_c[c.id],all_c[c.id]) for c in concepts]
    summaries=[]; support=[]
    events_by_s=grouped(rows,lambda r:r['student_id'])
    for s in students:
        bc=grouped(by_s[s.id],lambda r:r['concept_id']); ec=grouped(events_by_s[s.id],lambda r:r['concept_id'])
        cells=[concept_summary(c,bc[c.id],ec[c.id]) for c in concepts]
        summaries.append({'id':s.id,'name':s.name,**stats(by_s[s.id]),**participation(by_cohort[s.id]),'practice':stats(by_ps[s.id]),'concepts':cells})
        for cell in cells:
            if cell['state'] in ('취약','복습 필요'):
                support.append({'student_id':s.id,'student_name':s.name,'concept_id':cell['id'],'concept_name':cell['name'],'accuracy':cell['accuracy'],'total':cell['total'],'state':cell['state'],'reason':f"최근 고유 평가 {cell['total']}문항 중 {cell['correct']}문항 정답. 관련 개념 추가 확인 및 보충 문제 검토 권장."})
    support.sort(key=lambda x:(x['accuracy'], -x['total'],x['student_id'],x['concept_id']))
    rd=grouped(rows,lambda r:day(r['submitted_at'])); pd=grouped(practice,lambda r:day(r['submitted_at']))
    trend=[{'date':d,'assessment':stats(rd[d]),'practice':stats(pd[d])} for d in sorted(set(rd)|set(pd))]
    assignments=[]; by_a=grouped(rows,lambda r:r['assignment_id']); co_a=defaultdict(list)
    for r,a in cohort: co_a[a.id].append(r)
    a_lookup={a.id:a for r,a in recs}
    if not aggregate_only:
        for aid in sorted(set(by_a)|set(co_a),reverse=True):
            a=a_lookup[aid]; assignments.append({'id':aid,'title':a.title,'published_at':a.published_at,**stats(by_a[aid]),**participation(co_a[aid])})
    item_stats=[]
    if classroom_id is not None and student_id is None:
        for vid, rr in grouped(rows,lambda r:r['version_id']).items():
            v=versions[vid]; s=stats(rr); options=[]
            if v.kind=='choice': options=[{'id':o['id'],'text':o['text'],'correct':o['id']==v.answer,'count':sum(r['response']==o['id'] for r in rr)} for o in v.options]
            elif v.kind=='boolean': options=[{'id':o,'text':'O (참)' if o=='true' else 'X (거짓)','correct':o==v.answer,'count':sum(r['response']==o for r in rr)} for o in ('true','false')]
            item_stats.append({'id':v.question_id,'version_id':vid,'version':v.version,'concept_id':v.concept_id,'prompt':v.prompt,'kind':v.kind,'difficulty':v.difficulty,**s,'options':options})
        item_stats.sort(key=lambda x:(x['id'],x['version']))
    assessed_students=len({r['student_id'] for r in rows}); practice_students=len({r['student_id'] for r in practice})
    return {'period':{'start':start,'end':end,'timezone':'Asia/Seoul'},'assessment':stats(observed),'assessment_events':stats(rows),'practice':stats(practice),'participation':participation([r for r,a in cohort]),'activity':{'submitted_assessments':len(rec_ids),'assessed_students':assessed_students,'practice_students':practice_students,'practice_retry':sum(r['mode']=='retry' for r in practice),'practice_similar':sum(r['mode']=='similar' for r in practice)},'concepts':cs,'students':summaries,'support':support,'trend':trend,'assignments':assignments,'difficulty':[{'id':d,**stats([r for r in rows if r['difficulty']==d])} for d in range(1,6)],'items':item_stats}

@router.get('/teacher/classes/{cid}/learning-report')
def teacher_report(cid:int,start:date|None=None,end:date|None=None,student_id:int|None=None,u=Depends(require('teacher')),db:Session=Depends(get_db)):
    c=db.get(Classroom,cid)
    if not c or c.teacher_id!=u.id: raise HTTPException(404,'학급을 찾을 수 없습니다.')
    if student_id is not None and not db.get(Enrollment,(cid,student_id)): raise HTTPException(404,'학급 소속 학생을 찾을 수 없습니다.')
    return report(db,start,end,classroom_id=cid,student_id=student_id)

@router.get('/student/learning-report')
def student_report(start:date|None=None,end:date|None=None,u=Depends(require('student')),db:Session=Depends(get_db)):
    return report(db,start,end,student_id=u.id)

@router.get('/admin/learning-kpi')
def admin_report(start:date|None=None,end:date|None=None,u=Depends(require('admin')),db:Session=Depends(get_db)):
    return report(db,start,end,aggregate_only=True)

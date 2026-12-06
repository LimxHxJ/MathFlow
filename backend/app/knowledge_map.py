"""Prerequisite DAG and explainable, assessment-only learning paths."""
from collections import deque
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, delete, update
from sqlalchemy.orm import Session
from .db import get_db
from .models import Concept, Prerequisite, Classroom, Enrollment, MapLayout
from .security import require
from .learning_analytics import report

router=APIRouter(prefix='/api/v1')

class Links(BaseModel):
    prerequisite_ids: list[int] = Field(max_length=200)


def graph(db):
    concepts=list(db.scalars(select(Concept).order_by(Concept.id)))
    parents={c.id:[] for c in concepts}
    for edge in db.scalars(select(Prerequisite).order_by(Prerequisite.prerequisite_id)):
        parents[edge.concept_id].append(edge.prerequisite_id)
    return concepts,parents


def layers(parents):
    """Stable Kahn ordering, longest prerequisite depth; no recursive stack."""
    children={i:[] for i in parents}; indegree={i:len(p) for i,p in parents.items()}
    depth={i:0 for i in parents}
    for i,ps in parents.items():
        for p in ps: children[p].append(i)
    queue=deque(sorted(i for i,n in indegree.items() if not n)); order=[]
    while queue:
        p=queue.popleft(); order.append(p)
        for i in sorted(children[p]):
            depth[i]=max(depth[i],depth[p]+1); indegree[i]-=1
            if not indegree[i]: queue.append(i)
    if len(order)!=len(parents): raise HTTPException(422,'선수학습 관계에 순환이 발생합니다.')
    return order,depth


def ancestors(target,parents):
    # One shortest path per ancestor, displayed prerequisite -> target.
    paths={target:[target]}; queue=deque([target])
    while queue:
        i=queue.popleft()
        for p in parents[i]:
            if p not in paths:
                paths[p]=[p]+paths[i]; queue.append(p)
    paths.pop(target)
    return paths


def payload(db, observations=None):
    cs,parents=graph(db); order,depth=layers(parents)
    names={c.id:c.name for c in cs}; obs={s['id']:s for s in observations or []}
    nodes=[]; diagnoses=[]
    for c in cs:
        s=obs.get(c.id)
        nodes.append(dict(id=c.id,code=c.code,name=c.name,course=c.course,grade=c.grade,unit=c.unit,school_level=c.school_level,subunit=c.subunit,depth=depth[c.id],prerequisites=parents[c.id],total=s['total'] if s else 0,correct=s['correct'] if s else 0,accuracy=s['accuracy'] if s else None,state=s['state'] if s else '데이터 부족'))
    if observations is not None:
        for target in order:
            s=obs[target]; status=s['state']
            if status not in ('취약','복습 필요','데이터 부족'): continue
            paths=ancestors(target,parents); candidates=[]
            if status!='데이터 부족':
                for p in order:
                    if p not in paths: continue
                    ps=obs[p]
                    if ps['state'] not in ('취약','복습 필요','데이터 부족'): continue
                    candidates.append(dict(concept_id=p,name=names[p],state=ps['state'],total=ps['total'],correct=ps['correct'],accuracy=ps['accuracy'],path=paths[p],action='추가 진단' if ps['state']=='데이터 부족' else '복습',reason=f"{names[p]}: 고유 평가 {ps['total']}개 중 {ps['correct']}개 정답. 선수학습 관계에 따른 검토 후보."))
            steps=[*candidates,dict(concept_id=target,name=names[target],state=status,total=s['total'],correct=s['correct'],accuracy=s['accuracy'],path=[target],action='추가 진단' if status=='데이터 부족' else '복습 및 재평가',reason=f"현재 개념 고유 평가 {s['total']}개 중 {s['correct']}개 정답.")]
            diagnoses.append(dict(concept_id=target,state=status,candidates=candidates,steps=steps,reason='평가 문항이 부족하므로 현재 개념부터 추가 평가합니다.' if status=='데이터 부족' else '관측 정답률이 낮아 관련 선수 개념을 검토합니다. 원인을 확정하지 않습니다.'))
    return {'layouts':{m.scope:m.positions for m in db.scalars(select(MapLayout))},'nodes':nodes,'edges':[{'source':p,'target':i} for i,ps in parents.items() for p in ps],'order':order,'diagnoses':diagnoses,'policy':{'minimum_questions':3,'review_below_percent':60,'assessment_only':True,'note':'정규 평가의 최신 고유 문항 기준. 선수학습 후보는 인과 진단이 아니며, 복습 순서는 교사 판단을 위한 제안입니다.'}}

@router.get('/admin/knowledge-map')
def admin_map(u=Depends(require('admin')),db:Session=Depends(get_db)):
    return payload(db)

@router.put('/admin/concepts/{cid}/prerequisites')
def replace_links(cid:int,body:Links,u=Depends(require('admin')),db:Session=Depends(get_db)):
    # Serialize graph changes in SQLite with a no-op write before reading edges.
    db.execute(update(Concept).where(Concept.id==cid).values(code=Concept.code))
    cs,parents=graph(db)
    if cid not in parents: raise HTTPException(404,'개념을 찾을 수 없습니다.')
    ids=body.prerequisite_ids
    if len(ids)!=len(set(ids)): raise HTTPException(422,'중복 선수 개념은 허용하지 않습니다.')
    if cid in ids: raise HTTPException(422,'자기 자신을 선수 개념으로 설정할 수 없습니다.')
    if any(i not in parents for i in ids): raise HTTPException(422,'존재하지 않는 선수 개념입니다.')
    parents[cid]=sorted(ids); layers(parents)
    db.execute(delete(Prerequisite).where(Prerequisite.concept_id==cid))
    db.add_all([Prerequisite(concept_id=cid,prerequisite_id=i) for i in ids]); db.execute(delete(MapLayout)); db.commit()
    return payload(db)

@router.get('/student/knowledge-map')
def student_map(start:date|None=None,end:date|None=None,u=Depends(require('student')),db:Session=Depends(get_db)):
    data=report(db,start,end,student_id=u.id)
    return {**payload(db,data['concepts']),'period':data['period']}

@router.get('/teacher/classes/{cid}/students/{sid}/knowledge-map')
def teacher_map(cid:int,sid:int,start:date|None=None,end:date|None=None,u=Depends(require('teacher')),db:Session=Depends(get_db)):
    c=db.get(Classroom,cid)
    if not c or c.teacher_id!=u.id or not db.get(Enrollment,(cid,sid)):
        raise HTTPException(404,'담당 학급의 학생을 찾을 수 없습니다.')
    data=report(db,start,end,classroom_id=cid,student_id=sid)
    return {**payload(db,data['concepts']),'period':data['period']}

class Position(BaseModel):
    x:float=Field(ge=0,le=50000,allow_inf_nan=False)
    y:float=Field(ge=0,le=50000,allow_inf_nan=False)
class LayoutInput(BaseModel):
    scope:str=Field(max_length=100)
    positions:dict[int,Position]
@router.put('/admin/knowledge-map/layout')
def save_layout(body:LayoutInput,u=Depends(require('admin')),db:Session=Depends(get_db)):
    cs,parents=graph(db); visible={c.id for c in cs if not body.scope or c.course==body.scope}
    if not visible or set(body.positions)!=visible: raise HTTPException(422,'현재 교과의 모든 노드 위치를 보내세요.')
    for target in visible:
        for source in parents[target]:
            if source in visible and body.positions[target].y < body.positions[source].y+78: raise HTTPException(422,'선수 개념은 후속 개념보다 위에 있어야 합니다.')
    values={str(k):v.model_dump() for k,v in body.positions.items()}; m=db.get(MapLayout,body.scope)
    if m: m.positions=values
    else: db.add(MapLayout(scope=body.scope,positions=values))
    db.commit();return {'positions':values}
@router.delete('/admin/knowledge-map/layout')
def reset_layout(scope:str='',u=Depends(require('admin')),db:Session=Depends(get_db)):
    db.execute(delete(MapLayout).where(MapLayout.scope==scope));db.commit();return {'ok':True}

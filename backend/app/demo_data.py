"""Create an isolated, explicitly synthetic showcase DB. Never modifies a user's DB.
Run: python -m app.demo_data [--output mathflow_demo.db]
"""
import argparse, os
from pathlib import Path
from datetime import datetime, timedelta, timezone


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default=str(Path(__file__).resolve().parents[1]/'mathflow_demo.db'))
    args=parser.parse_args(); target=Path(args.output).expanduser().resolve()
    # Exclusive creation prevents overwriting existing DB, including a copied real DB.
    if target.name=='mathflow.db': parser.error('기존 학습 DB와 분리된 파일명을 사용하세요.')
    if target.exists(): parser.error(f'이미 존재하는 파일입니다: {target}. 다른 파일명을 지정하세요.')
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('xb'): pass
    os.environ['MATHFLOW_DATABASE_URL']='sqlite:///'+target.as_posix()
    try:
        populate()
    except Exception:
        print(f'생성 실패: {target} (불완전한 신규 파일, 직접 삭제 후 재시도)')
        raise
    print(f'가상 시연 DB 생성 완료: {target}')
    print('이 데이터는 실제 학생의 활동이나 학습 효과를 나타내지 않습니다.')


def populate(session_factory=None, initialize=True):
    from sqlalchemy import select
    from .db import Base,engine,SessionLocal
    from .models import User,Classroom,Concept,QuestionVersion,Assignment,AssignmentItem,Recipient,Answer,PracticeAttempt
    from .seed import seed
    from .cms_seed import seed_cms
    from .migrate import migrate
    from .adaptive_learning import PlanInput,CreatePlan,ReleaseInput,build_preview,create,release
    from .main import answer_correct
    if initialize:
        Base.metadata.create_all(engine);migrate(engine)
    def stamp(days=0,hours=0): return (datetime.now(timezone.utc)-timedelta(days=days,hours=hours)).isoformat(timespec='seconds')
    with (session_factory or SessionLocal)() as db:
        seed(db);seed_cms(db)
        if initialize: migrate(engine)
        teacher=db.scalar(select(User).where(User.username=='teacher'))
        students=list(db.scalars(select(User).where(User.role=='student').order_by(User.id)))
        cls=db.scalar(select(Classroom)); concepts={c.code:c for c in db.scalars(select(Concept))}
        bank=list(db.scalars(select(QuestionVersion).order_by(QuestionVersion.id)))
        initial=db.scalar(select(Assignment));initial.title='[시연] 공통수학Ⅰ 기초 진단평가';initial.created_at=initial.published_at=stamp(6)
        def assignment(title,versions,days,targets,deadline=None):
            a=Assignment(classroom_id=cls.id,title=title,status='published',created_at=stamp(days),published_at=stamp(days),due_at=deadline);db.add(a);db.flush()
            db.add_all([AssignmentItem(assignment_id=a.id,question_version_id=v.id,position=i) for i,v in enumerate(versions,1)])
            db.add_all([Recipient(assignment_id=a.id,student_id=u.id) for u in targets]);db.flush();return a
        def complete(a,student,days,policy):
            r=db.scalar(select(Recipient).where(Recipient.assignment_id==a.id,Recipient.student_id==student.id)); score=0
            for i,(item,v) in enumerate(db.execute(select(AssignmentItem,QuestionVersion).join(QuestionVersion,QuestionVersion.id==AssignmentItem.question_version_id).where(AssignmentItem.assignment_id==a.id).order_by(AssignmentItem.position))):
                right=policy(i,v)
                if right: response=v.answer
                elif v.kind=='choice': response=next(o['id'] for o in v.options if o['id']!=v.answer)
                elif v.kind=='boolean': response='false' if v.answer=='true' else 'true'
                else: response='' if i%5==0 else '999'
                correct=answer_correct(v,response);score+=int(correct)
                db.add(Answer(recipient_id=r.id,item_id=item.id,response=response,is_correct=correct,elapsed_seconds=20+v.difficulty*15+(i*7+student.id*11)%40))
            r.status='submitted';r.score=score;r.submitted_at=stamp(days);r.revision=1;db.flush();return r
        initial_ids={v for v in db.scalars(select(AssignmentItem.question_version_id).where(AssignmentItem.assignment_id==initial.id))}
        extra=[v for v in bank if v.id not in initial_ids]
        # Sample enough distinct questions per concept, with three same-difficulty baseline items for the target.
        target=concepts['C006'].id
        follow=[]
        for c in concepts.values():
            pool=[v for v in extra if v.concept_id==c.id and (c.id!=target or v.difficulty==3)]
            follow+=pool[:3 if c.id==target else 2]
        baseline=assignment('[시연] 개념별 성취도 평가',follow,4,students)
        for idx,u in enumerate(students):
            complete(initial,u,5,lambda i,v,k=idx:(i+k)%5!=0 if v.concept_id not in [concepts['C004'].id,concepts['C005'].id,target] else (i+k)%3==0 or k==3)
            if idx<4:
                complete(baseline,u,3,lambda i,v,k=idx: (i+k)%4!=0 if v.concept_id not in [concepts['C004'].id,concepts['C005'].id,target] else k==3 or (i+k)%4==0)
        # A distinct pending task for student B–E. Keep student A's reserved candidates available.
        assignment('[시연] 다항식 추가 연습',[v for v in extra if v.concept_id==concepts['C001'].id][-3:],1,students[1:])
        db.commit()
        # Real recommendation / approval / release logic, not hand-authored plan results.
        u=students[0];_,preview=build_preview(db,cls.id,u.id,PlanInput(baseline_assignment_id=baseline.id,concept_id=target))
        plan=create(cls.id,u.id,CreatePlan(baseline_assignment_id=baseline.id,concept_id=target,practice_version_ids=preview['recommended_version_ids'],reassessment_version_ids=[q['version_id'] for q in preview['post']]),u=teacher,db=db)
        practice=db.get(Assignment,plan['practice']['id']);complete(practice,u,0,lambda i,v:i%5!=0);db.commit()
        result=release(plan['id'],ReleaseInput(),u=teacher,db=db);post=db.get(Assignment,result['reassessment']['id']);complete(post,u,0,lambda i,v:True)
        # Separate formative review records, preserving assessment scores.
        for student in students[:4]:
            wrong=list(db.execute(select(Answer,AssignmentItem).join(Recipient,Recipient.id==Answer.recipient_id).join(AssignmentItem,AssignmentItem.id==Answer.item_id).where(Recipient.student_id==student.id,Recipient.status=='submitted',Answer.is_correct==False).order_by(Answer.id)))[:3]
            for i,(ans,item) in enumerate(wrong):
                v=db.get(QuestionVersion,item.question_version_id)
                db.add(PracticeAttempt(student_id=student.id,source_answer_id=ans.id,question_version_id=v.id,mode='retry',status='submitted',response=v.answer,is_correct=True,elapsed_seconds=35+i*10,created_at=stamp(1),submitted_at=stamp(1)))
        db.commit()
    if initialize: engine.dispose()

if __name__=='__main__': main()

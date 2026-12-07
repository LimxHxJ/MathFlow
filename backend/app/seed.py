from sqlalchemy import select
import os
from .models import *
from .security import hash_password

def seed(db):
    if db.scalar(select(User.id).limit(1)):
        return
    password = hash_password(os.getenv('MATHFLOW_DEMO_PASSWORD','mathflow-demo') if os.getenv('MATHFLOW_HOSTED_DEMO')=='1' else 'mathflow-demo')
    teacher = User(username='teacher',name='김수학 선생님',role='teacher',password_hash=password)
    admin = User(username='admin',name='콘텐츠 관리자',role='admin',password_hash=password)
    students = [User(username=f'student{i}',name=f'학생 {chr(64+i)}',role='student',password_hash=password) for i in range(1,6)]
    db.add_all([teacher,admin,*students]); db.flush()
    classroom = Classroom(teacher_id=teacher.id,name='고등학교 1학년 A반',grade='고등학교 1학년')
    db.add(classroom); db.flush()
    db.add_all([Enrollment(classroom_id=classroom.id,student_id=s.id) for s in students])
    concepts = [Concept(code=f'C{i:03}',name=n,unit=u) for i,(n,u) in enumerate([('다항식의 연산','다항식'),('인수분해','다항식'),('이차방정식','방정식과 부등식'),('이차함수','방정식과 부등식'),('그래프의 부호','방정식과 부등식'),('이차부등식','방정식과 부등식')],1)]
    db.add_all(concepts); db.flush()
    db.add_all([Prerequisite(concept_id=concepts[b-1].id,prerequisite_id=concepts[a-1].id) for a,b in [(1,2),(2,3),(3,5),(4,5),(3,6),(5,6)]])
    # Each tuple: concept, difficulty, question, options, correct 1-based option, explanation
    rows = [
        (1,1,r'$ (2x+3)+(x-1)$을 간단히 하면?', [r'$3x+2$',r'$3x+4$',r'$x+2$',r'$2x+2$'],'1',r'동류항끼리 더하면 $3x+2$이다.'),
        (1,2,r'$ (x+2)(x+3)$을 전개하면?', [r'$x^2+6$',r'$x^2+5x+6$',r'$x^2+6x+5$',r'$x^2+5x+5$'],'2',r'분배법칙으로 $x^2+3x+2x+6=x^2+5x+6$이다.'),
        (2,1,r'$x^2-9$를 인수분해하면?', [r'$(x-3)^2$',r'$(x+3)^2$',r'$(x-3)(x+3)$',r'$x(x-9)$'],'3',r'합차 공식 $a^2-b^2=(a-b)(a+b)$을 이용한다.'),
        (2,2,r'$x^2-5x+6$을 인수분해하면?', [r'$(x+2)(x+3)$',r'$(x-1)(x-6)$',r'$(x-2)^2$',r'$(x-2)(x-3)$'],'4',r'합이 $-5$, 곱이 $6$인 두 수는 $-2,-3$이다.'),
        (3,1,r'$x^2-4=0$의 해는?', [r'$x=2$만',r'$x=\pm2$',r'$x=\pm4$',r'$x=0$'],'2',r'$(x-2)(x+2)=0$이므로 $x=\pm2$이다.'),
        (3,2,r'$x^2-3x+2=0$의 두 근의 합을 구하시오.', [],'3',r'근과 계수의 관계로 두 근의 합은 $3$이다.'),
        (4,1,r'$y=(x-2)^2+3$의 꼭짓점은?', [r'$(2,3)$',r'$(-2,3)$',r'$(3,2)$',r'$(2,-3)$'],'1',r'$y=a(x-p)^2+q$의 꼭짓점은 $(p,q)$이다.'),
        (4,2,r'$y=-2x^2+4$의 최댓값을 구하시오.', [],'4',r'$-2x^2\leq0$이고 $x=0$에서 최댓값 $4$를 갖는다.'),
        (5,2,r'$y=(x-1)(x-3)$에서 $y<0$인 구간은?', [r'$x<1$ 또는 $x>3$',r'$1<x<3$',r'$x>1$',r'$x<3$'],'2',r'위로 열린 포물선이 두 근 사이에서 음수이다.'),
        (5,3,r'$y=-(x-1)(x-4)$에서 $y>0$인 구간은?', [r'$x<1$ 또는 $x>4$',r'$x>4$',r'$1<x<4$',r'$x<1$'],'3',r'아래로 열린 포물선은 두 근 사이에서 양수이다.'),
        (6,2,r'$x^2-5x+6<0$의 해는?', [r'$x<2$ 또는 $x>3$',r'$2<x<3$',r'$x>3$',r'$x<2$'],'2',r'$(x-2)(x-3)<0$이므로 $2<x<3$이다.'),
        (6,3,r'$x^2-4\geq0$의 해는?', [r'$-2\leq x\leq2$',r'$x>2$',r'$x\leq-2$ 또는 $x\geq2$',r'$x<0$'],'3',r'$(x-2)(x+2)\geq0$이므로 두 근의 바깥과 경계이다.'),
    ]
    versions=[]
    for c,d,p,opts,a,e in rows:
        q=Question(); db.add(q); db.flush()
        v=QuestionVersion(question_id=q.id,version=1,concept_id=concepts[c-1].id,difficulty=d,kind='choice' if opts else 'numeric',prompt=p,options=[{'id':str(i),'text':o} for i,o in enumerate(opts,1)],answer=a,explanation=e,source='MathFlow 데모 자체 제작')
        db.add(v); db.flush(); versions.append(v)
    assignment=Assignment(classroom_id=classroom.id,title='공통수학Ⅰ 기초 진단평가',status='published',published_at=now())
    db.add(assignment); db.flush()
    db.add_all([AssignmentItem(assignment_id=assignment.id,question_version_id=v.id,position=i) for i,v in enumerate(versions,1)])
    db.add_all([Recipient(assignment_id=assignment.id,student_id=s.id) for s in students]); db.commit()

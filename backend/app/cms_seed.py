"""Idempotent original demo content; not a calibrated assessment bank."""
from sqlalchemy import select
from .models import Concept, Question, QuestionVersion, RetiredSeed

def demo_rows():
    # 8 additional items for each of the 6 existing concepts.
    for i in range(1,9):
        a=i+1; b=a+2+i%4
        if i%2:
            yield ('C001',i,1 if i<4 else 2,fr'$({a}x+{b})+({b}x-{a})$에서 $x$의 계수는?',str(a+b),fr'동류항을 더하면 $x$의 계수는 ${a}+{b}={a+b}$이다.','동류항의 계수 계산')
            yield ('C002',i,2,fr'$x^2+{a+b}x+{a*b}=(x+{a})(x+k)$일 때 $k$는?',str(b),fr'상수항을 비교하면 ${a}k={a*b}$이므로 $k={b}$이다.','인수분해와 계수 비교')
            yield ('C003',i,2 if i<5 else 3,fr'$x^2-{a+b}x+{a*b}=0$의 두 근 중 큰 근은?',str(b),fr'$(x-{a})(x-{b})=0$이므로 큰 근은 ${b}$이다.','인수분해를 이용한 방정식 풀이')
            yield ('C004',i,2 if i<5 else 3,fr'$y=-{a}(x-{b})^2+{a+b}$의 최댓값은?',str(a+b),fr'$-{a}(x-{b})^2\leq 0$이고 $x={b}$에서 등호가 성립하므로 최댓값은 ${a+b}$이다.','이차함수의 최댓값 판단')
            yield ('C005',i,2,fr'$y=(x-{a})(x-{b})$에서 $x={a+1}$일 때 함수값은?', str(a+1-b),fr'$x={a+1}$을 대입하면 $1\cdot({a+1-b})={a+1-b}$로 두 근 사이에서 음수이다.','두 근 사이의 함수값 부호 판단')
            yield ('C006',i,2 if i<5 else 3,fr'$x^2-{a+b}x+{a*b}\leq0$을 만족하는 정수 $x$의 개수는?', str(b-a+1),fr'$(x-{a})(x-{b})\leq0$이므로 ${a}\leq x\leq {b}$이다. 정수의 개수는 ${b}-{a}+1={b-a+1}$이다.','이차부등식의 해와 정수 개수')
        else:
            yield ('C001',i,2,fr'$(x+{a})(x-{b})$를 전개했을 때 상수항은?',str(-a*b),fr'상수항은 ${a}\cdot(-{b})={-a*b}$이다.','다항식 곱셈과 상수항')
            yield ('C002',i,2,fr'$x^2-{a*a}=(x-{a})(x+k)$일 때 $k$는?',str(a),fr'제곱의 차 공식으로 $x^2-{a*a}=(x-{a})(x+{a})$이다.','합차 공식 적용')
            yield ('C003',i,2,fr'$x^2+{a+b}x+{a*b}=0$의 두 근의 곱은?',str(a*b),fr'근과 계수의 관계로 두 근의 곱은 ${a*b}$이다.','근과 계수의 관계')
            yield ('C004',i,2,fr'$y={a}x^2-{2*a*b}x+{a*b*b+1}$의 대칭축이 $x=k$일 때 $k$는?',str(b),fr'완전제곱식으로 정리하면 $y={a}(x-{b})^2+1$이다.','완전제곱식과 대칭축')
            yield ('C005',i,2,fr'$y=-(x-{a})(x-{b})$에서 $x={b+2}$일 때 함수값은?',str(-2*(b+2-a)),fr'대입하면 $-({b+2-a})\cdot2={-2*(b+2-a)}$이다.','두 근 바깥에서 함수값 판단')
            yield ('C006',i,3,fr'$-x^2+{a+b}x-{a*b}>0$을 만족하는 정수 $x$의 개수는?',str(b-a-1),fr'$-(x-{a})(x-{b})>0$이므로 ${a}<x<{b}$이다. 정수 개수는 ${b}-{a}-1={b-a-1}$이다.','최고차항이 음수인 이차부등식')

def seed_cms(db):
    concepts={c.code:c.id for c in db.scalars(select(Concept))}
    keys=set(db.scalars(select(QuestionVersion.seed_key).where(QuestionVersion.seed_key.is_not(None))))
    for code,i,d,p,a,e,intent in demo_rows():
        key=f'MF03-{code}-{i}'
        if code not in concepts or key in keys or db.get(RetiredSeed,key): continue
        q=Question(active=True); db.add(q); db.flush()
        db.add(QuestionVersion(question_id=q.id,version=1,concept_id=concepts[code],difficulty=d,kind='numeric',prompt=p,options=[],answer=a,explanation=e,source='MathFlow 자체 제작 · 템플릿 변형',intent=intent,expected_seconds=60,review_status='approved',review_note='초기 데모 콘텐츠 (실측 난이도 미검증)',seed_key=key))
    db.commit()

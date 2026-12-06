"""Representative 2022 curriculum items; not comprehensive or empirically calibrated."""
from math import comb, factorial
from fractions import Fraction
from sqlalchemy import select
from .models import Concept, Question, QuestionVersion, Prerequisite, RetiredSeed
# code, course, unit, concept, prerequisite codes, generator (n -> prompt, answer, explanation)
def row(p,a,e): return p,str(a),e
TOPICS=[
('H01','공통수학Ⅰ','다항식','나머지정리',['C001'],lambda n:row(fr'$f(x)=x^2+{n}x+1$을 $x-2$로 나눈 나머지는?',5+2*n,fr'나머지정리에 의해 $f(2)=4+{2*n}+1={5+2*n}$이다.')),
('H02','공통수학Ⅰ','방정식과 부등식','복소수',['C003'],lambda n:row(fr'$({n}+2i)+({n+1}-3i)$의 실수부분은?',2*n+1,fr'실수부분의 합은 ${n}+{n+1}={2*n+1}$이다.')),
('H03','공통수학Ⅰ','방정식과 부등식','여러 가지 방정식',['C002','C003'],lambda n:row(fr'$x^3={n**3}$의 실근은?',n,fr'세제곱 함수는 증가하므로 유일한 실근은 ${n}$이다.')),
('H04','공통수학Ⅰ','방정식과 부등식','연립부등식',['C006'],lambda n:row(fr'$x>{n},\ x\leq {n+4}$를 동시에 만족하는 정수의 개수는?',4,fr'정수는 ${n+1},\ldots,{n+4}$의 4개이다.')),
('H05','공통수학Ⅰ','경우의 수','순열',[],lambda n:row(fr'서로 다른 {n+3}명 중 2명을 뽑아 순서를 정하는 경우의 수는?',(n+3)*(n+2),fr'순열이므로 ${n+3}\times {n+2}={(n+3)*(n+2)}$이다.')),
('H06','공통수학Ⅰ','행렬','행렬의 연산',[],lambda n:row(fr'$\begin{{pmatrix}}{n}&2\\3&1\end{{pmatrix}}+\begin{{pmatrix}}4&1\\2&{n}\end{{pmatrix}}$의 (1,1) 성분은?',n+4,fr'대응 성분끼리 더하면 ${n}+4={n+4}$이다.')),
('H07','공통수학Ⅱ','도형의 방정식','평면좌표와 직선',[],lambda n:row(fr'두 점 $(1,2),({n+1},{2*n+2})$를 지나는 직선의 기울기는?',2,fr'기울기는 $\frac{{{2*n}}}{{{n}}}=2$이다.')),
('H08','공통수학Ⅱ','도형의 방정식','원의 방정식',['H07'],lambda n:row(fr'원 $(x-1)^2+(y+2)^2={n*n}$의 반지름은?',n,fr'반지름의 제곱이 ${n*n}$이므로 반지름은 ${n}$이다.')),
('H09','공통수학Ⅱ','도형의 방정식','도형의 이동',['H07'],lambda n:row(fr'점 $({n},2)$를 오른쪽으로 3만큼 평행이동한 점의 $x$좌표는?',n+3,fr'$x$좌표에 3을 더한다.')),
('H10','공통수학Ⅱ','집합과 명제','집합의 연산',[],lambda n:row(fr'$n(A)={n+3},n(B)={n+4},n(A\cap B)=2$일 때 $n(A\cup B)$는?',2*n+5,fr'포함배제 원리에 따라 ${n+3}+{n+4}-2={2*n+5}$이다.')),
('H11','공통수학Ⅱ','집합과 명제','명제와 조건',['H10'],lambda n:row(fr'명제 “$x={n}$이면 $x^2={n*n}$이다”에서 전건을 만족하는 실수 $x$는?',n,fr'전건은 $x={n}$이다.')),
('H12','공통수학Ⅱ','함수와 그래프','역함수',[],lambda n:row(fr'$f(x)=2x+{n}$일 때 $f^{{-1}}({n+6})$는?',3,fr'$2x+{n}={n+6}$을 풀면 $x=3$이다.')),
('H13','공통수학Ⅱ','함수와 그래프','유리함수',['H12'],lambda n:row(fr'$y=\frac{{2}}{{x-{n}}}+1$의 수직점근선 $x=k$에서 $k$는?',n,fr'분모가 0이 되는 $x={n}$이다.')),
('H14','대수','지수함수와 로그함수','지수와 로그',[],lambda n:row(fr'$\log_2 {2**n}$의 값은?',n,fr'$2^{n}={2**n}$이므로 로그의 값은 ${n}$이다.')),
('H15','대수','지수함수와 로그함수','지수함수와 로그함수',['H14','H12'],lambda n:row(fr'$2^x={2**(n+1)}$을 만족하는 $x$는?',n+1,fr'밑이 같으므로 $x={n+1}$이다.')),
('H16','대수','삼각함수','삼각함수의 그래프',[],lambda n:row(fr'$y={n}\sin x+2$의 최댓값은?',n+2,fr'$\sin x\leq1$이고 등호가 가능하므로 ${n+2}$이다.')),
('H17','대수','삼각함수','사인법칙과 코사인법칙',['H16'],lambda n:row(fr'삼각형의 두 변 길이가 {n}과 3이고 끼인각이 $90^\circ$일 때 나머지 변 길이의 제곱은?',n*n+9,fr'코사인법칙에서 $\cos90^\circ=0$이므로 ${n*n}+9={n*n+9}$이다.')),
('H18','대수','수열','등차수열',[],lambda n:row(fr'첫째항 {n}, 공차 3인 등차수열의 제5항은?',n+12,fr'$a_5={n}+4\cdot3={n+12}$이다.')),
('H19','대수','수열','수열의 합',['H18'],lambda n:row(fr'$\sum_{{k=1}}^{{{n+3}}} k$의 값은?',(n+3)*(n+4)//2,fr'자연수의 합 공식으로 $\frac{{{n+3}\cdot {n+4}}}{{2}}={(n+3)*(n+4)//2}$이다.')),
('H20','미적분Ⅰ','함수의 극한과 연속','함수의 극한',['H12'],lambda n:row(fr'$\lim_{{x\to {n}}}(2x+1)$의 값은?',2*n+1,fr'다항함수는 연속이므로 대입하면 ${2*n+1}$이다.')),
('H21','미적분Ⅰ','함수의 극한과 연속','함수의 연속',['H20'],lambda n:row(fr'$f(x)=x^2$ ($x\ne {n}$), $f({n})=a$가 연속일 때 $a$는?',n*n,fr'함숫값과 극한값이 같아야 하므로 $a={n*n}$이다.')),
('H22','미적분Ⅰ','미분','다항함수의 미분',['H20'],lambda n:row(fr'$f(x)=x^2+{n}x$일 때 $f\prime(2)$는?',4+n,fr'$f\prime(x)=2x+{n}$이므로 ${4+n}$이다.')),
('H23','미적분Ⅰ','미분','도함수의 활용',['H22'],lambda n:row(fr'$f(x)=x^2-{2*n}x+1$이 최솟값을 갖는 $x$는?',n,fr'$f\prime(x)=2x-{2*n}$이 0이 되는 $x={n}$에서 최소이다.')),
('H24','미적분Ⅰ','적분','다항함수의 부정적분과 정적분',['H22'],lambda n:row(fr'$\int_0^{{{n}}} 2x\,dx$의 값은?',n*n,fr'$[x^2]_0^{{{n}}}={n*n}$이다.')),
('H25','미적분Ⅰ','적분','정적분의 활용',['H24'],lambda n:row(fr'$y=2x$, $x=0$, $x={n}$, $x$축으로 둘러싸인 넓이는?',n*n,fr'삼각형 넓이는 $\frac12\cdot {n}\cdot {2*n}={n*n}$이다.')),
('H26','확률과 통계','경우의 수','중복순열',['H05'],lambda n:row(fr'서로 다른 {n+2}개의 문자에서 중복을 허용하여 2개를 순서대로 고르는 경우의 수는?',(n+2)**2,fr'각 자리마다 {n+2}가지이므로 ${(n+2)**2}$이다.')),
('H27','확률과 통계','확률','확률',['H05'],lambda n:row(fr'공정한 주사위를 던져 {n} 이하의 눈이 나올 확률은?',Fraction(n,6),fr'6가지 중 {n}가지이므로 $\frac{{{n}}}{{6}}$이다.')),
('H28','확률과 통계','통계','확률분포',['H27'],lambda n:row(fr'$P(X=0)=\frac12$, $P(X={2*n})=\frac12$일 때 $E(X)$는?',n,fr'$E(X)=0\cdot\frac12+{2*n}\cdot\frac12={n}$이다.')),
('H29','확률과 통계','통계','통계적 추정',['H28'],lambda n:row(fr'모표준편차가 {2*n}이고 표본 크기가 4일 때 표본평균의 표준편차는?',n,fr'$\frac{{{2*n}}}{{\sqrt4}}={n}$이다.')),
('H30','미적분Ⅱ','수열의 극한','급수',['H18'],lambda n:row(fr'$\sum_{{k=0}}^\infty {n}(\frac12)^k$의 값은?',2*n,fr'등비급수의 합은 $\frac{{{n}}}{{1-1/2}}={2*n}$이다.')),
('H31','미적분Ⅱ','미분법','여러 가지 함수의 미분',['H22','H15','H16'],lambda n:row(fr'$f(x)=e^{{{n}x}}$일 때 $f\prime(0)$은?',n,fr'$f\prime(x)={n}e^{{{n}x}}$이므로 ${n}$이다.')),
('H32','미적분Ⅱ','미분법','미분법의 활용',['H31'],lambda n:row(fr'$f(x)=\ln x$의 $x={n}$에서 접선 기울기는?',Fraction(1,n),fr'$f\prime(x)=1/x$이므로 $1/{n}$이다.')),
('H33','미적분Ⅱ','적분법','여러 가지 적분법',['H24','H31'],lambda n:row(fr'$\int_0^1 {n}e^x\,dx=a(e-1)$일 때 $a$는?',n,fr'적분값은 ${n}[e^x]_0^1={n}(e-1)$이다.')),
('H34','미적분Ⅱ','적분법','정적분의 활용',['H33'],lambda n:row(fr'$v(t)={n}t$인 물체의 $0\leq t\leq 2$에서 이동거리는?',2*n,fr'속도가 음이 아니므로 $\int_0^2 {n}t\,dt={2*n}$이다.')),
('H35','기하','이차곡선','포물선',['H08'],lambda n:row(fr'포물선 $y^2=4\cdot {n}x$의 초점의 $x$좌표는?',n,fr'$y^2=4px$의 초점은 $(p,0)$이다.')),
('H36','기하','벡터','벡터의 연산과 내적',['H07'],lambda n:row(fr'벡터 $({n},2)$와 $(3,1)$의 내적은?',3*n+2,fr'성분끼리 곱하여 더하면 ${3*n}+2={3*n+2}$이다.')),
('H37','기하','공간도형과 공간좌표','공간좌표',['H07'],lambda n:row(fr'점 $(0,0,0)$과 $({n},2,3)$ 사이 거리의 제곱은?',n*n+13,fr'거리의 제곱은 ${n*n}+4+9={n*n+13}$이다.')),

('H38','공통수학Ⅰ','경우의 수','조합',['H05'],lambda n:row(fr'서로 다른 {n+3}명 중 순서 없이 2명을 선택하는 방법 수는?',comb(n+3,2),fr'$\binom{{{n+3}}}{{2}}={comb(n+3,2)}$이다.')),
('H39','공통수학Ⅰ','행렬','행렬의 곱',['H06'],lambda n:row(fr'$\begin{{pmatrix}}{n}&2\\1&0\end{{pmatrix}}\begin{{pmatrix}}3&0\\1&1\end{{pmatrix}}$의 (1,1) 성분은?',3*n+2,fr'첫 행과 첫 열의 내적은 $3\cdot {n}+2={3*n+2}$이다.')),
('H40','공통수학Ⅱ','함수와 그래프','합성함수',['H12'],lambda n:row(fr'$f(x)=2x+1$, $g(x)=x+{n}$일 때 $(f\circ g)(1)$은?',2*n+3,fr'$g(1)={n+1}$이므로 $f(g(1))={2*n+3}$이다.')),
('H41','공통수학Ⅱ','함수와 그래프','무리함수',['H12'],lambda n:row(fr'$y=\sqrt{{x-{n}}}$의 정의역이 $x\geq a$일 때 $a$는?',n,fr'근호 안이 음이 아니어야 하므로 $x\geq {n}$이다.')),
('H42','대수','수열','등비수열',['H18'],lambda n:row(fr'첫째항 {n}, 공비 2인 등비수열의 제4항은?',8*n,fr'$a_4={n}\cdot2^3={8*n}$이다.')),
('H43','대수','수열','수학적 귀납법',['H18','H19'],lambda n:row(fr'$a_1={n}, a_{{k+1}}=a_k+2$이다. 모든 자연수 $k$에 대하여 $a_k={n}+2(k-1)$임을 귀납법으로 증명할 때 $k=1$에서 우변의 값은?',n,fr'기초 단계에서 ${n}+2(1-1)={n}$이다.')),
('H44','확률과 통계','경우의 수','이항정리',['H38'],lambda n:row(fr'$(1+x)^{{{n+2}}}$의 전개식에서 $x^2$의 계수는?',comb(n+2,2),fr'이항정리에 따라 $\binom{{{n+2}}}{{2}}={comb(n+2,2)}$이다.')),
('H45','확률과 통계','확률','조건부확률',['H27'],lambda n:row(fr'$P(B)=\frac12$, $P(A\cap B)=\frac{{1}}{{{2*n}}}$일 때 $P(A\mid B)$는?',Fraction(1,n),fr'$P(A\mid B)=P(A\cap B)/P(B)=1/{n}$이다.')),
('H46','확률과 통계','확률','독립사건',['H45'],lambda n:row(fr'독립사건 $A,B$에서 $P(A)=1/{n}$, $P(B)=1/2$일 때 $P(A\cap B)$는?',Fraction(1,2*n),fr'독립이므로 두 확률의 곱인 $1/{2*n}$이다.')),
('H47','확률과 통계','통계','이항분포',['H28','H46'],lambda n:row(fr'$X\sim B({2*n},1/2)$일 때 $E(X)$는?',n,fr'이항분포의 기댓값은 $np$이므로 ${2*n}\cdot 1/2={n}$이다.')),
('H48','확률과 통계','통계','정규분포',['H28'],lambda n:row(fr'평균 {n}, 표준편차 2인 정규분포에서 $x={n+4}$의 표준점수는?',2,fr'$z=\frac{{{n+4}-{n}}}{{2}}=2$이다.')),
('H49','미적분Ⅱ','수열의 극한','수열의 극한',['H42'],lambda n:row(fr'$\lim_{{k\to\infty}} \frac{{{n}k+1}}{{k+2}}$의 값은?',n,fr'분자와 분모를 $k$로 나누면 극한은 ${n}$이다.')),
('H50','미적분Ⅱ','미분법','함수의 합성과 미분',['H31'],lambda n:row(fr'$f(x)=(x^2+1)^{{{n}}}$일 때 $f\prime(1)$은?',n*2**n,fr'연쇄법칙으로 $f\prime(x)={n}(x^2+1)^{{{n-1}}}2x$이므로 $f\prime(1)={n*2**n}$이다.')),
('H51','미적분Ⅱ','적분법','치환적분법',['H33','H50'],lambda n:row(fr'$\int_0^1 2x(x^2+1)^{{{n}}}\,dx=\frac{{a}}{{{n+1}}}$일 때 $a$는?',2**(n+1)-1,fr'$u=x^2+1$로 치환하면 $[u^{{{n+1}}}/({n+1})]_1^2$이다. 따라서 $a={2**(n+1)-1}$이다.')),
('H52','미적분Ⅱ','적분법','부분적분법',['H33'],lambda n:row(fr'$\int_0^1 {n}xe^x\,dx$의 값은?',n,fr'부분적분으로 ${n}[xe^x-e^x]_0^1={n}$이다.')),
('H53','기하','이차곡선','타원',['H35'],lambda n:row(fr'타원 $\frac{{x^2}}{{{(n+3)**2}}}+\frac{{y^2}}{{{n*n}}}=1$의 장축 길이는?',2*(n+3),fr'장반경이 ${n+3}$이므로 장축 길이는 ${2*(n+3)}$이다.')),
('H54','기하','이차곡선','쌍곡선',['H35'],lambda n:row(fr'쌍곡선 $\frac{{x^2}}{{{n*n}}}-\frac{{y^2}}{{4}}=1$의 두 꼭짓점 사이 거리는?',2*n,fr'꼭짓점은 $({n},0)$과 $(-{n},0)$이므로 거리는 ${2*n}$이다.')),
('H55','기하','공간도형과 공간좌표','공간도형',['H37'],lambda n:row(fr'한 모서리 길이가 {n}인 정육면체의 공간 대각선 길이의 제곱은?',3*n*n,fr'피타고라스 정리를 두 번 사용하면 ${n}^2+{n}^2+{n}^2={3*n*n}$이다.')),
]
def seed_highschool(db):
    cs={c.code:c for c in db.scalars(select(Concept))}; keys=set(db.scalars(select(QuestionVersion.seed_key))); new=[]
    for code,course,unit,name,parents,gen in TOPICS:
        if code not in cs:
            c=Concept(code=code,course=course,unit=unit,name=name,subunit=name,grade='고등학교 1학년' if course.startswith('공통') else '고등학교 2학년' if course in ('대수','미적분Ⅰ','확률과 통계') else '고등학교 3학년',school_level='고등학교');db.add(c);db.flush();cs[code]=c;new.append((code,parents))
        for n in range(2,7):
            key=f'MF09-{code}-{n}'
            if key in keys or db.get(RetiredSeed,key): continue
            p,a,e=gen(n);q=Question(active=True);db.add(q);db.flush();db.add(QuestionVersion(question_id=q.id,version=1,concept_id=cs[code].id,kind='numeric',prompt=p,options=[],answer=a,explanation=e,difficulty=2,source='MathFlow 자체 제작 · 대표 유형',intent=name+' 기본 개념 적용',expected_seconds=60,review_status='approved',review_note='데모용 대표 유형 · 독립 검수 및 실측 난이도 미검증',seed_key=key))
    for code,parents in new:
        for parent in parents:
            if parent in cs: db.add(Prerequisite(concept_id=cs[code].id,prerequisite_id=cs[parent].id))
    db.commit()

# MathFlow

**데이터 기반 개인 맞춤형 수학 학습 관리 플랫폼 (LMS)**

MathFlow는 교사의 수업 운영, 학생의 학습 활동, 관리자의 수학 콘텐츠 관리를 통합한 수학 특화 LMS입니다. 평가 결과를 개념별로 분석하고 선수학습 관계를 활용하여 보충학습과 재평가까지 연결합니다.

## 주요 기능

| 영역 | 기능 |
| --- | --- |
| 학습 관리 (LMS) | 역할별 워크스페이스, 회원 및 학급 관리, 과제 출제·개별 배부, 자동저장·자동 채점, 학급 게시판 및 공지사항 |
| 콘텐츠 관리 (CMS) | 교육과정 분류, 수학 문항 제작·수정·검수, 문항 버전 관리, CSV 일괄 등록, 문항 품질 분석 |
| 학습 분석 (Learning Analytics) | 학급·학생·개념별 정답률, 제출 현황, 성취도 히트맵, 학습 이력, 서비스 KPI |
| 개념 관계도 (Knowledge Map) | 선수학습 방향 그래프, 위상 정렬, 취약 개념과 관련 선수 개념 탐색, 관계 및 배치 편집 |
| 적응형 학습 (Adaptive Learning) | 관측 정답률 기반 규칙형 문항 추천, 교사 검토·승인, 개별 보충학습, 미노출 동일 개념·설정 난이도 문항을 활용한 재평가 |

## 서비스 규모

초기 콘텐츠 기준 고등학교 주요 수학 7개 교과(공통수학Ⅰ·Ⅱ, 대수, 미적분Ⅰ·Ⅱ, 확률과 통계, 기하), 61개 개념, 335개 대표 문항을 지원합니다. 교사·학생·관리자 역할, 72개 REST API 작업, 18개 관계형 데이터베이스 테이블로 구성됩니다.

## 학습 프로세스

```mermaid
flowchart LR
    A[평가 및 채점] --> B[학습 데이터 분석]
    B --> C[선수학습 진단]
    C --> D[보충 문항 추천]
    D --> E[교사 검토 및 배부]
    E --> F[보충학습 및 재평가]
    F --> G[정답률 변화 비교]
    G --> B
```

- 평가 정답률은 최신 고유 문항 응답을 기준으로 산출하며, 평가 문항 3개 미만은 데이터 부족으로 구분합니다.
- 선수학습 탐색 결과는 지도 후보이며, 오답의 원인을 확정하지 않습니다.
- 사전·사후 평가는 동일 개념과 설정 난이도의 서로 다른 문항을 매칭해 비교합니다.

## 기술 스택

| 영역 | 기술 |
| --- | --- |
| Frontend | React, TypeScript, Vite, KaTeX |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy |
| Database | PostgreSQL (Supabase), SQLite (로컬 개발) |
| Deployment target | Vercel (Frontend / Python Functions), Supabase |
| Testing | pytest, FastAPI TestClient |
| Version Control | Git, GitHub |

## 시스템 아키텍처

```mermaid
flowchart LR
    U[교사 · 학생 · 관리자] --> F[React / Vercel CDN]
    F -->|HTTPS REST API / Bearer Token| B[FastAPI / Vercel Functions]
    B --> A[인증 및 역할별 접근 제어]
    B --> L[LMS · CMS · 학습 분석 · 추천]
    A --> D[(Supabase PostgreSQL)]
    L --> D
```

PostgreSQL은 전용 `mathflow` 스키마에 저장하며, 브라우저에서 DB에 직접 접근하지 않습니다. API는 역할 및 학급 소속을 검증하고, 기존 평가의 문항 버전과 학습 기록을 보존합니다. 로컬 개발은 SQLite로 실행할 수 있습니다.

## 프로젝트 구조

```text
backend/
  app/                  # API, ORM, 인증, 분석, 추천, 커뮤니티
  tests/                # 백엔드 자동화 테스트
  requirements.txt
  vercel.json
frontend/
  src/                  # 역할별 UI 및 수식 렌더링
  package.json
  vercel.json
docs/                   # ERD, API, 설계, QA, 배포 문서
```

## 실행 방법

Python 3.11 이상, Node.js 22, npm이 필요합니다. 두 터미널에서 실행합니다.

**Backend**

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

**Frontend**

```bash
cd frontend
npm install
npm run dev
```

- Web: `http://localhost:5173`
- API: `http://localhost:8000/docs`
- 로컬 체험 계정: `teacher`, `student1`–`student5`, `admin` / `mathflow-demo`

## 기술 문서

- [시스템 아키텍처](docs/03_Architecture.md)
- [데이터베이스 설계](docs/01_ERD.md)
- [REST API 명세](docs/02_API.md)
- [테스트 및 검증 범위](docs/04_QA.md)
- [Vercel + Supabase 배포](docs/05_Deployment.md)

## 프로젝트 범위

개인 포트폴리오용 LMS 프로토타입입니다. 콘텐츠는 대표 유형 중심의 초기 문제은행이며, 실제 학교 운영 및 교육적 효과에 대한 검증은 프로젝트 범위에 포함되지 않습니다.

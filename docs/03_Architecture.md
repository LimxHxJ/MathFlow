# 시스템 아키텍처 MF-ARCH-001
React + TypeScript + Vite / FastAPI / SQLAlchemy / SQLite. CSS 기반 공통 디자인, KaTeX 수식 렌더링. Vite 프록시로 동일 출처 API 접근. 외부 유료 AI API 없음.

```mermaid
flowchart LR
    U[교사 / 학생 / 관리자] --> F[React UI]
    F -->|REST JSON + Bearer| B[FastAPI]
    B --> A[인증 및 접근 권한]
    B --> G[과제 및 자동 채점]
    B --> L[학습 분석]
    A --> D[(SQLite)]
    G --> D
    L --> D
```

## 모듈 구조
- backend/app/db.py: DB 엔진, 연결, FK, 세션
- backend/app/models.py: 12개 ORM 모델
- backend/app/security.py: PBKDF2 비밀번호 해시, 세션 토큰 해시, 역할 검사
- backend/app/seed.py: 데모 사용자, 콘텐츠 12문항, 초기 과제
- backend/app/main.py: Pydantic 검증, REST API, 채점, 분석. 초기 소규모 프로젝트를 위해 라우터를 한 파일에 두었으며 기능 확장 시 routers/services/schemas로 분리.
- frontend/src/main.tsx: 역할별 화면, 공통 컴포넌트, API 호출. 추후 pages/components/api/types 폴더로 분리 예정.
- frontend/src/style.css: 반응형 레이아웃 및 브랜드 시스템

## 학습 분석
학생별·개념별 정답률 = 최신 제출 정답 문항 수 / 최신 제출 평가 문항 수 × 100. 미응답은 평가 문항에 포함한다. 같은 문항 ID의 반복 평가를 최신 기록으로 대체한다. 문항 3개 미만은 데이터 부족 표시. 현재 데이터 12문항(개념당 2문항)만 제공하므로 개념별 개인 진단 기준을 충족하지 못하는 경우가 정상이다. 다음 버전에서 개념당 충분한 문항을 추가하고 선수학습 그래프 탐색 및 추천 근거 생성 모듈을 분리한다. 정답률은 숙련도를 확정하는 수치가 아니다.

## 다음 개발 순서
1. v0.2: 로컬 브라우저 실행 검증, API 오류 표시 보완, 학급/과제 수정 정책, 페이지 분리 및 라우팅.
2. v0.3: 문항 50개 및 콘텐츠 품질 검수, 개념 메타데이터 보강, 문항별 통계.
3. v0.4: 개별 학생 배부 UI, 과제 마감/연장, 자동 저장, 학생 상세 리포트.
4. v0.5: 교사 대시보드와 평가 분석 완성.
5. v0.6~0.7: Knowledge Map, 취약 개념 후보, 교사 검토 가능한 보충 과제 추천, 연결된 사전/사후 평가.
6. v0.8~1.0: QA, 사용자 테스트, 배포 보안 및 포트폴리오.

## v0.5 분석 모듈
`backend/app/learning_analytics.py`에 읽기 전용 분석 로직과 역할별 API를 분리. 기존 `answers`, `assignment_recipients`, `assignments`, `question_versions`, `practice_attempts`를 조회하고 Python에서 집계한다. 프론트엔드는 기존 React UI 및 SVG 추이 그래프로 구성하여 외부 시각화 의존성 추가 없음. DB 변경 없음. 소규모 데모용 집계이며 대규모 배포 시 SQL 집계, 인덱스 및 페이지네이션 검토 필요.

## v0.6 개념 관계 분석
`backend/app/knowledge_map.py`: 그래프 조회, 위상 정렬/깊이 산정, BFS 선수학습 탐색, 역할별 API. `learning_analytics.report`의 관측 정답률을 재사용. React SVG 관계도 및 선택형 상세 진단, 관리자 연결 편집. 기존 13개 테이블 그대로 사용. 향후 v0.7에서 추천 과제 생성 및 재평가 연동 예정.


## v0.7 개인화 모듈
`adaptive_learning.py`는 `learning_analytics.py`, `knowledge_map.py`의 분석 결과를 활용하여 추천 후보/재평가 쌍을 만들고, 교사의 승인 후 기존 Assignment/Recipient/Answer 구조로 연결한다. `RemediationPlan`은 비교 스냅샷과 과제 간 관계를 보존한다. 학생 화면은 계획에서 기존 퀴즈로 이동한다.

## v0.8 운영 구조
`app/demo_data.py`는 신규 파일에만 합성 시연 데이터를 만들며, 기존 DB를 변경하지 않는다. 기본 두 서버 개발 모드 유지. `MATHFLOW_SERVE_UI=1`일 때 빌드된 `frontend/dist`를 FastAPI의 API 경로 뒤에 마운트하여 같은 출처 로컬 미리보기 지원. `MATHFLOW_CORS_ORIGINS` 설정 지원. 공개 운영 보안 및 데모 데이터 격리는 v1.0 전 별도 검증이 필요하다.

## v0.9 모듈
`community.py`: 가입·프로필·안전 삭제·게시판. `highschool_seed.py`: 고등학교 대표 문항 초기화. `knowledge_map.py`: 교과별 위치 저장/복원 및 유효성 검사.

# MathFlow v1.0.1
**데이터 기반 개인 맞춤형 수학 학습 관리 플랫폼** — Product Polish & QA

React · TypeScript · FastAPI · SQLAlchemy · SQLite · KaTeX / 유료 AI API 없음.

## v1.0.1 변경 요약 (학생 선택 목록)
- 모든 가입 완료 학생을 기본 선택 목록에 표시합니다. 로그인 여부와 무관하며, 해당 학급의 기존 소속 학생은 화면에서 제외합니다.
- 학급 관리 버튼, 전체 학생 · 새로고침 버튼, 브라우저 창 포커스 복귀 시 목록 재조회. 이름·아이디 부분 검색은 선택 사항입니다.
- 교사 전용 API에서 학생의 이름, 아이디, 내부 ID, 역할만 제공합니다. 로컬 및 초대형 가상 시연용 정책이며 실사용 개인정보가 포함된 환경에서는 학교별 학생 조회 범위 제한이 필요합니다.
- DB 스키마 변경 없음. 이전 버전 서버를 종료한 후 `backend/mathflow.db`를 복사하여 사용하세요. 실제 DB는 GitHub/호스팅에 업로드하지 마세요.
- 백엔드 회귀 및 신규 학생 목록 테스트: 25개 통과. 배포 가이드: [절전 없는 배포 선택지](docs/14_v1.0.1_deploy_options.md).

## v1.0 변경 요약 (배포 준비)
- 학생 검색 버튼을 누를 때마다 최신 회원 데이터 요청. API 및 브라우저 캐시 방지. 회원가입만 완료하면 로그인하지 않은 학생도 등록 가능.
- Dockerfile 및 Render Blueprint 추가: React 빌드와 FastAPI를 동일 출처에서 제공.
- 호스팅 전용 모드에서 기본 비밀번호 비활성화, 환경변수로 시연 비밀번호 설정, 신규 가입에 초대 코드 요구. 실제 사용자 DB를 포함하지 않으며 별도의 가상 DB를 자동 생성.
- 호스팅 시 여러 체험자가 상태를 공유합니다. 실제 학생 개인정보는 입력하지 마세요. 무료 Render 재시작/절전/재배포 시 DB가 초기화됩니다.
- 배포 상세 안내: [Render 배포 및 포트폴리오 시연 가이드](docs/13_v1.0_deploy.md).
- 검증: 백엔드 24개 통과, 호스팅 모드 비밀번호 및 시연 DB(335문항, 학습계획 1개) 확인, TypeScript 구문 검사 통과. Docker 빌드/브라우저/실제 Render 배포 미검증.

## v0.9 변경 요약

- 상세 관리 버튼을 누르면 해당 영역으로 자동 이동하고 강조 표시합니다.
- 기록이 없는 학급, 미사용 문항, 답안/학습 계획 기록이 없는 과제를 영구 삭제할 수 있습니다. 기존 평가에 사용한 항목은 보관/비활성화하세요.
- 관리자 > 개념 관계 관리 > 교과 선택 > 배치 편집 (드래그) > 배치 저장. 간선은 자동 이동하며 연결된 노드의 위아래 관계는 유지됩니다. 자동 배치 복원도 가능합니다.
- 로그인 화면에서 새 교사/학생 계정을 생성하고 로그인할 수 있습니다. 교사는 학급 상세에서 정확한 신규 학생 아이디를 검색해 등록합니다.
- 회원 정보 메뉴에서 신규 계정의 이름 및 비밀번호 변경이 가능합니다. 공용 데모 계정은 변경 제한.
- 교사/학생 > 학급 게시판: 공지사항, 게시글, 댓글, 수정/삭제를 지원합니다.
- 2022 개정 주요 수학 7개 교과의 대표 유형을 추가하여 초기 데이터 기준 61개 개념, 335문항을 제공합니다. 실제 전체 교육과정 완전 커버리지나 실측 난이도는 아님.
- 상세 정책과 QA: [v0.9 릴리스](docs/12_v0.9_release.md).

## v0.8 변경 요약
- 역할별 그룹화된 메뉴, 네이비 사이드바, 일관된 디자인, 교사/학생 빠른 작업 카드, 페이지 새로고침, 메뉴 복원, 모바일 메뉴, 본문 바로가기, 연결 오류 재시도.
- 답안 저장 revision 비교(다른 탭의 오래된 요청 차단), 충돌 발생 시 화면 답안 파일 보존 및 서버 최신 답안 불러오기.
- 초안에서 오래된 문항 버전 배부 차단 및 최신 승인 문항으로 갱신. 이미 배부한 과제는 기존 버전 유지.
- 수치형 답안 지수 범위 검사, 만료 세션 정리.
- 별도 가상 시연 DB 생성기(교사/학생/관리자 분석, 오답 복습, 완료된 보충학습 및 재평가). 기존 DB에 가상 기록을 추가하지 않음.
- 단일 서버 로컬 빌드 미리보기, CORS 환경변수 설정. 공개 배포 자체는 아직 하지 않음.
- API 58개 작업, 테이블 14개 유지, `assignment_recipients.revision` 컬럼 1개 추가.

## 1. Windows / VS Code 설치 및 실행
Python 3.11 이상, Node.js 22 및 npm이 필요합니다. 압축 해제한 `MathFlow_v1.0.1` 폴더를 VS Code에서 엽니다.

기존 기록을 유지하려면 v0.9 서버를 종료하고 `MathFlow_v0.9/backend/mathflow.db`를 `MathFlow_v1.0/backend/`로 복사합니다. 원본을 보존하세요. 최초 실행 시 신규 테이블과 대표 유형 문항이 자동 추가됩니다. 기존 DB 없이도 실행됩니다.

### 터미널 1: 백엔드
```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
`py`가 없으면 `python -m venv .venv`로 대체하세요. 최초 설치에 인터넷 필요. 일반 실행 시 `mathflow.db`를 사용하며, 첫 실행은 60개 데모 문항과 1개 학급 및 비어 있는 평가 기록을 생성합니다.

### 터미널 2: 프론트엔드
프로젝트 루트에서:
```powershell
cd frontend
npm install
npm run dev
```
- 접속: http://127.0.0.1:5173
- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/api/v1/health
- 교사 `teacher`, 학생 `student1`~`student5`, 관리자 `admin` / 공통 암호 `mathflow-demo`.

## 2. 포트폴리오 시연 모드 (추천)
기존 데이터베이스와 별개로 **합성 학습 데이터**를 생성합니다. 시연 서버를 시작하기 전에 일반 백엔드를 종료합니다. 프론트엔드는 그대로 사용합니다.

백엔드 설치가 끝난 상태에서 `backend` 폴더의 PowerShell 터미널에서:
```powershell
.\.venv\Scripts\python.exe -m app.demo_data
$env:MATHFLOW_DATABASE_URL = "sqlite:///" + ((Join-Path $PWD 'mathflow_demo.db') -replace '\\','/')
$env:MATHFLOW_SHOWCASE = '1'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
첫 번째 명령은 최초 1회만 실행합니다. 같은 이름의 파일이 존재하면 생성기가 거절합니다. 원본 `mathflow.db`는 변경하지 않습니다. 시연 DB가 이미 생성되어 있다면 첫 번째 명령을 생략하세요. `start-demo.ps1`도 동일한 방식으로 실행하며 PowerShell 실행 정책에 따라 위 수동 명령 사용을 권장합니다.

일반 DB로 돌아가려면 서버를 종료하고 같은 터미널에서 다음을 실행한 후 일반 백엔드 실행 명령을 사용합니다.
```powershell
Remove-Item Env:MATHFLOW_DATABASE_URL -ErrorAction SilentlyContinue
Remove-Item Env:MATHFLOW_SHOWCASE -ErrorAction SilentlyContinue
```
시연 DB 전환 후에는 브라우저에서 다시 로그인하세요. 가상 사례는 실제 사용량·학습 효과가 아닙니다. 학생 A는 완료된 보충학습 및 재평가, 학생 B~E는 배부된 연습 과제 등을 확인할 수 있습니다.

## 3. 단일 서버 로컬 미리보기 (배포 준비)
프론트엔드 터미널에서 `npm install` 및 `npm run build`를 실행합니다. 빌드 성공 후 기존 서버들을 종료하고 `backend`에서:
```powershell
$env:MATHFLOW_SERVE_UI = '1'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
http://127.0.0.1:8000 에서 화면과 API를 동일 출처로 제공합니다. 개발 모드로 복귀할 때 `Remove-Item Env:MATHFLOW_SERVE_UI -ErrorAction SilentlyContinue`를 실행합니다. `MATHFLOW_CORS_ORIGINS`는 콤마로 분리된 허용 출처 목록입니다. `VITE_API_URL`의 기본값은 `/api/v1`입니다.
**기존 기본 비밀번호는 로컬 전용입니다.** 공개 배포 전 데모 세션별 데이터 격리, 인증·인가 재검토, 요청 제한, HTTPS, 비밀 관리, 백업, 개인정보 보호, 동시 사용자 및 브라우저 테스트가 필요합니다. 현재 SQLite 및 마이그레이션은 로컬 기준입니다.

## 4. 5분 포트폴리오 시연
1. 시연 DB 모드로 교사 로그인 → 대시보드의 실제 DB 집계 및 빠른 작업 카드.
2. 학습 분석 → 학급 히트맵, 학생별 학습 리포트, 응답 분포 및 기간 필터.
3. 학생 학습맵 → 선수 관계, 개념별 평가 근거, 추천 학습 경로.
4. 맞춤형 보충학습 → 학생 A의 완료 계획 → 매칭된 평가 문항 및 전후 변화 확인. 학생 B의 사전 평가를 선택해 새 추천 계획을 미리보기 할 수 있습니다(남은 문항에 따라 매칭 부족 경고 가능).
5. 학생 A 로그인 → 오답노트, 학습 이력, 맞춤형 학습 완료 계획. 학생 B 로그인 → 미완료 과제 풀기.
6. 관리자 로그인 → 문항 관리/검수/버전 이력, 교육과정, 개념 관계, 문항 품질 분석, KPI.

## 5. 검증
```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```
이번 릴리스에서 백엔드 pytest 19개 통과, 임시 v0.7 DB 마이그레이션 검증, TSX 구문 변환 검증을 수행했습니다. npm 캐시에 `@types/katex`가 없어 전체 프론트 타입 검사/빌드/브라우저 E2E는 미검증입니다. PowerShell 스크립트 자체는 Windows에서 실행 검증하지 못했습니다. UI 개선은 설계 및 구현 결과이며 실제 사용성 실험은 미수행했습니다.

## 6. 알려진 제한
- 사용자 본인의 실제 DB와 구체적 오류 목록은 제공되지 않아 해당 사례에 대한 검증은 미수행.
- revision은 v0.8 UI가 자동 전송. 구형 API 클라이언트와의 호환을 위해 생략 가능하므로 구형 클라이언트는 충돌 방지 보장이 없음. 저장 전 강제 종료 또는 네트워크 단절 시 변경 손실 가능. 오답 복습 답안은 제출 시 저장.
- 문항은 60개(템플릿 변형 포함) 유지. 난이도·개념 관계·정답률의 교육적 타당성 및 모든 문항의 독립 검수 미완료. 실제 숙련도/인과적 학습 효과를 증명하지 않음. 기존 PPO 미연동.
- 보충학습·재평가는 정규 과제 통계에 포함; 자율 복습 별도. 미노출 재평가 문항 부족 가능. 배부 시 최신 승인 및 노출 상태 재검사.
- 실제 미성년자 개인정보를 사용하지 마세요. 공개 서비스 보안·성능·배포는 후속 단계.

## 설계 문서
- [v0.8 릴리스 및 QA 정책](docs/11_v0.8_release.md)
- [ERD](docs/01_ERD.md), [API 명세](docs/02_API.md), [시스템 아키텍처](docs/03_Architecture.md), [QA](docs/04_QA.md), [OpenAPI](docs/openapi.json), [SQL 스키마](docs/schema.sql)
- [v0.7 개인화 정책](docs/10_v0.7_release.md), [v0.6 진단 정책](docs/09_v0.6_release.md), [v0.5 KPI 정책](docs/08_v0.5_release.md), [v0.4 학습 정책](docs/07_v0.4_release.md), [v0.3 CMS](docs/06_v0.3_release.md)

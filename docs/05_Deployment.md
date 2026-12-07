# Vercel + Supabase 배포

## 구성

동일 GitHub 저장소를 Vercel의 두 프로젝트로 연결합니다. Frontend는 `frontend/`(Vite), API는 `backend/`(FastAPI)를 Root Directory로 사용합니다. Supabase는 PostgreSQL 및 연결 풀을 제공합니다. 초기화 이후 서버리스 함수는 데이터베이스 스키마나 데이터를 재생성하지 않습니다.

## 1. Supabase 초기화

1. [Supabase Dashboard](https://supabase.com/dashboard)에서 전용 Free 프로젝트를 생성합니다. 가능하면 API 실행 리전(서울)과 가까운 DB 리전을 선택합니다. 다른 서비스의 실제 데이터베이스를 사용하지 않습니다.
2. Connect → Session pooler(5432)의 PostgreSQL URI를 준비합니다. URI 비밀번호에 특수문자가 있다면 URL 인코딩합니다. 프로젝트의 DB 암호는 웹 로그인 비밀번호와 별개입니다.
3. 로컬 `backend/`에서 의존성을 설치하고 다음 환경변수를 설정합니다. 예시는 PowerShell입니다. 비밀값은 Git에 저장하지 않습니다.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:MATHFLOW_DATABASE_URL = Read-Host 'Session pooler connection URI'
$env:MATHFLOW_DEMO_PASSWORD = Read-Host 'Private demo password (16–128 chars)'
.\.venv\Scripts\python.exe -m app.init_postgres
```

초기화 성공 시 `Initialized: 7 accounts, 61 concepts, 335 questions, 1 remediation plan.`이 출력됩니다. `mathflow` 스키마의 18개 테이블을 생성합니다. 초기화는 하나의 트랜잭션에서 수행되며 기존 테이블이 있는 스키마에는 실행되지 않습니다. 기존 SQLite 및 Render 데이터는 자동 이전하지 않습니다. Supabase Data API의 exposed schemas에 `mathflow`를 추가하지 않습니다.

## 2. API 프로젝트

[Vercel](https://vercel.com/dashboard) → Add New → Project → GitHub 저장소 Import.

| 설정 | 값 |
| --- | --- |
| Project Name | mathflow-api (또는 고유 이름) |
| Root Directory | backend |
| Framework Preset | FastAPI |
| Build / Install Command | 기본값 |
| Region | Seoul (icn1) |
| Plan | Hobby (개인 비상업적 용도) |

Production 환경변수:

| Key | Value |
| --- | --- |
| MATHFLOW_DATABASE_URL | Supabase Connect → Transaction pooler URI(6543) |
| MATHFLOW_HOSTED_DEMO | 1 |
| MATHFLOW_SHOWCASE | 1 |
| MATHFLOW_DEMO_PASSWORD | 초기화 시 사용한 비밀번호 |
| MATHFLOW_CORS_ORIGINS | 실제 프론트엔드 HTTPS origin (예: `https://mathflow-example.vercel.app`) |

초기 배포 시 프론트엔드 주소가 확정되지 않았다면 `MATHFLOW_CORS_ORIGINS`에 예상 origin을 넣고 프론트엔드 배포 후 실제 값으로 변경하여 API를 재배포합니다. 슬래시 없이 origin만 지정합니다. Production 환경변수를 Preview에 공유하지 않습니다. Preview 배포는 별도 DB로 구성하거나 사용하지 않습니다.

`https://<api-domain>/api/v1/health` 응답에서 `status: ok`와 `version: 1.0.0`을 확인합니다. 이 endpoint는 PostgreSQL의 초기화 및 연결 상태를 확인합니다.

## 3. 프론트엔드 프로젝트

같은 GitHub 저장소를 별도 Vercel 프로젝트로 Import합니다.

| 설정 | 값 |
| --- | --- |
| Project Name | mathflow (또는 고유 이름) |
| Root Directory | frontend |
| Framework Preset | Vite |
| Build Command | npm run build |
| Output Directory | dist |
| Node.js | 22.x |
| Plan | Hobby |

Production 환경변수:

| Key | Value |
| --- | --- |
| VITE_API_URL | `https://<api-domain>/api/v1` |
| VITE_HOSTED_DEMO | 1 |

`VITE_` 환경변수는 브라우저에 공개됩니다. DB 접속 URI, DB 비밀번호, 데모 비밀번호를 입력하지 않습니다. Frontend 도메인이 확정되면 API의 `MATHFLOW_CORS_ORIGINS`를 실제 origin으로 변경하여 재배포합니다.

## 4. 배포 검증

- API health 확인, 교사·학생·관리자 로그인, 학급 및 문항 조회, 신규 가상 학생 등록, 과제 풀이·저장·제출, 게시판 및 맞춤형 학습 확인.
- 브라우저 개발자 도구에서 API 응답과 CORS 확인. Vercel API 재배포 이후 신규 가상 계정 및 학습 기록 보존 확인.
- 공유 체험 계정 및 가입 초대 코드는 비공개로 전달합니다. 실제 학생 개인정보를 저장하지 않습니다.

## 운영 정책

- Vercel Functions는 요청 기반으로 실행되므로 API 콜드 스타트 가능성이 있습니다. Supabase Free 프로젝트는 7일 저활동 시 일시 중지될 수 있습니다. 무료 요금제는 무중단 운영을 보장하지 않습니다.
- PostgreSQL은 Supabase Transaction pooler를 사용하며 애플리케이션 풀 및 자동 prepared statement를 비활성화합니다. 소규모 시연의 쓰기 충돌을 방지하기 위해 트랜잭션 advisory lock을 사용합니다.
- 데이터베이스 초기화 이후 비밀번호를 변경하려면 Session pooler URI와 새 `MATHFLOW_DEMO_PASSWORD`로 `python -m app.rotate_demo_password`를 실행하고 Vercel API 환경변수도 같은 값으로 갱신하여 재배포합니다. 기존 공용 계정 세션은 폐기됩니다.
- 실서비스에는 학교별 데이터 격리, 교사 인증, 요청 제한, 운영 계정 분리, 백업 및 부하·보안 검증이 필요합니다.

## 공식 문서

- https://vercel.com/docs/frameworks/backend/fastapi
- https://vercel.com/docs/frameworks/frontend/vite
- https://vercel.com/docs/plans/hobby
- https://supabase.com/docs/guides/database/connecting-to-postgres
- https://supabase.com/docs/guides/platform/free-project-pausing

# 시스템 아키텍처

```mermaid
flowchart LR
    U[교사 / 학생 / 관리자] --> F[React + TypeScript / Vercel CDN]
    F -->|HTTPS JSON + Bearer| B[FastAPI / Vercel Functions]
    B --> A[인증 및 접근 권한]
    B --> G[학급·과제·채점·콘텐츠·게시판]
    B --> L[학습 분석·Knowledge Map·개인화 추천]
    A --> D[(Supabase PostgreSQL)]
    G --> D
    L --> D
```

| 모듈 | 책임 |
| --- | --- |
| `db.py`, `models.py` | PostgreSQL/SQLite 엔진 및 18개 ORM 모델 |
| `security.py` | PBKDF2 비밀번호 해시, 세션 토큰 해시, 역할 검사 |
| `main.py` | 학급, 과제, 평가, CMS API 및 자동 채점 |
| `community.py` | 가입, 회원 정보, 삭제 정책, 학급 게시판 |
| `learning_analytics.py` | 학급·개인·서비스 학습 데이터 집계 |
| `knowledge_map.py` | 방향성 비순환 그래프, 위상 정렬, 선수학습 탐색 및 배치 |
| `adaptive_learning.py` | 규칙 기반 추천, 교사 승인, 보충학습, 재평가 비교 |
| `init_postgres.py` | 별도 명령으로 전용 스키마 및 초기 데이터 생성 |
| `frontend/src/main.tsx` | 역할별 화면, API 통신, KaTeX, SVG 기반 시각화 |

## 데이터 정책

- 평가에 배부된 문항 버전과 제출 기록은 불변으로 유지합니다. 미사용 항목만 영구 삭제할 수 있습니다.
- 과제 자동저장은 revision을 비교해 오래된 저장 요청을 차단합니다. PostgreSQL 배포에서는 쓰기 트랜잭션을 advisory lock으로 직렬화합니다.
- 평가 정답률은 기간 내 학생별 최신 고유 문항을 기준으로 산출합니다. 자율 복습은 별도로 집계합니다. 고유 문항 3개 미만은 데이터 부족으로 표시합니다.
- Knowledge Map은 순환 참조를 금지하고 선수학습 관계를 탐색하여 지도 후보를 제시합니다.
- 보충학습은 교사의 승인 이후 배부되며, 재평가는 동일 개념·설정 난이도의 미노출 문항을 매칭합니다. 점수 변화는 관측치이며 인과적 학습 효과를 뜻하지 않습니다.

## 배포 구조

Frontend와 API는 Vercel의 별도 프로젝트로 배포합니다. `VITE_API_URL`로 API 주소를 구성하고 FastAPI CORS는 지정된 origin을 허용합니다. DB는 `mathflow` 스키마와 SQLAlchemy 서버측 연결만 사용합니다. PostgreSQL 초기화는 배포와 분리하며 함수 시작 시 스키마 변경이나 seed를 수행하지 않습니다. 로컬 SQLite 모드는 기존 DB와 호환됩니다.

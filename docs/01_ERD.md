# 데이터베이스 설계

PostgreSQL 18개 테이블 (`mathflow` 스키마); 로컬 SQLite는 동일 ORM 모델을 사용합니다. 실제 스키마 원본은 [`backend/app/models.py`](../backend/app/models.py)입니다.

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : authenticates
    USERS ||--o{ CLASSROOMS : teaches
    USERS ||--o{ ENROLLMENTS : joins
    CLASSROOMS ||--o{ ENROLLMENTS : contains
    CLASSROOMS ||--o{ ASSIGNMENTS : manages
    CONCEPTS ||--o{ PREREQUISITES : target
    CONCEPTS ||--o{ PREREQUISITES : prerequisite
    CONCEPTS ||--o{ QUESTION_VERSIONS : classifies
    QUESTIONS ||--|{ QUESTION_VERSIONS : versions
    ASSIGNMENTS ||--|{ ASSIGNMENT_ITEMS : contains
    QUESTION_VERSIONS ||--o{ ASSIGNMENT_ITEMS : snapshots
    ASSIGNMENTS ||--o{ ASSIGNMENT_RECIPIENTS : distributes
    USERS ||--o{ ASSIGNMENT_RECIPIENTS : receives
    ASSIGNMENT_RECIPIENTS ||--o{ ANSWERS : submits
    ASSIGNMENT_ITEMS ||--o{ ANSWERS : records
    ANSWERS ||--o{ PRACTICE_ATTEMPTS : source
    USERS ||--o{ PRACTICE_ATTEMPTS : practices
    QUESTION_VERSIONS ||--o{ PRACTICE_ATTEMPTS : target
    CLASSROOMS ||--o{ REMEDIATION_PLANS : manages
    USERS ||--o{ REMEDIATION_PLANS : learns
    CONCEPTS ||--o{ REMEDIATION_PLANS : targets
    ASSIGNMENT_RECIPIENTS ||--o{ REMEDIATION_PLANS : baseline
    ASSIGNMENTS ||--o| REMEDIATION_PLANS : supplement
    ASSIGNMENTS o|--o| REMEDIATION_PLANS : reassessment
    CLASSROOMS ||--o{ BOARD_POSTS : contains
    USERS ||--o{ BOARD_POSTS : writes
    BOARD_POSTS ||--o{ BOARD_COMMENTS : contains
    USERS ||--o{ BOARD_COMMENTS : writes
    MAP_LAYOUTS {
        string scope PK
        json positions
    }
    RETIRED_SEEDS {
        string key PK
    }
```

| 영역 | 테이블 | 역할 |
| --- | --- | --- |
| 계정 | users, sessions | 역할, 비밀번호 해시, 세션 토큰 해시 및 만료 |
| 수업 | classrooms, enrollments | 담당 교사와 소속 학생 |
| 교육과정 | concepts, prerequisites, map_layouts | 교육과정 메타데이터, DAG, 화면 위치 |
| 콘텐츠 | questions, question_versions, retired_seeds | 논리 문항, 불변 버전, 삭제 seed 기록 |
| 평가 | assignments, assignment_items, assignment_recipients, answers | 과제 및 배부, 응답, 점수와 revision |
| 복습 | practice_attempts | 오답 재풀이·유사 문항 연습 |
| 개인화 | remediation_plans | 진단 스냅샷, 사전 평가, 보충 및 재평가 연결 |
| 소통 | board_posts, board_comments | 학급 게시판 및 댓글 |

시간은 UTC ISO-8601 문자열로 저장합니다. 외래키, 유일 제약, 상태 및 범위 검사와 API 수준의 권한 검사를 적용합니다. PostgreSQL DDL 참고: [`schema.sql`](schema.sql). 실제 초기화는 `python -m app.init_postgres`를 사용합니다.

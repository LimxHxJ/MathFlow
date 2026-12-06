# MathFlow 데이터베이스 설계서 MF-DB-001
버전 0.4.0 | 2026-12-06 | SQLite / SQLAlchemy 2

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
```

## 테이블 명세
PK=기본키, FK=외래키, UQ=유일 제약. 별도 표시되지 않은 컬럼은 NOT NULL. 날짜/시간은 UTC ISO-8601 문자열로 저장(초 단위). 실제 스키마의 권위 있는 원본은 `backend/app/models.py`.

| 테이블 | 컬럼과 타입 | 제약 / 비고 |
|---|---|---|
| users | id INTEGER; username VARCHAR(80); name VARCHAR(80); role VARCHAR(20); password_hash VARCHAR(200) | PK id; UQ username; role=teacher/student/admin |
| sessions | token_hash VARCHAR(64); user_id INTEGER; expires_at VARCHAR(35) | PK token_hash; FK users.id; 토큰 원문 미저장; 8시간 만료 |
| classrooms | id INTEGER; teacher_id INTEGER; name VARCHAR(100); grade VARCHAR(30); archived BOOLEAN | PK id; FK users.id; archived 기본 false |
| enrollments | classroom_id INTEGER; student_id INTEGER | 복합 PK; FK classrooms.id, users.id; API에서 student 역할 확인 |
| concepts | id INTEGER; code VARCHAR(30); name VARCHAR(100); unit VARCHAR(100); course VARCHAR(80); grade VARCHAR(30) | PK id; UQ code |
| prerequisites | concept_id INTEGER; prerequisite_id INTEGER | 복합 PK; 양쪽 FK concepts.id; 자기 참조 금지; 초기 seed는 DAG; 향후 수정 시 순환 검증 필요 |
| questions | id INTEGER; active BOOLEAN; created_at VARCHAR(35) | PK id; active 기본 true; 비활성화는 이력 보존 |
| question_versions | id INTEGER; question_id INTEGER; version INTEGER; concept_id INTEGER; kind VARCHAR(20); prompt TEXT; options JSON; answer TEXT; explanation TEXT; difficulty INTEGER; source VARCHAR(200) | PK id; FK questions, concepts; UQ(question_id,version); 난이도 1~5; choice/numeric/boolean |
| assignments | id INTEGER; classroom_id INTEGER; title VARCHAR(150); due_at VARCHAR(35) NULL; status VARCHAR(20); created_at VARCHAR(35); published_at VARCHAR(35) NULL | PK id; FK classrooms; draft/published/archived |
| assignment_items | id INTEGER; assignment_id INTEGER; question_version_id INTEGER; position INTEGER | PK id; FK assignments, question_versions; UQ(assignment_id,position), UQ(assignment_id,question_version_id) |
| assignment_recipients | id INTEGER; assignment_id INTEGER; student_id INTEGER; status VARCHAR(20); submitted_at VARCHAR(35) NULL; score INTEGER NULL | PK id; FK assignments, users; UQ(assignment_id,student_id); assigned/in_progress/submitted; score=정답 문항 수 |
| answers | id INTEGER; recipient_id INTEGER; item_id INTEGER; response TEXT; is_correct BOOLEAN NULL; elapsed_seconds INTEGER | PK id; FK assignment_recipients, assignment_items; UQ(recipient_id,item_id); 시간>=0; 서버에서 과제-문항 일치 검증 |

## 운영 규칙
- 과제 생성 시 최신 문항 버전 ID를 확정한다. 관리자 수정 시 새 버전만 추가하고 기존 버전은 불변으로 유지한다.
- 배부 시 학생별 recipient 레코드를 생성하고, 배부 이후 신규 등록한 학생에게 자동 배부하지 않는다.
- 마감일은 UTC로 저장하며 미제출 마감은 조회 시 파생 상태로 표시한다.
- 최종 제출은 한 번만 허용하며, 미응답도 오답으로 기록한다. 점수는 정답 개수이며 비율은 별도 계산한다.
- 개념별 통계는 동일 학생·문항 ID의 최근 제출 기록만 사용한다. 교사 통계는 해당 학급 과제로 제한한다. 재평가 비교용 스냅샷/그룹 ID는 후속 설계에서 추가한다.
- 권한 검사는 API 계층에서 수행한다. SQLite FK 활성화 및 유일 제약을 적용한다.
- 현 단계는 create_all 기반 로컬 DB이며 스키마 변경 이력은 Alembic 도입 후 관리한다.

## v0.3 확장 컬럼 (12개 테이블 유지)
| 테이블 | 컬럼 | 설명 |
|---|---|---|
| concepts | school_level, subunit | 학교급과 소단원, 기존 grade/course/unit/name과 6단계 분류 |
| question_versions | intent, expected_seconds | 출제 의도, 예상 풀이시간(1~3600초) |
| question_versions | review_status, review_note, reviewed_at | 버전별 검수 상태 및 결과 기록 |
| question_versions | seed_key | 추가 데모 문항 식별, 유일 인덱스 |

기존 DB는 시작 시 컬럼을 추가하고 기존 버전을 승인 상태로 보존한다. 문항에 연결된 개념 분류는 수정 제한한다.

## v0.4 추가 (총 13개 테이블)
- `answers.bookmarked BOOLEAN NOT NULL DEFAULT 0`: 학생별 과제 문항 표시. 기존 답안에 기본 false.
- `practice_attempts`: id PK, student_id FK users, source_answer_id FK answers, question_version_id FK question_versions, mode retry/similar, status in_progress/submitted, response TEXT, is_correct nullable BOOLEAN, elapsed_seconds INTEGER, created_at, submitted_at nullable. 원래 답안/점수는 변경하지 않으며 평가 통계에서 제외.


## v0.7 추가: remediation_plans
```mermaid
erDiagram
    CLASSROOMS ||--o{ REMEDIATION_PLANS : contains
    USERS ||--o{ REMEDIATION_PLANS : learns
    CONCEPTS ||--o{ REMEDIATION_PLANS : targets
    ASSIGNMENT_RECIPIENTS ||--o{ REMEDIATION_PLANS : baseline
    ASSIGNMENTS ||--o| REMEDIATION_PLANS : supplement
    ASSIGNMENTS o|--o| REMEDIATION_PLANS : reassessment
    REMEDIATION_PLANS {
        int id PK
        int classroom_id FK
        int student_id FK
        int concept_id FK
        int baseline_recipient_id FK
        int practice_assignment_id FK,UK
        int reassessment_assignment_id FK,UK
        json snapshot
        bool cancelled
        string created_at
    }
```
재평가 과제 ID는 배부 전 null. 기존 13개 테이블 유지, 총 14개.

## v0.8 변경
`assignment_recipients.revision` INTEGER NOT NULL DEFAULT 0: 답안 임시저장/제출의 낙관적 동시성 검사를 위한 버전. 총 테이블 14개 유지.

## v0.9 신규 관계 및 테이블
```mermaid
erDiagram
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
`map_layouts.positions`는 교과별 개념 ID를 키로 좌표를 저장하고 관계 변경 시 초기화됩니다. `retired_seeds`는 삭제된 시드 문항의 재생성을 막습니다. 총 18개 테이블.

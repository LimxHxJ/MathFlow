# MathFlow REST API 명세 MF-API-001
v0.2.0 | Base URL: `http://127.0.0.1:8000/api/v1`

Swagger UI: `/docs` | OpenAPI JSON: `/openapi.json` (백엔드 실행 시 자동 생성)
JSON body 및 `Authorization: Bearer <access_token>` 사용. 공개 endpoint는 health/login 두 개. 기본 성공 200; 생성 201; 로그아웃 및 삭제 204. 오류 401 인증 실패, 403 역할 불일치, 404 소유/배정 대상 없음, 409 상태 충돌, 422 입력 검증 실패. `detail` 문자열 또는 Pydantic 검증 오류 배열 반환.

| Method | Endpoint | 역할 | 요청 / 응답 | Phase 2 연결 |
|---|---|---|---|---|
| GET | /health | 공개 | 상태 및 버전 | 운영 |
| POST | /auth/login | 공개 | username, password → access_token, token_type, user | COM-001/002 |
| GET | /auth/me | 전체 | 사용자 정보 | COM-003 |
| POST | /auth/logout | 전체 | 세션 폐기, 204 | COM-004 |
| GET | /concepts | 전체 | 개념과 선수 개념 ID 목록 | SYS-003/004 기반 |
| GET | /teacher/classes | 교사 | 소유 학급, 학생 수 | TCH-001/003 일부 |
| POST | /teacher/classes | 교사 | name, grade → 학급 | TCH-002 |
| GET | /teacher/classes/{cid}/students | 교사 | 소속 학생 | TCH-005 일부 |
| GET | /teacher/demo-students | 교사 | 전체 가입 학생 조회 (교사 전용, 선택적 username 정확 일치 검색; 학급 기존 학생은 UI에서 제외) | TCH-004 |
| POST | /teacher/classes/{cid}/students | 교사 | student_id → 등록 학생 | TCH-004 |
| GET | /questions | 교사/관리자 | 선택 query concept_id, difficulty → 문항 목록 | TCH-006 |
| POST | /admin/questions | 관리자 | QuestionInput → 새 문항 버전 | ADM-006 |
| PUT | /admin/questions/{qid} | 관리자 | QuestionInput → 새 버전 | ADM-007 |
| PATCH | /admin/questions/{qid}/deactivate | 관리자 | 비활성화 결과 | ADM-008 |
| GET | /teacher/assignments | 교사 | 담당 학급 과제 목록 | TCH-009 |
| POST | /teacher/assignments | 교사 | classroom_id, title, question_ids, due_at? → 초안 | TCH-007 |
| POST | /teacher/assignments/{aid}/publish | 교사 | student_ids? (null/생략=학급 전체) → 배부 과제 | TCH-008 |
| GET | /teacher/assignments/{aid} | 교사 | 과제, 문항, 학생별 제출 상태 및 점수 | TCH-009/010 일부 |
| GET | /student/assignments | 학생 | 배정 과제 목록 및 개인 상태 | STU-002 |
| GET | /student/assignments/{aid} | 학생 | 과제, 문항, 저장 답안, 제출 후 정답/해설 | STU-003/006/007 |
| PUT | /student/assignments/{aid}/draft | 학생 | answers 배열 → 임시저장 상태 | STU-004 |
| POST | /student/assignments/{aid}/submit | 학생 | answers 배열 → 점수, 전체 문항 수 | STU-005/SYS-001/002 |
| GET | /teacher/classes/{cid}/analytics | 교사 | 학생 수, 제출률, 학급/개념/학생별 정답률 | TCH-001/011 |
| GET | /student/analytics | 학생 | 전체 정답 수, 개념별 정답률 및 데이터 부족 상태 | STU-001/009, SYS-003 |

## 요청 예시
로그인:
```json
{"username":"teacher","password":"mathflow-demo"}
```
과제 생성:
```json
{"classroom_id":1,"title":"이차부등식 연습","question_ids":[11,12],"due_at":null}
```
`due_at`은 생략/NULL 또는 시간대가 포함된 ISO-8601 미래 일시. question_ids는 최신 문항 버전 선택 시 사용. 배부는 별도 호출.
```json
{"student_ids":[3]}
```
실제 student ID는 조회 결과 사용. 학급 전체 배부는 `{}`.

문항 생성:
```json
{"concept_id":3,"kind":"numeric","prompt":"$x^2-3x+2=0$의 두 근의 합은?","options":[],"answer":"3","explanation":"근과 계수의 관계에 의해 3이다.","difficulty":2,"source":"자체 제작"}
```
객관식 options는 `[{"id":"1","text":"선택지"}, ...]`, answer는 해당 ID. boolean은 `true`/`false` 문자열. 수치형은 Fraction으로 정확 비교.

학생 답안 임시저장/제출:
```json
{"answers":[{"item_id":1,"response":"1","elapsed_seconds":25}]}
```
item_id는 해당 과제 상세 응답에서 확인. 제출 전 정답/해설은 반환하지 않는다. 일부 답안 생략 시 이전 임시저장 답안을 보존하고, 없는 답안은 미응답 오답 처리. 제출 후 수정 불가.

## 다음 버전 API 후보 (미구현)
PATCH classroom/assignment 정책, 개별 학생 분석, concept DAG 편집, 추천 근거, 보충 과제 연결, 사전/사후 평가 비교, 문항별 통계, 감사 로그, 콘텐츠 검수. 경로와 스키마는 해당 버전 개발 전 확정.

## v0.2 운영 API 추가 (모두 교사 권한)

| Method | Endpoint | 요청 및 정책 |
|---|---|---|
| PUT | /teacher/classes/{cid} | name, grade; 활성 학급만 수정 |
| PATCH | /teacher/classes/{cid}/archive | 초안/진행 중 미제출 과제 없을 때만 보관 |
| PATCH | /teacher/classes/{cid}/restore | 학급 복원 |
| DELETE | /teacher/classes/{cid}/students/{sid} | 배정 이력 없는 학생만 등록 해제, 204 |
| PUT | /teacher/assignments/{aid} | AssignmentInput; 초안만 수정, 유지된 문항은 기존 버전 보존 |
| DELETE | /teacher/assignments/{aid} | v0.9: 초안 또는 답안·풀이·학습 계획 참조가 없는 과제 삭제, 204 |
| PATCH | /teacher/assignments/{aid}/due | due_at; 기존 마감이 있는 배부 과제만 미래로 연장 |
| PATCH | /teacher/assignments/{aid}/archive | 배부된 과제 종료, 제출 및 임시저장 차단, 기록 유지 |

총 27개 경로, 32개 작업. 비활성 문항이 포함된 초안은 배부할 수 없으며 해당 문항을 제거해야 합니다.

## v0.3 CMS 추가 API (공통 접두사 /api/v1)
| 메서드 | 경로 | 요청 | 권한 |
|---|---|---|---|
| POST | /admin/concepts | code,name,school_level,grade,course,unit,subunit | admin |
| PUT | /admin/concepts/{cid} | 동일, 코드 변경 금지, 문항 연결 시 409 | admin |
| GET | /admin/questions/{qid}/versions | 없음 | admin |
| PATCH | /admin/questions/{qid}/review | action: submit/approve/reject, version, note | admin |
| PATCH | /admin/questions/{qid}/activate | 없음, 최신 버전 승인 필요 | admin |
| POST | /admin/questions/import-csv | content: UTF-8 CSV 문자열, commit: boolean (기본 false) | admin |
| GET | /admin/question-analytics | 없음 | admin |

기존 문항 등록 및 수정 API는 intent(선택, 최대 1000자), expected_seconds(1~3600, 기본 60)를 추가로 받으며 새 버전은 draft. 교사 GET /questions는 최신 승인·활성 문항만 반환. 검수 요청은 최신 버전만 가능하며 잘못된 상태 전이는 409. 반려 사유 미입력 422. CSV는 total, valid, errors[{row,message}], inserted를 반환하고 오류가 있으면 전체 미등록. 통계는 버전별 assignment_count, attempts, correct, accuracy, avg_seconds를 반환하며 응답이 없으면 정답률과 평균 시간 null. 정확한 OpenAPI는 openapi.json 참조.

## v0.4 학습 및 평가 API (공통 접두사 /api/v1)
| 메서드 | 경로 | 요청/응답 |
|---|---|---|
| GET | /student/review | 본인 제출 오답, 개념, 과제, 원래 문항, 최신 완료 재풀이 성공 여부 및 복습 횟수 |
| POST | /student/practice | source_answer_id, mode: retry/similar; 201, 진행 중 시 기존 연습 반환 |
| GET | /student/practice/{pid} | 본인 연습 상세, 제출 전 정답·해설 제외 |
| POST | /student/practice/{pid}/submit | response, elapsed_seconds; 채점 결과, 중복 제출 409 |
| GET | /student/history | 본인 완료 평가·복습 기록, 유형/정답 수/전체/시간/제출 시각 |

기존 PUT draft 및 POST submit의 answers 배열에 선택적 `bookmarked: boolean` 추가. 생략하면 기존 값 유지. 학생 과제 상세에 bookmarked 추가, 제출 완료 문항에 answer_id 추가. 학생 본인 외 복습 접근 404, 타 역할 403. 정규 평가와 복습 통계 분리. 유사 문항이 없으면 409. 전체 명세는 openapi.json 참조.

## v0.5 학습 분석 (신규 3개)
공통 query: `start=YYYY-MM-DD`, `end=YYYY-MM-DD` (선택, KST 포함 범위). 시작일이 종료일 이후이면 422.

| Method | Path (prefix /api/v1) | 권한 / 범위 |
|---|---|---|
| GET | `/teacher/classes/{cid}/learning-report` | 담당 교사, 해당 학급의 평가와 연결된 복습. `student_id` 선택 시 학급 소속 학생만 조회, 404 검증. |
| GET | `/student/learning-report` | 학생 본인만. |
| GET | `/admin/learning-kpi` | 관리자, 전체 집계만 (개인/과제/문항 상세 제외). |

공통 응답: `period`, `assessment`(고유 문항별 최신), `assessment_events`(모든 평가), `practice`, `participation`, `activity`, `concepts`, `students`, `support`, `trend`, `assignments`, `difficulty`, `items`. `items`는 교사 학급 전체 조회만 포함. 각 통계 객체는 `total`, `correct`, `accuracy`(0~100 또는 null), `timed_count`, `avg_seconds`(또는 null), `elapsed_seconds`, `blank_count` 포함. `students`는 학생별 `concepts`와 `practice` 및 참여도 포함. `items.options`는 선택지 ID, 텍스트, 정답 여부, 응답 횟수. 참여도는 `assigned`, `submitted`, `submission_rate`, `in_progress`, `not_started`.

지표 정의 및 예외: [v0.5 운영 정책](08_v0.5_release.md).

## v0.6 Knowledge Map (신규 4개)
| Method | Path (prefix /api/v1) | 권한 / 범위 |
|---|---|---|
| GET | `/admin/knowledge-map` | 관리자, 관계도만 |
| PUT | `/admin/concepts/{cid}/prerequisites` | 관리자, 직접 선수 목록 교체 |
| GET | `/student/knowledge-map` | 학생 본인 평가 |
| GET | `/teacher/classes/{cid}/students/{sid}/knowledge-map` | 담당 교사의 해당 학급 및 소속 학생 평가 |

PUT 요청: `{"prerequisite_ids":[1,2]}`. 빈 목록은 모든 직접 연결 제거. 중복/자기 참조/미존재 선수/순환 422. 대상 미존재 404. 조회 결과와 동일한 그래프 응답. 학생/교사 조회는 `start`, `end` (YYYY-MM-DD, KST 포함 범위) 지원.
응답 `nodes`(개념 ID, 코드, 이름, 교과, 학년, 학교급, 대단원, 소단원, depth, prerequisites, total, correct, accuracy, state), `edges`(source: 선수, target: 후속), `order`(위상 정렬), `diagnoses`(concept_id, state, candidates, steps, reason), `policy`. 후보/단계는 concept_id, name, state, total, correct, accuracy, path, action, reason. 관리자 조회는 평가 수치 없음(0/null), diagnoses 빈 배열. 상세 정책은 `09_v0.6_release.md`.


## v0.7 Adaptive Learning (신규 7개)
상세 경로, 요청 형식, 권한 및 응답 정책은 [10_v0.7_release.md](10_v0.7_release.md) 참고. 실제 OpenAPI: openapi.json.

## v0.8 기존 API 개선 (신규 경로 없음)
`GET /student/assignments/{aid}` 상세 및 `PUT /student/assignments/{aid}/draft`, `POST /student/assignments/{aid}/submit` 성공 응답에 `revision` 추가. 두 변경 요청의 body에 선택적 `revision` 정수(0 이상)를 전달. 오래된 revision이면 HTTP 409; 서버 저장 상태 유지. 기존 요청의 호환을 위해 생략 가능. `POST /teacher/assignments/{aid}/publish`에서 초안의 문항 버전이 최신 승인 버전과 다르면 409. `PUT /teacher/assignments/{aid}`로 갱신 후 배부. `/health`에 시연 환경 `showcase` boolean 추가. API 작업 수 58개 유지.

## v0.9 추가 API
14개 신규 작업, 기존 삭제 및 학생 검색 API 변경. 전체 72개 API 작업. [릴리스 명세](12_v0.9_release.md) 및 [OpenAPI](openapi.json) 참고.

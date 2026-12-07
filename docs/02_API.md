# REST API

Base path: `/api/v1`. 실행 중인 API의 Swagger UI: `/docs`, OpenAPI: `/openapi.json`. 전체 경로, 요청·응답 모델은 [OpenAPI 명세](openapi.json)를 참고합니다.

| 영역 | 대표 경로 | 권한 |
| --- | --- | --- |
| 상태 및 인증 | `/health`, `/auth/login`, `/auth/register`, `/auth/me`, `/auth/profile` | 공개 또는 인증 사용자 |
| 학급 관리 | `/teacher/classes`, `/teacher/demo-students` | 교사 |
| 문항은행 | `/questions`, `/admin/questions`, `/admin/concepts` | 교사·관리자 (편집은 관리자) |
| 과제 관리 | `/teacher/assignments`, `/student/assignments` | 교사·학생 |
| 학습 분석 | `/teacher/classes/{cid}/learning-report`, `/student/learning-report` | 해당 교사·학생 |
| 개념 관계도 | `/admin/knowledge-map`, `/student/knowledge-map` | 관리자·학생 |
| 맞춤형 학습 | `/teacher/classes/{cid}/students/{sid}/remediation-plans`, `/student/remediation-plans` | 교사·학생 |
| 학급 게시판 | 학급별 게시글 및 댓글 API | 학급 구성원 |

JSON 및 `Authorization: Bearer <access_token>`을 사용합니다. 주요 응답 코드는 200(성공), 201(생성), 204(삭제/로그아웃), 401(인증 실패), 403(권한 부족), 404(대상 없음), 409(상태 충돌), 422(입력 검증), 503(DB 연결/초기화 실패)입니다. 배포 환경의 회원가입은 초대 코드가 필요합니다.

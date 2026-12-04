# step_user_mysql — FastAPI + MySQL 회원 관리

SQLAlchemy 없이 **PyMySQL**로 MySQL에 직접 SQL을 실행하는 회원 관리 실습입니다.
회원가입 / 조회 / 비밀번호 수정 / 회원 탈퇴를 **JSON API**와 **HTML 화면**으로 제공하고, 비밀번호는 **bcrypt 해시**로 저장합니다.

## 폴더 구조

```
step_user_mysql/
├── 회원관리_MySQL_수업교안.md   수업 교안 (전체 설명)
├── sql/schema.sql              DB·테이블 생성 + 데이터 확인 SQL
├── postman/                    Postman 컬렉션 (API 테스트용)
└── student/
    ├── v1/   main.py 한 파일로 구현
    └── v2/   역할별로 분리한 실무형 구조
        ├── main.py             앱 생성 + 라우터 등록
        ├── app/
        │   ├── config.py       DB 접속 설정 (환경변수)
        │   ├── database.py     DB 연결, get_db 의존성, 테이블 생성
        │   ├── schemas.py      Pydantic 모델
        │   ├── security.py     bcrypt
        │   ├── crud.py         SQL 함수
        │   ├── services.py     업무 규칙
        │   └── routers/        api_users.py(JSON API), pages.py(HTML 화면)
        └── templates/          Jinja2 HTML
```

## 기능과 주소

| 기능 | JSON API | HTML 화면 |
| --- | --- | --- |
| 회원가입 | `POST /api/users` | `GET/POST /signup` |
| 목록 조회 | `GET /api/users` | `GET /` |
| 상세 조회 | `GET /api/users/{user_id}` | `GET /users/{user_id}` |
| 비밀번호 수정 | `PUT /api/users/{user_id}/password` | `POST /users/{user_id}/password` |
| 회원 탈퇴 | `DELETE /api/users/{user_id}` | `POST /users/{user_id}/delete` |

## 실행 방법

1. MySQL 서버를 실행합니다.
2. 의존성을 설치합니다.
   ```
   pip install -r requirements.txt
   ```
3. DB 비밀번호를 설정합니다. (기본값은 `1234`)
   - v1: `main.py`의 `DB_CONFIG`에서 `password`를 수정
   - v2: 환경변수 `DB_PASSWORD`로 설정 (PowerShell: `$env:DB_PASSWORD="내비밀번호"`). 설정 항목은 `.env.example` 참고
4. 서버를 실행합니다. (각 버전 폴더 `v1/` 또는 `v2/`에서)
   ```
   uvicorn main:app --reload
   ```
5. 브라우저에서 `http://127.0.0.1:8000/` (API 문서는 `/docs`)에 접속합니다.

서버가 시작될 때 DB와 `user` 테이블이 자동으로 만들어집니다. (v1은 `fastapi_db1`, v2는 `fastapi_db`)

> `student/v1`은 TODO 주석이 있는 학생용 템플릿이며, 현재는 완성된 상태입니다.

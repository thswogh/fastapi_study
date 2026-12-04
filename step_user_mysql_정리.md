# FastAPI + MySQL 회원 관리 — 개념 · 실습 · 전체 코드 정리

> `step_user_mysql/` 폴더의 실습 내용을 한 문서로 정리한 노트입니다.
> 자세한 수업 교안은 [step_user_mysql/회원관리_MySQL_수업교안.md](step_user_mysql/회원관리_MySQL_수업교안.md), 실행 방법은 [step_user_mysql/README.md](step_user_mysql/README.md)를 참고하세요.

## 목차

1. [실습 개요](#1-실습-개요)
2. [알아야 할 개념](#2-알아야-할-개념)
3. [실습 내용 (v1 → v2)](#3-실습-내용-v1--v2)
4. [전체 코드 — v2 (실무형 구조)](#4-전체-코드--v2-실무형-구조)
5. [전체 코드 — v1 (main.py 한 파일)](#5-전체-코드--v1-mainpy-한-파일)
6. [DB · 테스트 · 자주 나는 에러](#6-db--테스트--자주-나는-에러)
7. [복습 과제](#7-복습-과제)

---

## 1. 실습 개요

**목표:** SQLAlchemy 없이 **PyMySQL**로 MySQL에 직접 SQL을 실행하는 회원 관리 앱을 만든다.
회원가입 / 조회 / 비밀번호 수정 / 회원 탈퇴를 **JSON API**와 **HTML 화면** 두 가지로 제공하고, 비밀번호는 **bcrypt 해시**로 저장한다.

### 기능과 주소

| 기능 | JSON API (Postman) | HTML 화면 (브라우저) |
| --- | --- | --- |
| 회원가입 | `POST /api/users` | `GET /signup` → `POST /signup` |
| 목록 조회 | `GET /api/users` | `GET /` |
| 상세 조회 | `GET /api/users/{user_id}` | `GET /users/{user_id}` |
| 비밀번호 수정 | `PUT /api/users/{user_id}/password` | `POST /users/{user_id}/password` |
| 회원 탈퇴 | `DELETE /api/users/{user_id}` | `POST /users/{user_id}/delete` |

### 입력 규칙과 상태 코드

| 항목 | 규칙 | 위반 시 |
| --- | --- | --- |
| 이름 | 1~50자 | 422 |
| 휴대폰 | `^010-\d{4}-\d{4}$` (예: 010-1234-5678) | 422 |
| 비밀번호 | 8~20자 | 422 |
| 휴대폰 중복 | 같은 번호로 가입 불가 (DB UNIQUE) | 409 |
| 본인 확인 | 수정·탈퇴 시 비밀번호 일치 | 401 |
| 없는 회원 | - | 404 |
| 새 비밀번호가 현재와 같음 | - | 400 |

### 폴더 구조

```
step_user_mysql/
├── 회원관리_MySQL_수업교안.md
├── sql/schema.sql
├── postman/회원관리_API.postman_collection.json
└── student/
    ├── v1/                 main.py 한 파일 + templates/
    └── v2/                 역할별로 분리한 구조
        ├── main.py
        ├── app/
        │   ├── config.py · database.py · schemas.py
        │   ├── security.py · crud.py · services.py
        │   └── routers/  api_users.py · pages.py
        └── templates/      base / index / signup / detail
```

---

## 2. 알아야 할 개념

### 2-1. PyMySQL — 파이썬에서 SQL 직접 실행

```python
import pymysql

conn = pymysql.connect(
    host="127.0.0.1", port=3306,
    user="root", password="1234",
    database="fastapi_db", charset="utf8mb4",
    cursorclass=pymysql.cursors.DictCursor,   # 결과를 dict로 받기
)

with conn:                                     # 블록이 끝나면 연결 자동 종료
    with conn.cursor() as cur:
        cur.execute("SELECT id, name FROM user WHERE id = %s", (1,))
        row = cur.fetchone()                   # {"id": 1, "name": "홍길동"} 또는 None
```

| 메서드 | 의미 |
| --- | --- |
| `conn.cursor()` | SQL을 실행할 커서 생성 |
| `cur.execute(sql, 값튜플)` | SQL 실행 |
| `cur.fetchone()` / `cur.fetchall()` | 결과 1행(없으면 None) / 전체(리스트) |
| `cur.lastrowid` | 방금 INSERT한 행의 AUTO_INCREMENT id |
| `conn.commit()` | INSERT/UPDATE/DELETE를 DB에 **확정 반영** |
| `conn.rollback()` | 반영 전 작업 취소 |

- **commit을 빼먹으면** 에러 없이 실행되지만 DB에 저장되지 않는다.
- **DictCursor를 빼면** 결과가 튜플이라 `row["name"]`을 쓸 수 없다.
- `charset="utf8mb4"`는 한글·이모지 저장에 필요하다.

### 2-2. SQL 인젝션 방지 — 값은 항상 `%s`

```python
# ❌ 문자열을 직접 이어 붙이기 — phone에 ' OR '1'='1 을 넣으면 모든 회원이 조회됨
cur.execute(f"SELECT * FROM user WHERE phone = '{phone}'")

# ✅ %s 자리표시자 + 값은 튜플로 따로 전달
cur.execute("SELECT * FROM user WHERE phone = %s", (phone,))
```

- `%s`는 문자열 포맷이 아니라 PyMySQL이 값을 안전하게 처리하는 자리다. 숫자도 `%s`를 쓴다.
- 값이 1개여도 `(user_id,)`처럼 **쉼표**를 붙여야 튜플이 된다.

### 2-3. 정규표현식으로 휴대폰 검증

```python
PHONE_PATTERN = r"^010-\d{4}-\d{4}$"
```

| 기호 | 의미 |
| --- | --- |
| `^` / `$` | 문자열의 시작 / 끝 (앞뒤로 다른 글자 금지) |
| `010-` | 글자 그대로 "010-" |
| `\d{4}` | 숫자 4개 |

서버에서는 Pydantic `Field(pattern=...)`로, 브라우저에서는 `<input pattern="...">`로 **이중 검증**한다. 브라우저 검증만으로는 부족하다(Postman·curl은 브라우저를 거치지 않으므로).

### 2-4. bcrypt — 비밀번호 해시

```python
import bcrypt

hashed = bcrypt.hashpw("pass1234".encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
bcrypt.checkpw("pass1234".encode("utf-8"), hashed.encode("utf-8"))   # True
```

- **해시**: 되돌릴 수 없는 단방향 변환. DB가 유출돼도 원래 비밀번호를 알 수 없다. (암호화는 복호화 가능, 해시는 불가능)
- **salt**: `gensalt()`가 매번 무작위 값을 섞어서 같은 비밀번호도 해시가 매번 다르다.
- 그래서 비교는 "다시 해시해서 비교"가 아니라 **`checkpw`**로 한다.
- bcrypt는 `bytes`를 다루므로 `encode` / `decode`가 필요하다.
- 비밀번호가 72바이트를 넘으면 에러가 나므로 최대 20자로 제한한다.

### 2-5. Pydantic — 요청 검증과 응답 형식

- `BaseModel` + `Field(min_length=, max_length=, pattern=)`로 요청 바디를 검증한다. 위반하면 FastAPI가 자동으로 **422**를 반환한다.
- **`response_model=UserOut`**: `UserOut`에는 password 필드가 없으므로 응답에서 비밀번호가 자동으로 빠진다.
- HTML 폼은 FastAPI가 자동 검증하지 않으므로 `UserCreate(...)`를 직접 만들면서 검증을 실행하고, `ValidationError`를 잡아 한글 메시지로 보여준다.

### 2-6. 업무 로직과 예외 → 상태 코드

| 상황 | 처리 |
| --- | --- |
| 휴대폰 중복 가입 | DB UNIQUE 위반 `pymysql.err.IntegrityError` → **409** |
| 비밀번호 불일치 | **401** |
| 없는 회원 | **404** |
| 새 비밀번호 == 현재 비밀번호 | **400** |

`raise HTTPException(status_code=..., detail="...")`로 던지면 API는 JSON 에러로, HTML 화면은 `except HTTPException`으로 받아 화면에 메시지로 보여준다. 그래서 **업무 로직 함수 하나를 API와 화면이 함께 쓴다.**

### 2-7. HTML 폼과 PRG 패턴

- HTML `<form>`은 **GET/POST만** 보낼 수 있다 → 수정·삭제도 POST + 별도 주소(`/password`, `/delete`).
- 폼 데이터는 `Form(...)`으로 받는다(`python-multipart` 필요). input의 `name` 속성 = 함수 매개변수 이름.
- 처리 성공 후에는 `RedirectResponse(주소, status_code=303)` — POST 후 GET으로 이동시켜 새로고침해도 **중복 전송이 안 된다** (Post-Redirect-Get).
- 안내 메시지는 `/?msg=signup` 같은 쿼리로 넘기고 `MESSAGES` 딕셔너리로 문구를 바꿔 보여준다.
- 템플릿은 `Jinja2Templates(directory="templates")`, 응답은 `templates.TemplateResponse(request, "index.html", {...})`.

### 2-8. lifespan — 서버 시작 시 1회 실행

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()      # 서버가 켜질 때 1번: DB·테이블 생성
    yield          # (yield 이후는 서버 종료 시 실행)

app = FastAPI(lifespan=lifespan)
```

`init_db()`는 DB가 아직 없을 수 있으므로 **database 없이 접속 → `CREATE DATABASE IF NOT EXISTS` → database 지정 접속 → `CREATE TABLE IF NOT EXISTS`** 순서로 실행한다.

### 2-9. v2에서 새로 나오는 개념

| 개념 | 핵심 |
| --- | --- |
| **설정 분리** (`config.py`) | `os.getenv("이름", "기본값")` — 비밀번호를 코드에서 분리하고 환경변수로 덮어쓰기 가능 |
| **의존성 주입** (`Depends(get_db)`) | 요청마다 FastAPI가 `get_db()`를 실행해 `conn`을 넣어 주고, 응답이 끝나면 `finally`에서 연결을 닫는다. v1은 함수마다 연결을 열고 닫았지만 v2는 **요청 1번에 연결 1개**를 공유 |
| **yield 의존성** | `yield conn` 앞은 준비, `finally`는 정리. `return`이 아니라 `yield`를 써야 정리가 가능 |
| **APIRouter** | `@app.get` 대신 `router = APIRouter()` + `@router.get`, `main.py`에서 `app.include_router(router)`로 합침 |
| `prefix` / `tags` | 모든 경로 앞에 자동으로 붙는 주소 / `/docs`에서 묶어 보여줄 그룹 이름 |
| `include_in_schema=False` | 화면용 경로를 `/docs` 문서에서 숨김 |
| **계층 분리** | `crud`(SQL만) / `services`(규칙 판단) / `routers`(요청·응답) / `schemas`(검증) / `security`(해시) |
| **트랜잭션 정리** | 실패한 작업은 `conn.rollback()`으로 취소해 연결을 깨끗한 상태로 되돌림 |

---

## 3. 실습 내용 (v1 → v2)

### v1 — main.py 한 파일 (STEP 순서)

| STEP | 내용 | 확인 방법 |
| --- | --- | --- |
| 1 | DB 접속 정보 `DB_CONFIG`, `get_connection()` | - |
| 2 | `CREATE_USER_TABLE`, `init_db()`, `lifespan` | 서버 실행 → Workbench에서 `SHOW TABLES;` |
| 3 | `hash_password`, `verify_password` | - |
| 4 | Pydantic 모델 4개 (`UserCreate`, `UserOut`, `PasswordUpdate`, `UserDelete`) | - |
| 5 | DB 함수 6개 (`db_create_user` … `db_delete_user`) | - |
| 6 | 업무 로직 4개 (`signup`, `check_password`, `change_password`, `withdraw`) | - |
| 7 | JSON API 5개 | Postman 테스트 → `SELECT * FROM user;` |
| 8 | HTML 화면 (목록·가입·상세·비밀번호 수정·탈퇴) | 브라우저 `http://127.0.0.1:8000/` |

### v2 — 역할별로 파일 나누기 (① → ⑧ → main.py)

| v1 STEP | v2 파일 | 바뀌는 점 |
| --- | --- | --- |
| STEP 1 DB 접속 정보 | `config.py` + `database.py` | 환경변수 사용, `get_db` 추가 |
| STEP 2 테이블 생성 | `database.py` + `main.py`(lifespan) | `get_connection(with_db=False)` |
| STEP 3 bcrypt | `security.py` | 그대로 이동 |
| STEP 4 Pydantic | `schemas.py` | `MessageOut` 추가 |
| STEP 5 DB 함수 | `crud.py` | `db_` 접두어 제거, 첫 매개변수 `conn`, `with get_connection()` 삭제 |
| STEP 6 업무 로직 | `services.py` | `conn` 전달, `get_user_or_404` 추가, 중복 시 `rollback` |
| STEP 7 JSON API | `routers/api_users.py` | `APIRouter(prefix="/api/users")`, `Depends(get_db)` |
| STEP 8 HTML 화면 | `routers/pages.py` | `render_detail(request, conn, user_id, ...)` |
| - | `main.py` | `init_db()` 호출, `include_router` 2개 |

**v1 → v2 변환 예 (crud)**

```python
# v1                                              # v2
def db_get_user(user_id):                         def get_user(conn, user_id):
    with get_connection() as conn:                    with conn.cursor() as cur:
        with conn.cursor() as cur:                        cur.execute(...)
            cur.execute(...)                              return cur.fetchone()
            return cur.fetchone()
```

**실행**

```bash
pip install -r requirements.txt
cd step_user_mysql/student/v2        # ⚠ main.py가 있는 폴더에서 실행
uvicorn main:app --reload            # 브라우저: http://127.0.0.1:8000/ , API 문서: /docs
```

- DB 비밀번호: v1은 `main.py`의 `DB_CONFIG`, v2는 환경변수 `DB_PASSWORD` (PowerShell: `$env:DB_PASSWORD="내비밀번호"`). 기본값은 `1234`.
- v1은 DB `fastapi_db1`, v2는 `fastapi_db`를 사용한다.
- v1과 v2는 같은 Postman 컬렉션·같은 브라우저 테스트로 **결과가 동일**해야 한다.

---

## 4. 전체 코드 — v2 (실무형 구조)

> 위치: `step_user_mysql/student/v2/` — 아래 순서(① → ⑧ → main.py)가 작성 순서와 같다.


### 4-1. config.py (① DB 접속 설정)

`v2/app/config.py`

```python
# =====================================================================
#  ① config.py — DB 접속 정보
# =====================================================================
#  비밀번호 같은 설정값은 코드와 분리하는 것이 실무 원칙입니다.
#  os.getenv("이름", "기본값") → 환경변수가 있으면 그 값, 없으면 기본값
#    (PowerShell에서 환경변수 설정 예)  $env:DB_PASSWORD="mypassword"
# =====================================================================
import os

# TODO 1-1: 아래 5개 설정을 os.getenv로 작성하세요.
#   DB_HOST     기본값 "127.0.0.1"
#   DB_PORT     기본값 "3306"   ← 문자열로 들어오므로 int(...)로 감싸기
#   DB_USER     기본값 "root"
#   DB_PASSWORD 기본값 본인 MySQL 비밀번호
#   DB_NAME     기본값 "fastapi_db"
#
#   예) DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_HOST   =   os.getenv("DB_HOST", "127.0.0.1")
DB_PORT    =  int(os.getenv("DB_PORT","3306"))
DB_USER     = os.getenv("DB_USER","root")
DB_PASSWORD=  os.getenv("DB_PASSWORD", "1234")   # ← 본인 MySQL 비밀번호 (환경변수로 덮어쓰기 가능)
DB_NAME    = os.getenv("DB_NAME","fastapi_db")
```

### 4-2. database.py (② DB 연결 · get_db · 테이블 생성)

`v2/app/database.py`

```python
# =====================================================================
#  ② database.py — DB 연결 / get_db 의존성 / 테이블 생성
# =====================================================================
import pymysql

from app import config


def get_connection(with_db: bool = True):
    return pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME if with_db else None,   # DB 생성 전에는 None으로 접속
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def get_db():
    # FastAPI 의존성: 요청마다 연결을 열어 라우터 함수에 넘겨주고, 응답 후 닫음
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


CREATE_USER_TABLE = """
CREATE TABLE IF NOT EXISTS user (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(50)  NOT NULL,
    phone      VARCHAR(13)  NOT NULL UNIQUE,
    password   VARCHAR(255) NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
)
"""


def init_db():
    # ① DB 만들기: database 없이 접속 (아직 DB가 없을 수 있으므로)
    with get_connection(with_db=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS {config.DB_NAME} "
                "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.commit()

    # ② 테이블 만들기: 이제 DB가 있으므로 database를 지정해서 접속
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(CREATE_USER_TABLE)
        conn.commit()
```

### 4-3. schemas.py (③ Pydantic 모델)

`v2/app/schemas.py`

```python
# =====================================================================
#  ③ schemas.py — Pydantic 모델 (요청 검증 / 응답 형식)
# =====================================================================
from datetime import datetime

from pydantic import BaseModel, Field

PHONE_PATTERN = r"^010-\d{4}-\d{4}$"


class UserCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50, examples=["홍길동"])
    phone: str = Field(..., pattern=PHONE_PATTERN, examples=["010-1234-5678"])
    password: str = Field(..., min_length=8, max_length=20, examples=["pass1234"])


class UserOut(BaseModel):
    id: int
    name: str
    phone: str
    created_at: datetime


class PasswordUpdate(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=20)


class UserDelete(BaseModel):
    password: str


class MessageOut(BaseModel):
    message: str
```

### 4-4. security.py (④ bcrypt)

`v2/app/security.py`

```python
# =====================================================================
#  ④ security.py — bcrypt 비밀번호 해시
# =====================================================================
import bcrypt


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
```

### 4-5. crud.py (⑤ SQL 함수)

`v2/app/crud.py`

```python
# =====================================================================
#  ⑤ crud.py — SQL 실행 함수 (DB 작업만 담당)
# =====================================================================
#  연결(conn)은 get_db가 열고 닫으므로 여기서는 닫지 않습니다.
# =====================================================================


def create_user(conn, name: str, phone: str, hashed_pw: str) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO user (name, phone, password) VALUES (%s, %s, %s)",
            (name, phone, hashed_pw),
        )
        new_id = cur.lastrowid   # 방금 생성된 id
    conn.commit()
    return new_id


def get_users(conn) -> list:
    with conn.cursor() as cur:
        cur.execute("SELECT id, name, phone, created_at FROM user ORDER BY id DESC")
        return cur.fetchall()


def get_user(conn, user_id: int):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, name, phone, created_at FROM user WHERE id = %s",
            (user_id,),
        )
        return cur.fetchone()


def get_password_hash(conn, user_id: int):
    with conn.cursor() as cur:
        cur.execute("SELECT password FROM user WHERE id = %s", (user_id,))
        row = cur.fetchone()
    return row["password"] if row else None


def update_password(conn, user_id: int, hashed_pw: str) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE user SET password = %s WHERE id = %s",
            (hashed_pw, user_id),
        )
    conn.commit()


def delete_user(conn, user_id: int) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM user WHERE id = %s", (user_id,))
    conn.commit()
```

### 4-6. services.py (⑥ 업무 규칙)

`v2/app/services.py`

```python
# =====================================================================
#  ⑥ services.py — 업무 규칙 (API와 HTML 화면이 함께 사용)
# =====================================================================
#  crud.py는 "SQL만", services.py는 "규칙 판단(중복, 본인 확인 등)"을 담당합니다.
# =====================================================================
import pymysql
from fastapi import HTTPException

from app import crud
from app.schemas import UserCreate
from app.security import hash_password, verify_password


def signup(conn, data: UserCreate) -> int:
    try:
        return crud.create_user(conn, data.name, data.phone, hash_password(data.password))
    except pymysql.err.IntegrityError:
        conn.rollback()   # 실패한 작업을 취소해서 연결을 깨끗한 상태로 되돌림
        raise HTTPException(status_code=409, detail="이미 가입된 휴대폰 번호입니다.")


def get_user_or_404(conn, user_id: int) -> dict:
    user = crud.get_user(conn, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="회원을 찾을 수 없습니다.")
    return user


def check_password(conn, user_id: int, password: str) -> None:
    hashed = crud.get_password_hash(conn, user_id)
    if hashed is None:
        raise HTTPException(status_code=404, detail="회원을 찾을 수 없습니다.")
    if not verify_password(password, hashed):
        raise HTTPException(status_code=401, detail="비밀번호가 일치하지 않습니다.")


def change_password(conn, user_id: int, current_pw: str, new_pw: str) -> None:
    check_password(conn, user_id, current_pw)
    if current_pw == new_pw:
        raise HTTPException(status_code=400, detail="새 비밀번호가 현재 비밀번호와 같습니다.")
    crud.update_password(conn, user_id, hash_password(new_pw))


def withdraw(conn, user_id: int, password: str) -> None:
    check_password(conn, user_id, password)
    crud.delete_user(conn, user_id)
```

### 4-7. routers/api_users.py (⑦ JSON API)

`v2/app/routers/api_users.py`

```python
# =====================================================================
#  ⑦ routers/api_users.py — JSON API (Postman으로 테스트)
# =====================================================================
#  📌 APIRouter
#     router = APIRouter(prefix="/api/users", tags=["회원 API"])
#     - prefix : 아래 모든 경로 앞에 "/api/users"가 자동으로 붙음
#                @router.get("")          → GET /api/users
#                @router.get("/{user_id}") → GET /api/users/{user_id}
#     - tags   : /docs 문서에서 묶어서 보여줄 그룹 이름
#
#  📌 Depends(get_db)
#     def api_get_users(conn=Depends(get_db)):
#     → 요청이 오면 FastAPI가 get_db()를 실행해 conn을 넣어 주고,
#       응답이 끝나면 get_db의 finally에서 연결을 닫습니다.
#
#  📌 만들 API (v1 STEP 7과 동일)
#  | 함수 이름            | 데코레이터                                                   | 매개변수
#  | api_signup           | @router.post("", response_model=UserOut, status_code=201)   | user: UserCreate
#  | api_get_users        | @router.get("", response_model=List[UserOut])               | -
#  | api_get_user         | @router.get("/{user_id}", response_model=UserOut)           | user_id: int
#  | api_change_password  | @router.put("/{user_id}/password", response_model=MessageOut) | user_id, body: PasswordUpdate
#  | api_withdraw         | @router.delete("/{user_id}", response_model=MessageOut)     | user_id, body: UserDelete
#  ※ 모든 함수의 마지막 매개변수: conn=Depends(get_db)
#  ※ summary="회원가입" 처럼 summary를 넣으면 /docs에 한글 제목이 표시됩니다.
# =====================================================================
from typing import List

from fastapi import APIRouter, Depends

from app import crud, services
from app.database import get_db
from app.schemas import MessageOut, PasswordUpdate, UserCreate, UserDelete, UserOut

router = APIRouter(prefix="/api/users", tags=["회원 API"])


@router.post("", response_model=UserOut, status_code=201, summary="회원가입")
def api_signup(user: UserCreate, conn=Depends(get_db)):
    new_id = services.signup(conn, user)
    return crud.get_user(conn, new_id)


@router.get("", response_model=List[UserOut], summary="회원 목록 조회")
def api_get_users(conn=Depends(get_db)):
    return crud.get_users(conn)


@router.get("/{user_id}", response_model=UserOut, summary="회원 상세 조회")
def api_get_user(user_id: int, conn=Depends(get_db)):
    return services.get_user_or_404(conn, user_id)


@router.put("/{user_id}/password", response_model=MessageOut, summary="비밀번호 수정")
def api_change_password(user_id: int, body: PasswordUpdate, conn=Depends(get_db)):
    services.change_password(conn, user_id, body.current_password, body.new_password)
    return {"message": "비밀번호가 변경되었습니다."}


@router.delete("/{user_id}", response_model=MessageOut, summary="회원 탈퇴")
def api_withdraw(user_id: int, body: UserDelete, conn=Depends(get_db)):
    services.withdraw(conn, user_id, body.password)
    return {"message": "회원 탈퇴가 완료되었습니다."}
```

### 4-8. routers/pages.py (⑧ HTML 화면)

`v2/app/routers/pages.py`

```python
# =====================================================================
#  ⑧ routers/pages.py — HTML 화면
# =====================================================================
#  v1 STEP 8의 화면 함수 7개를 옮기면서 아래처럼 바꿉니다.
#   ✔ @app.get / @app.post   →  @router.get / @router.post
#   ✔ 각 함수 매개변수 끝에   conn=Depends(get_db)  추가  (page_signup_form 제외)
#   ✔ db_get_users()         →  crud.get_users(conn)
#   ✔ signup(...)            →  services.signup(conn, ...)
#   ✔ change_password(...)   →  services.change_password(conn, ...)
#   ✔ withdraw(...)          →  services.withdraw(conn, ...)
#   ✔ render_detail(request, user_id, ...) → render_detail(request, conn, user_id, ...)
#        내부에서 services.get_user_or_404(conn, user_id) 사용
#
#  📌 include_in_schema=False → 화면용 경로는 /docs API 문서에 표시하지 않음
# =====================================================================
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app import crud, services
from app.database import get_db
from app.schemas import PasswordUpdate, UserCreate

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory="templates")

MESSAGES = {
    "signup": "회원가입이 완료되었습니다.",
    "deleted": "회원 탈퇴가 완료되었습니다.",
    "password": "비밀번호가 변경되었습니다.",
}

FIELD_ERRORS = {
    "name": "이름은 1~50자로 입력하세요.",
    "phone": "휴대폰 번호는 010-1234-5678 형식으로 입력하세요.",
    "password": "비밀번호는 8~20자로 입력하세요.",
    "new_password": "새 비밀번호는 8~20자로 입력하세요.",
}


def validation_message(e: ValidationError) -> str:
    """Pydantic 검증 에러 → 한글 메시지 (완성본 제공)"""
    field = e.errors()[0]["loc"][0]
    return FIELD_ERRORS.get(field, "입력값을 확인하세요.")


def render_detail(request: Request, conn, user_id: int, msg: str = "", error: str = "", status_code: int = 200):
    user = services.get_user_or_404(conn, user_id)   # 없으면 404 HTTPException
    return templates.TemplateResponse(
        request, "detail.html",
        {"user": user, "msg": msg, "error": error},
        status_code=status_code,
    )


@router.get("/")
def page_index(request: Request, msg: str = "", conn=Depends(get_db)):
    return templates.TemplateResponse(
        request, "index.html",
        {"users": crud.get_users(conn), "msg": MESSAGES.get(msg, "")},
    )


@router.get("/signup")
def page_signup_form(request: Request):
    return templates.TemplateResponse(request, "signup.html", {"error": "", "form": {}})


@router.post("/signup")
def page_signup(
    request: Request,
    name: str = Form(...),
    phone: str = Form(...),
    password: str = Form(...),
    conn=Depends(get_db),
):
    form = {"name": name, "phone": phone}   # 에러 시 입력값 유지 (비밀번호 제외)
    try:
        services.signup(conn, UserCreate(name=name, phone=phone, password=password))
    except ValidationError as e:
        return templates.TemplateResponse(
            request, "signup.html",
            {"error": validation_message(e), "form": form},
            status_code=400,
        )
    except HTTPException as e:   # 중복 가입 409
        return templates.TemplateResponse(
            request, "signup.html",
            {"error": e.detail, "form": form},
            status_code=e.status_code,
        )
    return RedirectResponse("/?msg=signup", status_code=303)


@router.get("/users/{user_id}")
def page_detail(request: Request, user_id: int, msg: str = "", conn=Depends(get_db)):
    return render_detail(request, conn, user_id, msg=MESSAGES.get(msg, ""))


@router.post("/users/{user_id}/password")
def page_change_password(
    request: Request,
    user_id: int,
    current_password: str = Form(...),
    new_password: str = Form(...),
    conn=Depends(get_db),
):
    try:
        body = PasswordUpdate(current_password=current_password, new_password=new_password)
        services.change_password(conn, user_id, body.current_password, body.new_password)
    except ValidationError as e:
        return render_detail(request, conn, user_id, error=validation_message(e), status_code=400)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, conn, user_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse(f"/users/{user_id}?msg=password", status_code=303)


@router.post("/users/{user_id}/delete")
def page_withdraw(request: Request, user_id: int, password: str = Form(...), conn=Depends(get_db)):
    try:
        services.withdraw(conn, user_id, password)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, conn, user_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse("/?msg=deleted", status_code=303)
```

### 4-9. main.py (앱 생성 + 라우터 등록)

`v2/main.py`

```python
# =====================================================================
#  회원 관리 v2 (학생용 템플릿) — 실무형 프로젝트 구조
# =====================================================================
#  v1(main.py 한 파일)에서 만든 코드를 역할별 파일로 옮기는 실습입니다.
#  👉 v1을 먼저 완성한 뒤 시작하세요. 대부분 v1 코드를 "옮기고 조금 고치는" 작업입니다.
#
#  📁 폴더 구조
#    v2/
#    ├── main.py                 ← 앱 생성 + 라우터 등록 (지금 이 파일)
#    ├── app/
#    │   ├── __init__.py         ← 비어 있어도 됨 (app 폴더를 패키지로 인식)
#    │   ├── config.py           ← ① DB 접속 정보
#    │   ├── database.py         ← ② DB 연결, get_db 의존성, 테이블 생성
#    │   ├── schemas.py          ← ③ Pydantic 모델
#    │   ├── security.py         ← ④ bcrypt
#    │   ├── crud.py             ← ⑤ SQL 함수 (conn을 매개변수로 받음!)
#    │   ├── services.py         ← ⑥ 업무 규칙
#    │   └── routers/
#    │       ├── __init__.py
#    │       ├── api_users.py    ← ⑦ JSON API (APIRouter)
#    │       └── pages.py        ← ⑧ HTML 화면 (APIRouter)
#    └── templates/              ← v1과 동일 (완성본)
#
#  📚 작업 순서: 위 폴더 구조의 ① → ⑧ 순서대로, 마지막에 이 파일(main.py)
#
#  🔑 v1과 달라지는 핵심 3가지
#    1) 파일 분리 : 다른 파일의 함수는 import 해서 사용
#                   예) from app.security import hash_password
#    2) get_db   : DB 연결을 함수 안에서 만들지 않고, FastAPI가 요청마다 넣어 줌
#                   def api_get_users(conn=Depends(get_db)):
#    3) APIRouter: @app.get 대신 router = APIRouter() 를 만들고 @router.get 사용
#                   → main.py에서 app.include_router(router)로 합침
#
#  ▶ 실행 : (v2 폴더에서) uvicorn main:app --reload
# =====================================================================

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import init_db
from app.routers import api_users, pages


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()   # 서버 시작 시 DB·테이블 생성
    yield


app = FastAPI(title="회원 관리 v2", lifespan=lifespan)

app.include_router(api_users.router)
app.include_router(pages.router)
```

### 4-10. requirements.txt

`v2/requirements.txt`

```text
fastapi
uvicorn
pymysql
cryptography
bcrypt
python-multipart
jinja2
```

### 4-11. .env.example

`v2/.env.example`

```text
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=fastapi_db
```

### 4-12. HTML 템플릿 (v1·v2 동일)

`templates/` — 완성본이 제공되며 수정하지 않는다.

<details>
<summary><code>templates/base.html</code></summary>

```html
<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{% block title %}회원 관리{% endblock %}</title>
  <style>
    body { font-family: "Malgun Gothic", sans-serif; max-width: 720px; margin: 40px auto; padding: 0 16px; color: #222; }
    header { display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #333; padding-bottom: 8px; }
    header a { text-decoration: none; color: #222; font-weight: bold; }
    table { width: 100%; border-collapse: collapse; margin-top: 16px; }
    th, td { border: 1px solid #ccc; padding: 8px; text-align: left; }
    th { background: #f3f3f3; }
    form { margin-top: 16px; padding: 16px; border: 1px solid #ddd; border-radius: 6px; }
    label { display: block; margin-top: 10px; font-weight: bold; }
    input { width: 100%; padding: 8px; margin-top: 4px; box-sizing: border-box; }
    button { margin-top: 14px; padding: 8px 16px; cursor: pointer; }
    .btn-danger { background: #d9534f; color: #fff; border: none; }
    .msg { padding: 10px; margin-top: 16px; background: #e7f6e7; border: 1px solid #8c8; }
    .error { padding: 10px; margin-top: 16px; background: #fde8e8; border: 1px solid #e99; }
    .hint { color: #777; font-size: 13px; }
  </style>
</head>
<body>
  <header>
    <a href="/">회원 관리</a>
    <a href="/signup">회원가입</a>
  </header>

  {# 성공 메시지 / 에러 메시지 공통 표시 #}
  {% if msg %}<div class="msg">{{ msg }}</div>{% endif %}
  {% if error %}<div class="error">{{ error }}</div>{% endif %}

  {% block content %}{% endblock %}
</body>
</html>
```

</details>

<details>
<summary><code>templates/index.html</code></summary>

```html
{% extends "base.html" %}
{% block title %}회원 목록{% endblock %}

{% block content %}
<h2>회원 목록 ({{ users|length }}명)</h2>

{% if users %}
<table>
  <tr><th>번호</th><th>이름</th><th>휴대폰</th><th>가입일</th></tr>
  {% for user in users %}
  <tr>
    <td>{{ user.id }}</td>
    <td><a href="/users/{{ user.id }}">{{ user.name }}</a></td>
    <td>{{ user.phone }}</td>
    <td>{{ user.created_at.strftime('%Y-%m-%d %H:%M') }}</td>
  </tr>
  {% endfor %}
</table>
{% else %}
<p>가입한 회원이 없습니다. <a href="/signup">회원가입</a>을 해 보세요.</p>
{% endif %}
{% endblock %}
```

</details>

<details>
<summary><code>templates/signup.html</code></summary>

```html
{% extends "base.html" %}
{% block title %}회원가입{% endblock %}

{% block content %}
<h2>회원가입</h2>

{# action="/signup" method="post" → main.py의 @app.post("/signup")으로 전송 #}
{# input의 name 속성 = 서버 함수의 Form 매개변수 이름 #}
<form action="/signup" method="post">
  <label for="name">이름</label>
  <input id="name" name="name" value="{{ form.name or '' }}" maxlength="50" required>

  <label for="phone">휴대폰 번호</label>
  <input id="phone" name="phone" value="{{ form.phone or '' }}"
         placeholder="010-1234-5678" pattern="010-[0-9]{4}-[0-9]{4}" required>
  <span class="hint">010-1234-5678 형식 (하이픈 포함)</span>

  <label for="password">비밀번호</label>
  <input id="password" name="password" type="password" minlength="8" maxlength="20" required>
  <span class="hint">8~20자</span>

  <button type="submit">가입하기</button>
</form>
{% endblock %}
```

</details>

<details>
<summary><code>templates/detail.html</code></summary>

```html
{% extends "base.html" %}
{% block title %}{{ user.name }} 님 정보{% endblock %}

{% block content %}
<h2>회원 정보</h2>
<table>
  <tr><th>번호</th><td>{{ user.id }}</td></tr>
  <tr><th>이름</th><td>{{ user.name }}</td></tr>
  <tr><th>휴대폰</th><td>{{ user.phone }}</td></tr>
  <tr><th>가입일</th><td>{{ user.created_at.strftime('%Y-%m-%d %H:%M') }}</td></tr>
</table>

{# HTML form은 PUT을 보낼 수 없으므로 POST + 별도 주소 사용 #}
<form action="/users/{{ user.id }}/password" method="post">
  <h3>비밀번호 수정</h3>
  <label for="current_password">현재 비밀번호</label>
  <input id="current_password" name="current_password" type="password" required>

  <label for="new_password">새 비밀번호</label>
  <input id="new_password" name="new_password" type="password" minlength="8" maxlength="20" required>
  <span class="hint">8~20자</span>

  <button type="submit">비밀번호 변경</button>
</form>

{# HTML form은 DELETE를 보낼 수 없으므로 POST + 별도 주소 사용 #}
<form action="/users/{{ user.id }}/delete" method="post"
      onsubmit="return confirm('정말 탈퇴하시겠습니까? 되돌릴 수 없습니다.');">
  <h3>회원 탈퇴</h3>
  <label for="del_password">비밀번호 확인</label>
  <input id="del_password" name="password" type="password" required>
  <button type="submit" class="btn-danger">회원 탈퇴</button>
</form>
{% endblock %}
```

</details>


---

## 5. 전체 코드 — v1 (main.py 한 파일)

> 위치: `step_user_mysql/student/v1/main.py` — 실습 중 TODO를 채운 파일이라 TODO 주석이 그대로 남아 있다. 구조와 흐름은 v2와 같고, 파일 하나에 STEP 1~8이 모두 들어 있다. (templates는 v2와 동일)

<details>
<summary><code>v1/main.py</code> (펼치기)</summary>

```python
# =====================================================================
#  회원 관리 v1 (학생용 템플릿) — main.py 한 파일 + HTML 템플릿
# =====================================================================
#  🎯 목표: 회원가입 / 회원 조회 / 비밀번호 수정 / 회원 탈퇴
#           - DB  : MySQL + PyMySQL (SQLAlchemy 사용 X → SQL 직접 작성)
#           - 보안 : 비밀번호는 bcrypt 해시로 저장
#           - 화면 : templates/ 폴더의 HTML (완성본 제공 — 수정 불필요)
#           - API : /api/users (Postman으로 테스트)
#
#  📁 폴더 구조
#    v1/
#    ├── main.py              ← 지금 이 파일 (TODO를 채워 완성)
#    ├── requirements.txt
#    └── templates/           ← 완성본 (base / index / signup / detail)
#
#  📚 작업 순서 (위에서 아래로, STEP 번호 순서대로!)
#    STEP 0. 준비      : pip install -r requirements.txt / MySQL 서버 실행 확인
#    STEP 1. DB 접속 정보 작성 → get_connection()
#    STEP 2. 테이블 생성 SQL 작성 → init_db() → 서버 실행해서 테이블 생성 확인
#    STEP 3. bcrypt 함수 2개 작성
#    STEP 4. Pydantic 모델 4개 작성
#    STEP 5. DB 함수 6개 작성 (SQL)
#    STEP 6. 업무 로직 함수 4개 작성
#    STEP 7. JSON API 5개 작성 → Postman 테스트 + MySQL에서 데이터 확인
#    STEP 8. HTML 화면 6개 작성 → 브라우저 테스트
#
#  ✅ 중간 점검 방법
#    - STEP 2 후 : uvicorn main:app --reload 실행 → Workbench에서 SHOW TABLES;
#    - STEP 7 후 : Postman으로 /api/users 테스트 → SELECT * FROM user;
#    - STEP 8 후 : http://127.0.0.1:8000/ 에서 가입 → 상세 → 수정 → 탈퇴
#
#  ▶ 실행 : uvicorn main:app --reload
# =====================================================================

from contextlib import asynccontextmanager
from datetime import datetime
from typing import List

import bcrypt
import pymysql
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, ValidationError


# ---------------------------------------------------------------------
# STEP 1. DB 접속 정보
# ---------------------------------------------------------------------
# TODO 1-1: 아래 딕셔너리에 접속 정보를 채우세요.
#   host        : "127.0.0.1"
#   port        : 3306
#   user        : "root"
#   password    : 본인 MySQL 비밀번호
#   database    : "fastapi_db"
#   charset     : "utf8mb4"                          (한글·이모지 저장)
#   cursorclass : pymysql.cursors.DictCursor        (결과를 dict로 받기)
DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "1234",   # ← 본인 MySQL 비밀번호로 바꾸세요
    "database": "fastapi_db1",
    "charset": "utf8mb4",
    "cursorclass": pymysql.cursors.DictCursor,
}


def get_connection():
    # TODO 1-2: pymysql.connect(**DB_CONFIG) 를 반환하세요.
    #   ** 는 딕셔너리를 키=값 인자로 풀어서 전달하는 문법입니다.
    return pymysql.connect(**DB_CONFIG)


# ---------------------------------------------------------------------
# STEP 2. DB와 user 테이블 만들기 (서버 시작 시 자동 실행)
# ---------------------------------------------------------------------
# TODO 2-1: user 테이블 생성 SQL을 완성하세요. (CREATE TABLE IF NOT EXISTS user (...))
#   컬럼        타입            조건
#   id          INT             AUTO_INCREMENT PRIMARY KEY
#   name        VARCHAR(50)     NOT NULL
#   phone       VARCHAR(13)     NOT NULL UNIQUE       ← 중복 가입 방지
#   password    VARCHAR(255)    NOT NULL              ← bcrypt 해시 저장
#   created_at  DATETIME        DEFAULT CURRENT_TIMESTAMP
#   updated_at  DATETIME        DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
CREATE_USER_TABLE = """
CREATE TABLE IF NOT EXISTS user (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(50)  NOT NULL,
    phone      VARCHAR(13)  NOT NULL UNIQUE,
    password   VARCHAR(255) NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
)
"""


def init_db():
    # TODO 2-2: DB 생성
    #   ① DB_CONFIG에서 "database"만 뺀 설정 만들기
    #        config = {k: v for k, v in DB_CONFIG.items() if k != "database"}
    #   ② with pymysql.connect(**config) as conn:
    #          with conn.cursor() as cur:
    #              cur.execute("CREATE DATABASE IF NOT EXISTS fastapi_db "
    #                          "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    #          conn.commit()
    #
    # TODO 2-3: 테이블 생성
    #   ③ with get_connection() as conn: → cursor로 CREATE_USER_TABLE 실행 → commit
    # ① DB 만들기: database를 뺀 설정으로 접속 (아직 DB가 없을 수 있으므로)
    config = {k: v for k, v in DB_CONFIG.items() if k != "database"}
    with pymysql.connect(**config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']} "
                "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.commit()

    # ② 테이블 만들기: 이제 DB가 있으므로 database를 지정해서 접속
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(CREATE_USER_TABLE)
        conn.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()      # 서버가 켜질 때 1번 실행
    yield


app = FastAPI(title="회원 관리 v1", lifespan=lifespan)
templates = Jinja2Templates(directory="templates")


# ---------------------------------------------------------------------
# STEP 3. 비밀번호 암호화 (bcrypt)
# ---------------------------------------------------------------------
#  - 해시(Hash)   : 단방향 변환 (원래 값으로 되돌릴 수 없음)
#  - 암호화 vs 해시 : 암호화는 복호화가 가능, 해시는 불가능
#  - 솔트(salt)   : bcrypt.gensalt()가 매번 랜덤 값을 섞음
#                   → 같은 비밀번호도 해시가 매번 다름 (비교는 checkpw로)
# ---------------------------------------------------------------------
def hash_password(plain: str) -> str:
    # TODO 3-1: 평문 → 해시 문자열
    #   bcrypt는 bytes를 다룹니다 → 문자열.encode("utf-8") 로 변환
    #   bcrypt.hashpw(비밀번호bytes, bcrypt.gensalt()) → 결과 bytes를 .decode("utf-8")
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    # TODO 3-2: 평문과 해시 비교
    #   bcrypt.checkpw(평문bytes, 해시bytes) → True / False
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


# ---------------------------------------------------------------------
# STEP 4. Pydantic 모델 (요청 검증 / 응답 형식)
# ---------------------------------------------------------------------
PHONE_PATTERN = r"^010-\d{4}-\d{4}$"   # 010-1234-5678 형식만 허용


class UserCreate(BaseModel):
    # TODO 4-1: 회원가입 요청 모델
    #   name     : str, 필수, 1~50자          Field(..., min_length=1, max_length=50)
    #   phone    : str, 필수, PHONE_PATTERN    Field(..., pattern=PHONE_PATTERN)
    #   password : str, 필수, 8~20자
    name: str = Field(..., min_length=1, max_length=50, examples=["홍길동"])
    phone: str = Field(..., pattern=PHONE_PATTERN, examples=["010-1234-5678"])
    password: str = Field(..., min_length=8, max_length=20, examples=["pass1234"])


class UserOut(BaseModel):
    # TODO 4-2: 응답 모델 — id(int), name(str), phone(str), created_at(datetime)
    #   ※ password는 넣지 않습니다! → response_model로 쓰면 응답에서 자동으로 빠짐
    id: int
    name: str
    phone: str
    created_at: datetime


class PasswordUpdate(BaseModel):
    # TODO 4-3: current_password(str), new_password(str, 8~20자)
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=20)


class UserDelete(BaseModel):
    # TODO 4-4: password(str)  ← 탈퇴 전 본인 확인용
    password: str


# ---------------------------------------------------------------------
# STEP 5. DB 함수 (SQL 직접 작성)
# ---------------------------------------------------------------------
#  📌 공통 패턴
#    with get_connection() as conn:          ← 블록이 끝나면 연결 자동 종료
#        with conn.cursor() as cur:
#            cur.execute("SQL ... %s", (값,))  ← 값은 반드시 %s 로! (SQL 인젝션 방지)
#            결과 = cur.fetchone() / cur.fetchall()
#        conn.commit()                       ← INSERT/UPDATE/DELETE만 필요
#
#  ⚠️ 값이 1개일 때 튜플은 (user_id,) 처럼 쉼표 필수!
# ---------------------------------------------------------------------
def db_create_user(name: str, phone: str, hashed_pw: str) -> int:
    # TODO 5-1: INSERT INTO user (name, phone, password) VALUES (%s, %s, %s)
    #   실행 후 cur.lastrowid(새 회원 id)를 저장 → commit → id 반환
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO user (name, phone, password) VALUES (%s, %s, %s)",
                (name,phone,hashed_pw)
            )
            new_id = cur.lastrowid    #방금 생성된 id
        conn.commit()
    return new_id


def db_get_users() -> list:
    # TODO 5-2: SELECT id, name, phone, created_at FROM user ORDER BY id DESC
    #   cur.fetchall() 반환   (password 컬럼은 조회하지 않기!)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, phone, created_at FROM user ORDER BY id DESC")
            return cur.fetchall()


def db_get_user(user_id: int):
    # TODO 5-3: SELECT id, name, phone, created_at FROM user WHERE id = %s
    #   cur.fetchone() 반환   (없으면 None)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, phone, created_at FROM user WHERE id = %s",
                (user_id,),
            )
            return cur.fetchone()


def db_get_password_hash(user_id: int):
    # TODO 5-4: SELECT password FROM user WHERE id = %s
    #   row = cur.fetchone() → row가 있으면 row["password"], 없으면 None 반환
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT password FROM user WHERE id = %s", (user_id,))
            row = cur.fetchone()
    return row["password"] if row else None


def db_update_password(user_id: int, hashed_pw: str) -> None:
    # TODO 5-5: UPDATE user SET password = %s WHERE id = %s → commit
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE user SET password = %s WHERE id = %s",
                (hashed_pw, user_id),
            )
        conn.commit()


def db_delete_user(user_id: int) -> None:
    # TODO 5-6: DELETE FROM user WHERE id = %s → commit
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM user WHERE id = %s", (user_id,))
        conn.commit()



# ---------------------------------------------------------------------
# STEP 6. 업무 로직 (API와 HTML 화면이 함께 사용)
#   문제가 있으면 raise HTTPException(status_code=..., detail="...")
# ---------------------------------------------------------------------
def signup(data: UserCreate) -> int:
    # TODO 6-1: 회원가입
    #   try:
    #       data.password를 hash_password()로 해시 → db_create_user() 호출 → id 반환
    #   except pymysql.err.IntegrityError:      ← phone UNIQUE 위반 = 중복 가입
    #       409, "이미 가입된 휴대폰 번호입니다."
    try:
        return db_create_user(data.name, data.phone, hash_password(data.password))
    except pymysql.err.IntegrityError:
        raise HTTPException(status_code=409, detail="이미 가입된 휴대폰 번호입니다.")


def check_password(user_id: int, password: str) -> None:
    # TODO 6-2: 본인 확인
    #   ① hashed = db_get_password_hash(user_id)
    #   ② hashed가 None    → 404, "회원을 찾을 수 없습니다."
    #   ③ verify_password 실패 → 401, "비밀번호가 일치하지 않습니다."
    hashed = db_get_password_hash(user_id)
    if hashed is None:
        raise HTTPException(status_code=404, detail="가입하지 않은 회원입니다.")
    if not verify_password(password, hashed):
        raise HTTPException(status_code=401, detail="비밀번호가 일치하지 않습니다.")


def change_password(user_id: int, current_pw: str, new_pw: str) -> None:
    # TODO 6-3: 비밀번호 변경
    #   ① check_password(user_id, current_pw)
    #   ② current_pw == new_pw → 400, "새 비밀번호가 현재 비밀번호와 같습니다."
    #   ③ db_update_password(user_id, hash_password(new_pw))
    check_password(user_id, current_pw)
    if current_pw == new_pw:
        raise HTTPException(status_code=400, detail="새 비밀번호가 현재 비밀번호와 같습니다.")
    db_update_password(user_id, hash_password(new_pw))


def withdraw(user_id: int, password: str) -> None:
    # TODO 6-4: 회원 탈퇴 — check_password() → db_delete_user()
    check_password(user_id, password)
    db_delete_user(user_id)


# =====================================================================
# STEP 7. JSON API (Postman으로 테스트)
# =====================================================================
#  | 기능        | 메서드 | 주소                          | 요청 바디          | 성공 응답
#  | 회원가입    | POST   | /api/users                    | UserCreate         | 201 + UserOut
#  | 목록 조회   | GET    | /api/users                    | -                  | 200 + List[UserOut]
#  | 상세 조회   | GET    | /api/users/{user_id}          | -                  | 200 + UserOut (없으면 404)
#  | 비번 수정   | PUT    | /api/users/{user_id}/password | PasswordUpdate     | 200 + {"message": ...}
#  | 회원 탈퇴   | DELETE | /api/users/{user_id}          | UserDelete         | 200 + {"message": ...}
# =====================================================================
@app.post("/api/users", response_model=UserOut, status_code=201)
def api_signup(user: UserCreate):
    # TODO 7-1: new_id = signup(user) → db_get_user(new_id) 반환
    new_id = signup(user)
    return db_get_user(new_id)


@app.get("/api/users", response_model=List[UserOut])
def api_get_users():
    # TODO 7-2: db_get_users() 반환
    return db_get_users()


@app.get("/api/users/{user_id}", response_model=UserOut)
def api_get_user(user_id: int):
    # TODO 7-3: db_get_user(user_id) → None이면 404 "회원을 찾을 수 없습니다." → 아니면 반환
    user = db_get_user(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="회원을 찾을 수 없습니다.")
    return user


@app.put("/api/users/{user_id}/password")
def api_change_password(user_id: int, body: PasswordUpdate):
    # TODO 7-4: change_password(...) 호출 → {"message": "비밀번호가 변경되었습니다."}
    change_password(user_id, body.current_password, body.new_password)
    return {"message": "비밀번호가 변경되었습니다."}


@app.delete("/api/users/{user_id}")
def api_withdraw(user_id: int, body: UserDelete):
    # TODO 7-5: withdraw(...) 호출 → {"message": "회원 탈퇴가 완료되었습니다."}
    withdraw(user_id, body.password)
    return {"message": "회원 탈퇴가 완료되었습니다."}


# =====================================================================
# STEP 8. HTML 화면
# =====================================================================
#  📌 HTML <form>은 GET/POST만 보낼 수 있습니다.
#     → 비밀번호 수정·탈퇴도 POST + 별도 주소(/password, /delete)로 받습니다.
#  📌 폼 데이터는 Form(...)으로 받습니다. (python-multipart 설치 필요)
#     input의 name 속성 = 함수 매개변수 이름
#  📌 처리 성공 후에는 RedirectResponse(주소, status_code=303)
#     → POST 후 GET으로 이동 (새로고침해도 중복 전송 안 됨, PRG 패턴)
#  📌 템플릿에 넘기는 값
#     index.html  : users(목록), msg
#     signup.html : error, form({"name":..., "phone":...} 입력값 유지용)
#     detail.html : user, msg, error
# =====================================================================
MESSAGES = {
    "signup": "회원가입이 완료되었습니다.",
    "deleted": "회원 탈퇴가 완료되었습니다.",
    "password": "비밀번호가 변경되었습니다.",
}

FIELD_ERRORS = {
    "name": "이름은 1~50자로 입력하세요.",
    "phone": "휴대폰 번호는 010-1234-5678 형식으로 입력하세요.",
    "password": "비밀번호는 8~20자로 입력하세요.",
    "new_password": "새 비밀번호는 8~20자로 입력하세요.",
}


def validation_message(e: ValidationError) -> str:
    """Pydantic 검증 에러 → 화면에 보여줄 한글 메시지 (완성본 제공)"""
    field = e.errors()[0]["loc"][0]
    return FIELD_ERRORS.get(field, "입력값을 확인하세요.")


@app.get("/")
def page_index(request: Request, msg: str = ""):
    # TODO 8-1: 회원 목록 화면
    #   templates.TemplateResponse(request, "index.html",
    #       {"users": db_get_users(), "msg": MESSAGES.get(msg, "")})
    return templates.TemplateResponse(request, "index.html",
          {"users": db_get_users(), "msg": MESSAGES.get(msg, "")})


@app.get("/signup")
def page_signup_form(request: Request):
    # TODO 8-2: 회원가입 폼 화면 — signup.html, {"error": "", "form": {}}
    return templates.TemplateResponse(request, "signup.html", {"error": "", "form": {}})


@app.post("/signup")
def page_signup(
    request: Request,
    name: str = Form(...),
    phone: str = Form(...),
    password: str = Form(...),
):
    form = {"name": name, "phone": phone}
    try:
         signup(UserCreate(name=name, phone=phone, password=password))
    except ValidationError as e:
         return templates.TemplateResponse(
              request, "signup.html",{"error": validation_message(e),"form":form},status_code=400)

    except HTTPException as e:
         return templates.TemplateResponse(
              request,"signup.html",{"error": e.detail,"form": form},status_code=e.status_code
         )
    return RedirectResponse("/?msg=signup", status_code=303)
    # TODO 8-3: 회원가입 처리
    #   ① form = {"name": name, "phone": phone}        ← 에러 시 입력값 유지 (비밀번호 제외)
    #   ② try: signup(UserCreate(name=..., phone=..., password=...))
    #        ※ UserCreate(...)를 만들 때 Pydantic 검증이 실행됩니다.
    #   ③ except ValidationError as e:
    #        signup.html 다시 보여주기, error=validation_message(e), status_code=400
    #   ④ except HTTPException as e:   (중복 가입 409)
    #        signup.html 다시 보여주기, error=e.detail, status_code=e.status_code
    #   ⑤ 성공: RedirectResponse("/?msg=signup", status_code=303)
    pass


def render_detail(request: Request, user_id: int, msg: str = "", error: str = "", status_code: int = 200):
    # TODO 8-4: 회원 상세 화면 공통 함수
    #   ① user = db_get_user(user_id) → None이면 404 HTTPException
    #   ② detail.html, {"user": user, "msg": msg, "error": error}, status_code=status_code
    user = db_get_user(user_id)
    if user is None:
         raise HTTPException(status_code=404, detail="존재하지 않는 회원입니다.")
    return templates.TemplateResponse(request, "detail.html",{"user":user,"msg":msg,"error":error},status_code=status_code)


@app.get("/users/{user_id}")
def page_detail(request: Request, user_id: int, msg: str = ""):
    # TODO 8-5: render_detail(request, user_id, msg=MESSAGES.get(msg, "")) 반환
    return render_detail(request,user_id,msg=MESSAGES.get(msg,""))


@app.post("/users/{user_id}/password")
def page_change_password(
    request: Request,
    user_id: int,
    current_password: str = Form(...),
    new_password: str = Form(...),
):
    # TODO 8-6: 비밀번호 수정 처리
    #   ① try: body = PasswordUpdate(...) → change_password(user_id, ...)
    #   ② except ValidationError → render_detail(..., error=validation_message(e), status_code=400)
    #   ③ except HTTPException as e:
    #        404면 그대로 raise / 아니면 render_detail(..., error=e.detail, status_code=e.status_code)
    #   ④ 성공: RedirectResponse(f"/users/{user_id}?msg=password", status_code=303)
    try:
        body = PasswordUpdate(current_password=current_password, new_password=new_password)
        change_password(user_id, body.current_password, body.new_password)
    except ValidationError as e:
        return render_detail(request, user_id, error=validation_message(e), status_code=400)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, user_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse(f"/users/{user_id}?msg=password", status_code=303)


@app.post("/users/{user_id}/delete")
def page_withdraw(request: Request, user_id: int, password: str = Form(...)):
    # TODO 8-7: 회원 탈퇴 처리
    #   ① try: withdraw(user_id, password)
    #   ② except HTTPException → 8-6의 ③과 동일
    #   ③ 성공: RedirectResponse("/?msg=deleted", status_code=303)
    try:
        withdraw(user_id, password)
    except HTTPException as e:
        if e.status_code == 404:
            raise
        return render_detail(request, user_id, error=e.detail, status_code=e.status_code)
    return RedirectResponse("/?msg=deleted", status_code=303)
```

</details>

<details>
<summary><code>v1/requirements.txt</code></summary>

```text
fastapi==0.162.5
uvicorn[standard]==0.54.0
jinja2>=3.1
sqlalchemy==2.0.58
passlib[bcrypt]==1.7.4
bcrypt==4.0.1           
itsdangerous==2.2.0      # SessionMiddleware
httpx==0.28.1            # check_lab.py (TestClient)
pymysql==1.2.4           # MySQL
cryptography==50.0.2     
python-multipart==0.0.32 
```

</details>


---

## 6. DB · 테스트 · 자주 나는 에러

### 6-1. DB 스키마 (`sql/schema.sql`)

```sql
-- =====================================================================
--  회원 관리 — DB / user 테이블 생성 SQL
--  MySQL Workbench 또는 mysql 명령줄에서 실행
--  (FastAPI 서버도 시작할 때 init_db()로 같은 작업을 자동 수행합니다)
-- =====================================================================

-- 1) 데이터베이스 생성 (한글·이모지 저장을 위해 utf8mb4)
CREATE DATABASE IF NOT EXISTS fastapi_db
    DEFAULT CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE fastapi_db;

-- 2) user 테이블 생성
CREATE TABLE IF NOT EXISTS user (
    id         INT AUTO_INCREMENT PRIMARY KEY,   -- 회원 번호 (자동 증가)
    name       VARCHAR(50)  NOT NULL,            -- 이름
    phone      VARCHAR(13)  NOT NULL UNIQUE,     -- 휴대폰 (010-1234-5678, 중복 불가)
    password   VARCHAR(255) NOT NULL,            -- bcrypt 해시 (60자)
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,                              -- 가입일
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP   -- 수정일 (자동 갱신)
);

-- =====================================================================
--  데이터 확인용 SQL (Postman / 화면에서 작업한 뒤 실행해 보세요)
-- =====================================================================
-- 전체 회원 조회
SELECT * FROM user;

-- 비밀번호 수정 확인: password 해시와 updated_at이 바뀌었는지
SELECT id, name, password, created_at, updated_at FROM user WHERE id = 1;

-- 탈퇴 확인: 결과가 0건이면 삭제된 것
SELECT COUNT(*) FROM user WHERE id = 2;

-- 테이블 구조 확인
DESC user;

-- (초기화가 필요할 때만) 모든 데이터 삭제 + 번호 1부터 다시
-- TRUNCATE TABLE user;
```

### 6-2. Postman 테스트

`postman/회원관리_API.postman_collection.json`을 Postman에서 Import하면 요청이 한꺼번에 들어온다.

| 기능 | 메서드 | 주소 | 요청 바디 | 성공 응답 |
| --- | --- | --- | --- | --- |
| 회원가입 | POST | `/api/users` | `{"name","phone","password"}` | 201 + 회원 정보 |
| 목록 조회 | GET | `/api/users` | - | 200 + 목록 |
| 상세 조회 | GET | `/api/users/{id}` | - | 200 (없으면 404) |
| 비밀번호 수정 | PUT | `/api/users/{id}/password` | `{"current_password","new_password"}` | 200 + message |
| 회원 탈퇴 | DELETE | `/api/users/{id}` | `{"password"}` | 200 + message |

**에러 케이스:** 형식 위반 422 · 같은 번호 재가입 409 · 비밀번호 틀림 401 · 없는 회원 404 · 새 비밀번호가 현재와 같음 400

### 6-3. MySQL에서 확인

```sql
SELECT * FROM user;            -- 가입 후: password 컬럼이 $2b$12$... 해시로 저장되어 있는지
SELECT id, name, updated_at FROM user;   -- 비밀번호 수정 후 updated_at이 바뀌었는지
```

### 6-4. 자주 나는 에러

| 에러 | 원인 | 해결 |
| --- | --- | --- |
| `(1045, "Access denied for user 'root'@'localhost'")` | DB 비밀번호 틀림 | `DB_CONFIG` / `config.py`의 password 확인 |
| `(2003, "Can't connect to MySQL server")` | MySQL 서버가 꺼져 있음 | Windows 서비스에서 MySQL 시작 |
| `'cryptography' package is required ...` | MySQL 8 인증 방식 | `pip install cryptography` |
| `(1049, "Unknown database ...")` | DB 없음 | `init_db()` 실행 확인 또는 `schema.sql` 실행 |
| `Form data requires "python-multipart"` | HTML 폼 처리 패키지 없음 | `pip install python-multipart` |
| `TemplateNotFound: index.html` | templates 폴더 위치 | main.py가 있는 폴더에서 서버 실행 |
| `ModuleNotFoundError: No module named 'app'` (v2) | 실행 위치 | v2 폴더에서 실행 |
| 가입은 성공인데 DB에 데이터가 없음 | `commit()` 누락 | INSERT 후 `conn.commit()` |
| `tuple indices must be integers or slices, not str` | DictCursor 누락 | `cursorclass=pymysql.cursors.DictCursor` |
| `single argument is deprecated` 경고 | 값 튜플 쉼표 누락 `(user_id)` | `(user_id,)` |
| `password cannot be longer than 72 bytes` | bcrypt 길이 제한 | 비밀번호 max_length 20 유지 |

---

## 7. 복습 과제

1. **이름 수정 기능**: `PUT /api/users/{user_id}/name` (바디: password, new_name)과 상세 화면의 이름 수정 폼을 추가하세요. 수정 후 `updated_at`이 바뀌는지 확인하세요.
2. **휴대폰 번호 가리기**: 목록 화면에서 `010-****-5678`처럼 가려서 보여 주세요. (힌트: Jinja2 `user.phone[:4] ~ '****' ~ user.phone[8:]`)
3. **휴대폰으로 회원 찾기**: `GET /api/users/search?phone=010-1234-5678` — `Query(..., pattern=...)`로 검증. `/api/users/{user_id}`보다 **위에** 선언해야 하는 이유는?
4. **로그인 확인 API**: `POST /api/login` (phone, password) → 성공 시 `{"message": "로그인 성공", "user_id": ...}`, 실패 시 401.
5. (도전) v2에 1~4번 기능을 추가하되, 어떤 파일에 어떤 코드를 넣을지 먼저 표로 정리한 뒤 구현하세요.

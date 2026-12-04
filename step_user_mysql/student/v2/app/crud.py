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

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from psycopg import errors
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    "host=localhost port=5432 user=user password=password dbname=appdb",
    min_size=2,
    max_size=10,
    open=True,
    kwargs={"row_factory": dict_row},
)

app = FastAPI(title="Wallet API v1")


class UserIn(BaseModel):
    full_name: str
    email: str


@app.get("/health")
def health():
    with pool.connection() as conn:
        n = conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"]
    return {"status": "ok", "version": "v1", "users": n}


@app.post("/users", status_code=201)
def create_user(user: UserIn):
    try:
        with pool.connection() as conn:
            row = conn.execute(
                "INSERT INTO users (full_name, email) VALUES (%s, %s) "
                "RETURNING id, full_name, email, created_at",
                (user.full_name, user.email),
            ).fetchone()
    except errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="email already exists")
    return row


@app.get("/users/{user_id}")
def get_user(user_id: int):
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT id, full_name, email, created_at FROM users WHERE id = %s",
            (user_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="user not found")
    return row
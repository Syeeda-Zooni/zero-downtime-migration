from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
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

app = FastAPI(title="Wallet API v2")


class UserIn(BaseModel):
    first_name: str = Field(min_length=1)
    last_name: str = ""
    email: str


class OrderIn(BaseModel):
    user_id: int
    amount_cents: int
    currency: str = Field(default="USD", pattern="^[A-Z]{3}$")


@app.get("/health")
def health():
    with pool.connection() as conn:
        n = conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"]
    return {"status": "ok", "version": "v2", "users": n}


@app.post("/users", status_code=201)
def create_user(user: UserIn):
    try:
        with pool.connection() as conn:
            row = conn.execute(
                "INSERT INTO users (first_name, last_name, email) VALUES (%s, %s, %s) "
                "RETURNING id, first_name, last_name, email, created_at",
                (user.first_name, user.last_name, user.email),
            ).fetchone()
    except errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="email already exists")
    return row


@app.get("/users/{user_id}")
def get_user(user_id: int):
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT id, first_name, last_name, email, created_at FROM users WHERE id = %s",
            (user_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="user not found")
    return row


@app.post("/orders", status_code=201)
def create_order(order: OrderIn):
    if order.amount_cents <= 0:
        raise HTTPException(status_code=422, detail="amount_cents must be greater than 0")
    try:
        with pool.connection() as conn:
            row = conn.execute(
                "INSERT INTO orders (user_id, amount_cents, currency) VALUES (%s, %s, %s) "
                "RETURNING id, user_id, amount_cents, currency, status, created_at",
                (order.user_id, order.amount_cents, order.currency),
            ).fetchone()
    except errors.ForeignKeyViolation:
        raise HTTPException(status_code=404, detail="user not found")
    return row


@app.get("/orders/{order_id}")
def get_order(order_id: int):
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT id, user_id, amount_cents, currency, status, created_at FROM orders WHERE id = %s",
            (order_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="order not found")
    return row
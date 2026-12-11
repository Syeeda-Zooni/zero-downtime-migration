import random
import psycopg
from faker import Faker

fake = Faker()

def make_name():
    r = random.random()
    if r < 0.85:
        return fake.first_name() + " " + fake.last_name()
    elif r < 0.90:
        return fake.first_name() + " " + fake.first_name() + " " + fake.last_name()
    elif r < 0.93:
        return fake.first_name()
    elif r < 0.96:
        return random.choice(["Dr. ", "Mr. ", "Ms. "]) + fake.first_name() + " " + fake.last_name()
    elif r < 0.98:
        return fake.first_name() + " " + fake.last_name() + " " + random.choice(["Jr.", "Sr.", "III"])
    elif r < 0.99:
        return random.choice(["José García", "Zoë O'Brien", "François Müller", "Søren Åkesson"])
    else:
        return "  " + fake.first_name() + "  " + fake.last_name() + " "

conn = psycopg.connect(
    host="localhost",
    port=5432,
    user="user",
    password="password",
    dbname="appdb",
)

with conn.cursor() as cur:
    # wipe old data so you can re-run this script safely
    cur.execute("TRUNCATE users, orders RESTART IDENTITY CASCADE")

    # insert 50,000 users in one fast bulk operation
    with cur.copy("COPY users (full_name, email) FROM STDIN") as copy:
        for n in range(1, 50001):
            copy.write_row((make_name(), f"user{n}@example.com"))

    # give every user between 1 and 5 orders, created inside the database
    cur.execute("""
        INSERT INTO orders (user_id, amount_cents, status)
        SELECT u.id,
               100 + floor(random() * 499901)::bigint,
               (ARRAY['pending', 'paid', 'shipped', 'cancelled'])[1 + floor(random() * 4)::int]
        FROM users u
        CROSS JOIN LATERAL generate_series(1, 1 + (u.id % 5)) AS g
    """)

conn.commit()
print("inserted 50000 users and their orders")
conn.close()
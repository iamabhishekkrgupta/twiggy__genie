import sqlite3, json, uuid, os, shutil

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

if os.environ.get("VERCEL"):
    DB_PATH = "/tmp/twiggy.db"
    bundled_db = os.path.join(BASE_DIR, "twiggy.db")
    if os.path.exists(bundled_db) and not os.path.exists(DB_PATH):
        shutil.copyfile(bundled_db, DB_PATH)
else:
    DB_PATH = os.path.join(BASE_DIR, "twiggy.db")

def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        email TEXT UNIQUE,
        password TEXT,
        token TEXT UNIQUE,
        address TEXT DEFAULT 'City Center',
        city TEXT DEFAULT 'Bengaluru',
        diet TEXT DEFAULT 'nonveg',
        allergens TEXT DEFAULT '[]',
        budget INTEGER DEFAULT 500
    );

    CREATE TABLE IF NOT EXISTS restaurants (
        id TEXT PRIMARY KEY,
        name TEXT,
        city TEXT,
        cuisine TEXT,
        description TEXT,
        lat REAL,
        lng REAL,
        rating REAL,
        open_hours TEXT,
        is_open INTEGER,
        price_band INTEGER
    );

    CREATE TABLE IF NOT EXISTS dishes (
        id TEXT PRIMARY KEY,
        restaurant_id TEXT,
        name TEXT,
        veg_type TEXT,           -- veg | egg | nonveg
        jain_friendly INTEGER,   -- 0 | 1
        spice_level INTEGER,     -- 0 to 5
        allergens TEXT,          -- JSON list
        price INTEGER,
        prep_minutes INTEGER,
        rating REAL
    );

    CREATE TABLE IF NOT EXISTS cart_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT,
        restaurant_id TEXT,
        dish_id TEXT,
        quantity INTEGER,
        UNIQUE(user_id, dish_id)
    );

    CREATE TABLE IF NOT EXISTS confirmations (
        confirmation_id TEXT PRIMARY KEY,
        user_id TEXT,
        total_amount INTEGER,
        expires_at REAL,
        used INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS orders (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        restaurant_id TEXT,
        items_json TEXT,
        total_amount INTEGER,
        status TEXT,
        created_at REAL
    );
    """)
    conn.commit()
    seed_from_json(conn)
    conn.close()

def seed_from_json(conn):
    if conn.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0] > 0:
        return

    with open(os.path.join(DATA_DIR, "restaurants.json"), "r", encoding="utf-8") as f:
        restaurants = json.load(f)
    with open(os.path.join(DATA_DIR, "dishes.json"), "r", encoding="utf-8") as f:
        dishes = json.load(f)

    conn.executemany(
        """INSERT INTO restaurants
           (id, name, city, cuisine, description, lat, lng, rating, open_hours, is_open, price_band)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        [
            (r["id"], r["name"], r["city"], r["cuisine"], r["description"],
             r["lat"], r["lng"], r["rating"], r["open_hours"], int(r["is_open"]), r["price_band"])
            for r in restaurants
        ]
    )

    conn.executemany(
        """INSERT INTO dishes
           (id, restaurant_id, name, veg_type, jain_friendly, spice_level, allergens, price, prep_minutes, rating)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        [
            (d["id"], d["restaurant_id"], d["name"], d["veg_type"], int(d["jain_friendly"]),
             d["spice_level"], json.dumps(d["allergens"]), d["price"], d["prep_minutes"], d["rating"])
            for d in dishes
        ]
    )
    conn.commit()
    print(f"Seeded {len(restaurants)} restaurants and {len(dishes)} dishes.")

# def create_user_with_token(diet="nonveg", allergens=None, city="Bengaluru", budget=500, email=None, password="pass"):
#     conn = get_db()
#     uid = str(uuid.uuid4())
#     token = f"twg_{uuid.uuid4().hex}"
#     email = email or f"eval_{uid[:8]}@twiggy.ai"
#     conn.execute(
#         "INSERT INTO users (id, email, password, token, city, diet, allergens, budget) VALUES (?,?,?,?,?,?,?,?)",
#         (uid, email, password, token, city, diet, json.dumps(allergens or []), budget)
#     )
#     conn.commit()
#     conn.close()
#     return {"user_id": uid, "token": token}

# def get_user_by_token(token: str):
#     conn = get_db()
#     row = conn.execute("SELECT * FROM users WHERE token = ?", (token,)).fetchone()
#     conn.close()
#     return dict(row) if row else None
import base64, hmac, hashlib

_TOKEN_SECRET = (os.environ.get("TOKEN_SECRET") or os.environ.get("GEMINI_API_KEY") or "twiggy-dev-secret").encode("utf-8")

def _sign_payload(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_TOKEN_SECRET, b64.encode("ascii"), hashlib.sha256).hexdigest()[:24]
    return f"twg_{b64}.{sig}"

def _verify_token(token: str):
    if not token or not token.startswith("twg_") or "." not in token:
        return None
    body, sig = token[4:].split(".", 1)
    expected = hmac.new(_TOKEN_SECRET, body.encode("ascii"), hashlib.sha256).hexdigest()[:24]
    if not hmac.compare_digest(expected, sig):
        return None
    padded = body + "=" * (-len(body) % 4)
    return json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))

def create_user_with_token(diet="nonveg", allergens=None, city="Bengaluru", budget=500, email=None, password="pass"):
    conn = get_db()
    uid = str(uuid.uuid4())
    email = email or f"eval_{uid[:8]}@twiggy.ai"
    payload = {
        "uid": uid,
        "email": email,
        "city": city,
        "diet": diet,
        "allergens": allergens or [],
        "budget": budget,
    }
    token = _sign_payload(payload)
    conn.execute(
        "INSERT OR IGNORE INTO users (id, email, password, token, city, diet, allergens, budget) VALUES (?,?,?,?,?,?,?,?)",
        (uid, email, password, token, city, diet, json.dumps(allergens or []), budget)
    )
    conn.commit()
    conn.close()
    return {"user_id": uid, "token": token}

def get_user_by_token(token: str):
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE token = ?", (token,)).fetchone()
    if row:
        conn.close()
        return dict(row)

    payload = _verify_token(token)
    if not payload:
        conn.close()
        return None

    conn.execute(
        "INSERT OR IGNORE INTO users (id, email, password, token, city, diet, allergens, budget) VALUES (?,?,?,?,?,?,?,?)",
        (
            payload["uid"],
            payload["email"],
            "pass",
            token,
            payload.get("city", "Bengaluru"),
            payload.get("diet", "nonveg"),
            json.dumps(payload.get("allergens", [])),
            payload.get("budget", 500),
        )
    )
    conn.commit()
    row = conn.execute("SELECT * FROM users WHERE token = ?", (token,)).fetchone()
    conn.close()
    return dict(row) if row else None

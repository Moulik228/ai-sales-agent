import os, sqlite3, datetime as dt

PATH = os.getenv("DB_PATH", "sales.db")
# id, name, price, specs, use, stock, warranty  (all synthetic demo data)
PRODUCTS = [
 ("A", "StudentBook 14", 40000, "8 GB RAM, 512 GB SSD, integrated graphics", "student", 10, "1 year"),
 ("B", "DeveloperBook 15", 65000, "16 GB RAM, 512 GB SSD, integrated graphics", "programming", 5, "1 year"),
 ("C", "GamingBook 16", 90000, "16 GB RAM, dedicated GPU", "gaming", 3, "1 year"),
]

def q(sql, args=()):
    con = sqlite3.connect(PATH, timeout=10)
    con.row_factory = sqlite3.Row
    with con:
        rows = [dict(r) for r in con.execute(sql, args).fetchall()]
    con.close()
    return rows

def now():
    return dt.datetime.now().isoformat(timespec="seconds")

def init():
    q("CREATE TABLE IF NOT EXISTS products(id TEXT PRIMARY KEY,name,price INT,specs,use,stock INT,warranty)")
    q("""CREATE TABLE IF NOT EXISTS leads(id TEXT PRIMARY KEY,budget INT,use TEXT,product TEXT,
      status TEXT DEFAULT 'New',objections TEXT DEFAULT '',follow_at TEXT,attempts INT DEFAULT 0,
      opted_out INT DEFAULT 0,created TEXT)""")
    q("CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,lead,role,text,at)")
    q("CREATE TABLE IF NOT EXISTS metrics(at,lead,mode,latency REAL,tokens_in INT,tokens_out INT,flag)")
    for p in PRODUCTS:
        q("INSERT OR IGNORE INTO products VALUES(?,?,?,?,?,?,?)", p)

def lead(i):
    q("INSERT OR IGNORE INTO leads(id,created) VALUES(?,?)", (i, now()))
    return q("SELECT * FROM leads WHERE id=?", (i,))[0]

def update(i, **kw):
    q(f"UPDATE leads SET {','.join(k+'=?' for k in kw)} WHERE id=?", (*kw.values(), i))

def say(i, role, text):
    q("INSERT INTO messages(lead,role,text,at) VALUES(?,?,?,?)", (i, role, text, now()))

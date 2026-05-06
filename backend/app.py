from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
import os
from datetime import datetime

app = Flask(__name__)
CORS(app)

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'database', 'donation.db')

# ─────────────────────────────────────────────
# BLOOD COMPATIBILITY CHART
# Key = recipient blood type → Value = list of compatible donor types
# ─────────────────────────────────────────────
BLOOD_COMPATIBILITY = {
    "A+":  ["A+", "A-", "O+", "O-"],
    "A-":  ["A-", "O-"],
    "B+":  ["B+", "B-", "O+", "O-"],
    "B-":  ["B-", "O-"],
    "AB+": ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"],
    "AB-": ["A-", "B-", "AB-", "O-"],
    "O+":  ["O+", "O-"],
    "O-":  ["O-"],
}

# ─────────────────────────────────────────────
# DATABASE INIT
# ─────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db()
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS Users (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT    NOT NULL,
            email       TEXT    UNIQUE NOT NULL,
            phone       TEXT,
            role        TEXT    NOT NULL CHECK(role IN ('donor','recipient','admin')),
            blood_group TEXT    NOT NULL,
            city        TEXT,
            age         INTEGER,
            is_available INTEGER DEFAULT 1,
            created_at  TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS Facilities (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT    NOT NULL,
            city       TEXT    NOT NULL,
            phone      TEXT,
            email      TEXT,
            created_at TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS Blood_Inventory (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            facility_id INTEGER REFERENCES Facilities(id) ON DELETE SET NULL,
            blood_group TEXT    NOT NULL,
            units       INTEGER NOT NULL CHECK(units >= 0),
            expiry_date TEXT,
            updated_at  TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS Organ_Pledges (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            donor_id    INTEGER NOT NULL REFERENCES Users(id) ON DELETE CASCADE,
            organ_type  TEXT    NOT NULL,
            status      TEXT    DEFAULT 'pledged' CHECK(status IN ('pledged','matched','donated')),
            pledged_at  TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS Requests (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            recipient_id INTEGER NOT NULL REFERENCES Users(id) ON DELETE CASCADE,
            request_type TEXT    NOT NULL CHECK(request_type IN ('blood','organ')),
            blood_group  TEXT,
            organ_type   TEXT,
            units_needed INTEGER DEFAULT 1,
            urgency      TEXT    DEFAULT 'normal' CHECK(urgency IN ('normal','urgent','critical')),
            status       TEXT    DEFAULT 'open' CHECK(status IN ('open','matched','fulfilled','cancelled')),
            notes        TEXT,
            created_at   TEXT    DEFAULT (datetime('now'))
        );
    """)

    # ── Seed sample data if empty ──────────────────────────────
    count = cur.execute("SELECT COUNT(*) FROM Users").fetchone()[0]
    if count == 0:
        cur.executescript("""
            INSERT INTO Facilities (name, city, phone, email) VALUES
                ('City Blood Bank',      'Mumbai',    '022-11112222', 'cityblood@demo.com'),
                ('LifeSaver Hospital',   'Delhi',     '011-33334444', 'lifesaver@demo.com'),
                ('Apollo Donation Hub',  'Bengaluru', '080-55556666', 'apollo@demo.com');

            INSERT INTO Users (name, email, phone, role, blood_group, city, age) VALUES
                ('Rajan Mehta',    'rajan@demo.com',    '9800000001', 'donor',     'O+',  'Mumbai',    34),
                ('Priya Sharma',   'priya@demo.com',    '9800000002', 'donor',     'A-',  'Delhi',     28),
                ('Arjun Nair',     'arjun@demo.com',    '9800000003', 'donor',     'B+',  'Bengaluru', 41),
                ('Sneha Patel',    'sneha@demo.com',    '9800000004', 'donor',     'AB+', 'Mumbai',    25),
                ('Vikram Singh',   'vikram@demo.com',   '9800000005', 'donor',     'O-',  'Delhi',     37),
                ('Meena Iyer',     'meena@demo.com',    '9800000006', 'recipient', 'A+',  'Bengaluru', 52),
                ('Dev Kumar',      'dev@demo.com',      '9800000007', 'recipient', 'B-',  'Mumbai',    29),
                ('Admin User',     'admin@demo.com',    '9800000000', 'admin',     'O+',  'Mumbai',    40);

            INSERT INTO Blood_Inventory (facility_id, blood_group, units, expiry_date) VALUES
                (1, 'O+',  25, '2025-08-01'),
                (1, 'A-',  10, '2025-07-20'),
                (1, 'B+',  18, '2025-08-10'),
                (2, 'AB+',  5, '2025-07-15'),
                (2, 'O-',  12, '2025-08-05'),
                (3, 'A+',   8, '2025-07-30'),
                (3, 'B-',   3, '2025-07-25');

            INSERT INTO Organ_Pledges (donor_id, organ_type, status) VALUES
                (1, 'Kidney', 'pledged'),
                (2, 'Liver',  'pledged'),
                (3, 'Eye',    'pledged'),
                (5, 'Heart',  'pledged');

            INSERT INTO Requests (recipient_id, request_type, blood_group, organ_type, units_needed, urgency, notes) VALUES
                (6, 'blood', 'A+', NULL,     2, 'urgent',   'Post-surgery requirement'),
                (7, 'blood', 'B-', NULL,     1, 'normal',   'Scheduled transfusion'),
                (6, 'organ', NULL,  'Kidney', 1, 'critical', 'Kidney failure — urgent');
        """)

    conn.commit()
    conn.close()
    print(f"✅ Database initialised at: {DB_PATH}")

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────
def row_to_dict(row):
    return dict(row) if row else None

def rows_to_list(rows):
    return [dict(r) for r in rows]

# ─────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────

# ── POST /register ─────────────────────────────
@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    required = ['name', 'email', 'role', 'blood_group']
    for f in required:
        if not data.get(f):
            return jsonify({"error": f"'{f}' is required"}), 400

    if data['role'] not in ('donor', 'recipient', 'admin'):
        return jsonify({"error": "role must be donor / recipient / admin"}), 400

    conn = get_db()
    try:
        cur = conn.execute(
            """INSERT INTO Users (name, email, phone, role, blood_group, city, age)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (data['name'], data['email'], data.get('phone'), data['role'],
             data['blood_group'], data.get('city'), data.get('age'))
        )
        conn.commit()
        user_id = cur.lastrowid

        # Auto-create organ pledge if donor checks organ donation
        if data.get('pledge_organ') and data['role'] == 'donor':
            organs = data.get('organs', ['Kidney'])
            for organ in organs:
                conn.execute(
                    "INSERT INTO Organ_Pledges (donor_id, organ_type) VALUES (?, ?)",
                    (user_id, organ)
                )
            conn.commit()

        return jsonify({"message": "User registered successfully", "user_id": user_id}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Email already registered"}), 409
    finally:
        conn.close()


# ── GET /users ─────────────────────────────────
@app.route('/users', methods=['GET'])
def get_users():
    role  = request.args.get('role')
    blood = request.args.get('blood_group')
    conn  = get_db()
    query = "SELECT * FROM Users WHERE 1=1"
    params = []
    if role:
        query  += " AND role = ?"
        params.append(role)
    if blood:
        query  += " AND blood_group = ?"
        params.append(blood)
    query += " ORDER BY created_at DESC"
    rows  = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify(rows_to_list(rows))


# ── POST /add-blood ────────────────────────────
@app.route('/add-blood', methods=['POST'])
def add_blood():
    data = request.get_json()
    required = ['blood_group', 'units']
    for f in required:
        if data.get(f) is None:
            return jsonify({"error": f"'{f}' is required"}), 400
    if int(data['units']) <= 0:
        return jsonify({"error": "units must be > 0"}), 400

    conn = get_db()
    cur  = conn.execute(
        """INSERT INTO Blood_Inventory (facility_id, blood_group, units, expiry_date)
           VALUES (?, ?, ?, ?)""",
        (data.get('facility_id'), data['blood_group'],
         int(data['units']), data.get('expiry_date'))
    )
    conn.commit()
    conn.close()
    return jsonify({"message": "Blood inventory updated", "id": cur.lastrowid}), 201


# ── GET /inventory ─────────────────────────────
@app.route('/inventory', methods=['GET'])
def get_inventory():
    conn = get_db()
    rows = conn.execute("""
        SELECT bi.id, bi.blood_group, bi.units, bi.expiry_date, bi.updated_at,
               f.name AS facility_name, f.city AS facility_city
        FROM Blood_Inventory bi
        LEFT JOIN Facilities f ON bi.facility_id = f.id
        ORDER BY bi.blood_group
    """).fetchall()
    conn.close()
    return jsonify(rows_to_list(rows))


# ── GET /inventory/summary ─────────────────────
@app.route('/inventory/summary', methods=['GET'])
def inventory_summary():
    conn = get_db()
    rows = conn.execute("""
        SELECT blood_group, SUM(units) AS total_units
        FROM Blood_Inventory
        GROUP BY blood_group
        ORDER BY blood_group
    """).fetchall()
    conn.close()
    return jsonify(rows_to_list(rows))


# ── POST /request ──────────────────────────────
@app.route('/request', methods=['POST'])
def create_request():
    data = request.get_json()
    required = ['recipient_id', 'request_type']
    for f in required:
        if not data.get(f):
            return jsonify({"error": f"'{f}' is required"}), 400

    if data['request_type'] == 'blood' and not data.get('blood_group'):
        return jsonify({"error": "blood_group required for blood request"}), 400
    if data['request_type'] == 'organ' and not data.get('organ_type'):
        return jsonify({"error": "organ_type required for organ request"}), 400

    conn = get_db()
    # Validate recipient exists
    user = conn.execute("SELECT id FROM Users WHERE id = ?", (data['recipient_id'],)).fetchone()
    if not user:
        conn.close()
        return jsonify({"error": "Recipient not found"}), 404

    cur = conn.execute(
        """INSERT INTO Requests
           (recipient_id, request_type, blood_group, organ_type, units_needed, urgency, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (data['recipient_id'], data['request_type'],
         data.get('blood_group'), data.get('organ_type'),
         data.get('units_needed', 1),
         data.get('urgency', 'normal'),
         data.get('notes', ''))
    )
    conn.commit()
    request_id = cur.lastrowid
    conn.close()
    return jsonify({"message": "Request created", "request_id": request_id}), 201


# ── GET /requests ──────────────────────────────
@app.route('/requests', methods=['GET'])
def get_requests():
    conn = get_db()
    rows = conn.execute("""
        SELECT r.*, u.name AS recipient_name, u.blood_group AS recipient_blood
        FROM Requests r
        JOIN Users u ON r.recipient_id = u.id
        ORDER BY r.created_at DESC
    """).fetchall()
    conn.close()
    return jsonify(rows_to_list(rows))


# ── GET /match/<request_id> ────────────────────
@app.route('/match/<int:request_id>', methods=['GET'])
def match_donors(request_id):
    conn = get_db()
    req  = conn.execute("SELECT * FROM Requests WHERE id = ?", (request_id,)).fetchone()
    if not req:
        conn.close()
        return jsonify({"error": "Request not found"}), 404

    req = dict(req)
    result = {"request": req, "matched_donors": [], "matched_inventory": []}

    # ── Blood request matching ─────────────────
    if req['request_type'] == 'blood':
        blood_grp     = req['blood_group']
        compatible    = BLOOD_COMPATIBILITY.get(blood_grp, [])
        donors        = conn.execute(
            """SELECT id, name, phone, email, blood_group, city, is_available
               FROM Users
               WHERE role = 'donor'
               AND blood_group IN ({})
               AND is_available = 1
            """.format(','.join('?' for _ in compatible)),
            compatible
        ).fetchall()
        result['matched_donors'] = rows_to_list(donors)

        inventory = conn.execute(
            """SELECT bi.blood_group, SUM(bi.units) AS total_units,
                      GROUP_CONCAT(f.name, ', ') AS facilities
               FROM Blood_Inventory bi
               LEFT JOIN Facilities f ON bi.facility_id = f.id
               WHERE bi.blood_group IN ({})
               GROUP BY bi.blood_group
            """.format(','.join('?' for _ in compatible)),
            compatible
        ).fetchall()
        result['matched_inventory']   = rows_to_list(inventory)
        result['compatible_types']    = compatible

    # ── Organ request matching ─────────────────
    elif req['request_type'] == 'organ':
        organ = req.get('organ_type', '')
        pledges = conn.execute(
            """SELECT op.id AS pledge_id, op.organ_type, op.status,
                      u.name, u.phone, u.email, u.blood_group, u.city
               FROM Organ_Pledges op
               JOIN Users u ON op.donor_id = u.id
               WHERE op.organ_type = ? AND op.status = 'pledged'
            """, (organ,)
        ).fetchall()
        result['matched_donors'] = rows_to_list(pledges)

    conn.close()
    return jsonify(result)


# ── GET /facilities ────────────────────────────
@app.route('/facilities', methods=['GET'])
def get_facilities():
    conn  = get_db()
    rows  = conn.execute("SELECT * FROM Facilities ORDER BY name").fetchall()
    conn.close()
    return jsonify(rows_to_list(rows))


# ── GET /stats ─────────────────────────────────
@app.route('/stats', methods=['GET'])
def get_stats():
    conn = get_db()
    donors    = conn.execute("SELECT COUNT(*) FROM Users WHERE role='donor'").fetchone()[0]
    recipients= conn.execute("SELECT COUNT(*) FROM Users WHERE role='recipient'").fetchone()[0]
    total_inv = conn.execute("SELECT COALESCE(SUM(units),0) FROM Blood_Inventory").fetchone()[0]
    open_req  = conn.execute("SELECT COUNT(*) FROM Requests WHERE status='open'").fetchone()[0]
    pledges   = conn.execute("SELECT COUNT(*) FROM Organ_Pledges WHERE status='pledged'").fetchone()[0]
    conn.close()
    return jsonify({
        "total_donors": donors,
        "total_recipients": recipients,
        "blood_units_available": total_inv,
        "open_requests": open_req,
        "organ_pledges": pledges
    })


# ── Health check ───────────────────────────────
@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "time": datetime.now().isoformat()})


# ─────────────────────────────────────────────
# SQL VIEWER ROUTES (for DBMS presentation)
# ─────────────────────────────────────────────

@app.route('/sql/tables', methods=['GET'])
def sql_tables():
    conn = get_db()
    tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
    result = []
    for t in tables:
        name = t['name']
        count = conn.execute(f"SELECT COUNT(*) FROM [{name}]").fetchone()[0]
        schema_row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()
        cols = conn.execute(f"PRAGMA table_info([{name}])").fetchall()
        fks  = conn.execute(f"PRAGMA foreign_key_list([{name}])").fetchall()
        result.append({
            "name": name, "rows": count,
            "schema": schema_row['sql'] if schema_row else "",
            "columns": rows_to_list(cols),
            "foreign_keys": rows_to_list(fks)
        })
    conn.close()
    return jsonify(result)

@app.route('/sql/table/<name>', methods=['GET'])
def sql_table_data(name):
    allowed = ['Users','Facilities','Blood_Inventory','Organ_Pledges','Requests']
    if name not in allowed:
        return jsonify({"error": "Table not allowed"}), 403
    conn = get_db()
    rows = conn.execute(f"SELECT * FROM [{name}]").fetchall()
    conn.close()
    return jsonify({"table": name, "rows": rows_to_list(rows)})

@app.route('/sql/query', methods=['POST'])
def sql_query():
    data = request.get_json()
    q = (data.get('query') or '').strip()
    if not q:
        return jsonify({"error": "No query provided"}), 400
    if not q.upper().lstrip().startswith('SELECT'):
        return jsonify({"error": "Only SELECT queries are allowed"}), 403
    for kw in ['DROP','DELETE','UPDATE','INSERT','ALTER','CREATE','ATTACH']:
        if kw in q.upper():
            return jsonify({"error": f"Keyword '{kw}' not allowed"}), 403
    try:
        conn = get_db()
        cur  = conn.execute(q)
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description] if cur.description else []
        conn.close()
        return jsonify({"query": q, "columns": cols, "rows": [dict(r) for r in rows], "count": len(rows)})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/sql/schema', methods=['GET'])
def sql_schema():
    conn = get_db()
    tables = conn.execute("SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
    schema = []
    for t in tables:
        cols = conn.execute(f"PRAGMA table_info([{t['name']}])").fetchall()
        fks  = conn.execute(f"PRAGMA foreign_key_list([{t['name']}])").fetchall()
        schema.append({
            "table": t['name'], "ddl": t['sql'],
            "columns": [{"name":c['name'],"type":c['type'],"notnull":bool(c['notnull']),"pk":bool(c['pk']),"default":c['dflt_value']} for c in cols],
            "foreign_keys": [{"col":fk['from'],"ref_table":fk['table'],"ref_col":fk['to'],"on_delete":fk['on_delete']} for fk in fks]
        })
    conn.close()
    return jsonify(schema)


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
if __name__ == '__main__':
    init_db()
    print("🚀 Server running at http://127.0.0.1:5000")
    app.run(debug=True, port=5000)
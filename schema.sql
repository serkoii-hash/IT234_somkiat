DROP TABLE IF EXISTS loans;
DROP TABLE IF EXISTS equipment;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS borrowers;
DROP TABLE IF EXISTS staff;

CREATE TABLE categories (
    category_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name TEXT    NOT NULL UNIQUE,
    max_loan_days INTEGER NOT NULL CHECK (max_loan_days > 0)
);

CREATE TABLE equipment (
    equipment_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id    INTEGER NOT NULL,
    asset_code     TEXT    NOT NULL UNIQUE,
    equipment_name TEXT    NOT NULL,
    condition      TEXT    NOT NULL DEFAULT 'ปกติ' CHECK (condition IN ('ปกติ','ชำรุด')),
    purchase_date  DATE,
    FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE RESTRICT
);

CREATE TABLE borrowers (
    borrower_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    student_code TEXT NOT NULL UNIQUE,
    full_name    TEXT NOT NULL,
    department   TEXT NOT NULL,
    phone        TEXT
);

CREATE TABLE staff (
    staff_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_name TEXT NOT NULL,
    position   TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE
);

CREATE TABLE loans (
    loan_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_id INTEGER NOT NULL,
    borrower_id  INTEGER NOT NULL,
    staff_id     INTEGER NOT NULL,
    loan_date    DATE    NOT NULL,
    due_date     DATE    NOT NULL,
    return_date  DATE,
    note         TEXT,
    CHECK (due_date >= loan_date),
    CHECK (return_date IS NULL OR return_date >= loan_date),
    FOREIGN KEY (equipment_id) REFERENCES equipment(equipment_id) ON DELETE RESTRICT,
    FOREIGN KEY (borrower_id)  REFERENCES borrowers(borrower_id)  ON DELETE RESTRICT,
    FOREIGN KEY (staff_id)     REFERENCES staff(staff_id)         ON DELETE RESTRICT
);

-- อุปกรณ์ 1 ชิ้น มีรายการที่ยังไม่คืนได้เพียง 1 รายการ
CREATE UNIQUE INDEX idx_one_open_loan ON loans(equipment_id) WHERE return_date IS NULL;

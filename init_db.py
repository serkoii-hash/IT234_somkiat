"""สร้างฐานข้อมูลใหม่พร้อมข้อมูลจำลอง (ข้อมูลเดิมจะถูกลบ)  รัน: python init_db.py"""
import os
import sqlite3
from datetime import date, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

categories = [("โน้ตบุ๊ก", 7), ("แท็บเล็ต", 7), ("โปรเจกเตอร์", 3), ("กล้องถ่ายภาพ", 3),
              ("ไมโครโฟน", 3), ("อุปกรณ์เครือข่าย", 14), ("จอมอนิเตอร์", 14),
              ("บอร์ดทดลอง", 14), ("สายและอะแดปเตอร์", 7), ("อุปกรณ์เก็บข้อมูล", 7)]

# (category_id, asset_code, name, condition, purchase_date)
equipment = [
    (1, "NB-001", "Lenovo ThinkPad E14", "ปกติ", "2025-03-10"),
    (1, "NB-002", "Acer Aspire 5", "ปกติ", "2024-08-15"),
    (2, "TB-001", "iPad 10th Gen", "ปกติ", "2025-01-20"),
    (3, "PJ-001", "Epson EB-X51", "ปกติ", "2023-11-05"),
    (4, "CM-001", "Canon EOS R50", "ปกติ", "2025-06-12"),
    (5, "MC-001", "Rode Wireless GO II", "ปกติ", "2024-02-28"),
    (6, "NW-001", "Cisco Catalyst 2960", "ปกติ", "2022-09-01"),
    (6, "NW-002", "MikroTik hAP ax2", "ปกติ", "2025-02-14"),
    (7, "MN-001", "Dell P2424H", "ปกติ", "2024-05-19"),
    (8, "BD-001", "Raspberry Pi 5", "ปกติ", "2025-07-01"),
    (8, "BD-002", "Arduino Uno R4", "ปกติ", "2025-07-01"),
    (9, "AD-001", "USB-C Hub 7-in-1", "ชำรุด", "2023-04-22"),
    (10, "ST-001", "Samsung T7 SSD 1TB", "ปกติ", None),
]

borrowers = [(f"DEMO{i:03d}", f"นักศึกษาตัวอย่าง {i}",
              ["เทคโนโลยีสารสนเทศ", "วิทยาการคอมพิวเตอร์", "นิเทศศาสตร์"][i % 3],
              None if i % 4 == 0 else f"000-000-{i:04d}") for i in range(1, 13)]

positions = ["เจ้าหน้าที่ห้องปฏิบัติการ", "ผู้ดูแลระบบ", "เจ้าหน้าที่พัสดุ"]
staff = [(f"เจ้าหน้าที่ตัวอย่าง {i}", positions[i % 3], f"staff{i:02d}@example.com")
         for i in range(1, 11)]


def build(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    with open(os.path.join(BASE_DIR, "schema.sql"), encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.executemany("INSERT INTO categories(category_name,max_loan_days) VALUES(?,?)", categories)
    conn.executemany("INSERT INTO equipment(category_id,asset_code,equipment_name,condition,purchase_date) VALUES(?,?,?,?,?)", equipment)
    conn.executemany("INSERT INTO borrowers(student_code,full_name,department,phone) VALUES(?,?,?,?)", borrowers)
    conn.executemany("INSERT INTO staff(staff_name,position,email) VALUES(?,?,?)", staff)

    today = date.today()
    days = lambda n: (today - timedelta(days=n)).isoformat()
    # (equipment, borrower, staff, ยืมเมื่อกี่วันก่อน, ยืมกี่วัน, คืนเมื่อกี่วันก่อน, หมายเหตุ)
    loans = [
        (1, 1, 1, 40, 7, 34, None), (2, 2, 2, 35, 7, 29, None),
        (3, 3, 3, 30, 7, 24, None), (4, 4, 1, 25, 3, 23, "ใช้นำเสนองาน"),
        (5, 5, 2, 20, 3, 18, None), (6, 6, 3, 18, 3, 15, None),
        (7, 7, 4, 16, 14, 5, "ใช้ในวิชาเครือข่าย"),
        (1, 8, 5, 12, 7, None, "ทำโครงงาน"), (3, 9, 6, 2, 7, None, None),
        (5, 10, 7, 6, 3, None, "ถ่ายกิจกรรมคณะ"), (8, 11, 8, 3, 14, None, None),
        (10, 12, 9, 1, 14, None, "ทดลอง IoT"),
    ]
    for e, b, s, ago, length, returned, note in loans:
        conn.execute("INSERT INTO loans(equipment_id,borrower_id,staff_id,loan_date,due_date,return_date,note) VALUES(?,?,?,?,?,?,?)",
                     (e, b, s, days(ago), days(ago - length),
                      None if returned is None else days(returned), note))
    conn.commit()
    conn.close()


if __name__ == "__main__":
    build()
    print("สร้าง database.db เรียบร้อย")

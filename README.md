# ระบบยืม-คืนอุปกรณ์ IT (IT234 Mini-Project)

## รันในเครื่อง
    pip install -r requirements.txt
    python app.py
เปิด http://127.0.0.1:5000

รีเซ็ตข้อมูลจำลอง (ข้อมูลเดิมจะหาย): `python init_db.py`

## โครงสร้าง
- app.py : Flask และ SQL ทั้งหมด
- schema.sql : โครงสร้าง 5 ตาราง
- init_db.py : สร้าง database.db พร้อมข้อมูลจำลอง
- database.db : ฐานข้อมูล SQLite
- templates/ : หน้าเว็บ
- er_diagram.png / er_diagram.dbml : ER Diagram (วางไฟล์ dbml ใน dbdiagram.io ได้)

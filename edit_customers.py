import re
from pathlib import Path

p = Path(r"C:\Users\FOXY\Desktop\Greg_Managment\app.py")
s = p.read_text(encoding="utf-8")

# Add QCheckBox import if missing
if "QCheckBox" not in s:
    s = s.replace("    QDialog,\n", "    QDialog,\n    QCheckBox,\n")

# Update Laser Printing Paper prices
laser_block = """LASER_PAPER_ITEMS = [
    (\"A4 Colored (Front)\", 3.5),
    (\"A4 Black & White (Front)\", 2.5),
    (\"A4 Colored (Front & Back)\", 5.0),
    (\"A4 Black & White (Front & Back)\", 4.0),
    (\"A3 Colored (Front & Back)\", 15.0),
    (\"A3 Black & White (Front & Back)\", 10.0),
    (\"Photocopy A4 Colored\", 3.5),
    (\"Photocopy A4 Black & White\", 1.5),
    (\"Photocopy A3 Colored\", 7.0),
    (\"Photocopy A3 Black & White\", 3.0),
]
"""

s = re.sub(r"LASER_PAPER_ITEMS = \[[^\n]*\]\n", laser_block, s, count=1)

# Customers tab: add Delete column and button
s = s.replace("QTableWidget(0, 4)", "QTableWidget(0, 5)")
s = s.replace('["Name", "Phone", "Balance", "View Details"]', '["Name", "Phone", "Balance", "View Details", "Delete"]')

if "def delete_customer" not in s:
    s = s.replace(
        "            view_btn.clicked.connect(lambda _, c=cid: self.view_details(c))\n            self.table.setCellWidget(r, 3, view_btn)\n",
        "            view_btn.clicked.connect(lambda _, c=cid: self.view_details(c))\n            self.table.setCellWidget(r, 3, view_btn)\n\n            del_btn = QPushButton(\"Delete\")\n            del_btn.setObjectName(\"neutral\")\n            del_btn.clicked.connect(lambda _, c=cid: self.delete_customer(c))\n            self.table.setCellWidget(r, 4, del_btn)\n",
    )

    insert_point = s.find("    def view_details(self, customer_id: int):")
    if insert_point != -1:
        extra = """
    def delete_customer(self, customer_id: int):
        confirm = QMessageBox.question(
            self, "Delete Customer", "Delete this customer and all debts?", QMessageBox.Yes | QMessageBox.No
        )
        if confirm != QMessageBox.Yes:
            return
        cur = self.db.cursor()
        cur.execute("DELETE FROM customer_debts WHERE customer_id = ?", (customer_id,))
        cur.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
        self.db.commit()
        self.load_customers()

"""
        s = s[:insert_point] + extra + s[insert_point:]

p.write_text(s, encoding="utf-8")
print("updated")

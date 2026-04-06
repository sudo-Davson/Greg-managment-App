import re
from pathlib import Path

p = Path(r"C:\Users\FOXY\Desktop\Greg_Managment\app.py")
text = p.read_text(encoding="utf-8")

# Add constants if missing
if "BACKUP_DIR" not in text:
    text = text.replace('CLOSURE_DIR = "closures"\n', 'CLOSURE_DIR = "closures"\nBACKUP_DIR = "backups"\nBACKUP_INTERVAL_MIN = 5\n')

# Ensure imports
if "import shutil" not in text:
    text = text.replace('import os\n', 'import os\nimport shutil\n')
if "QTimer" not in text:
    text = text.replace('from PySide6.QtCore import Qt, QDate\n', 'from PySide6.QtCore import Qt, QDate, QTimer\n')
if "QCheckBox" not in text:
    text = text.replace('    QDialog,\n', '    QDialog,\n    QCheckBox,\n')

# Insert helper functions after export_html_pdf
if "def order_number" not in text:
    insert = """

def order_number(order_id: int, created_at: str) -> str:
    if not created_at:
        return f"ORD-{order_id:06d}"
    date_part = created_at.split('T')[0].replace('-', '')
    return f"ORD-{date_part}-{order_id:06d}"


def backup_database():
    if not os.path.exists(DB_FILE):
        return
    ensure_dir(BACKUP_DIR)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    dest = os.path.join(BACKUP_DIR, f"orders_{stamp}.db")
    shutil.copy2(DB_FILE, dest)
"""
    text = re.sub(r"def export_html_pdf\([\s\S]*?doc\.print\(printer\)\n\n", lambda m: m.group(0) + insert + "\n", text, count=1)

# Update Laser Printing Paper items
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
text = re.sub(r"LASER_PAPER_ITEMS = \[[^\n]*\]\n", laser_block, text, count=1)

# Add order number to History table
text = text.replace('QTableWidget(0, 6)', 'QTableWidget(0, 7)')
text = text.replace('["ID", "Date", "Total", "Items", "View Details", "Delete"]',
                    '["Order No", "Date", "Total", "Items", "View Details", "Delete"]')

# Update History load_orders row mapping
text = text.replace('self.table.setItem(r, 0, QTableWidgetItem(str(order_id)))',
                    'self.table.setItem(r, 0, QTableWidgetItem(order_number(order_id, created_at)))')
text = text.replace('self.table.setItem(r, 1, QTableWidgetItem(created_at))',
                    'self.table.setItem(r, 1, QTableWidgetItem(created_at))')

# Customers tab add delete column
text = text.replace('QTableWidget(0, 4)', 'QTableWidget(0, 5)')
text = text.replace('["Name", "Phone", "Balance", "View Details"]',
                    '["Name", "Phone", "Balance", "View Details", "Delete"]')

if "def delete_customer" not in text:
    text = text.replace(
        '            view_btn.clicked.connect(lambda _, c=cid: self.view_details(c))\n            self.table.setCellWidget(r, 3, view_btn)\n',
        '            view_btn.clicked.connect(lambda _, c=cid: self.view_details(c))\n            self.table.setCellWidget(r, 3, view_btn)\n\n            del_btn = QPushButton("Delete")\n            del_btn.setObjectName("neutral")\n            del_btn.clicked.connect(lambda _, c=cid: self.delete_customer(c))\n            self.table.setCellWidget(r, 4, del_btn)\n',
    )

    insert_point = text.find('    def view_details(self, customer_id: int):')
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
        text = text[:insert_point] + extra + text[insert_point:]

# Add backup timer in MainInterface __init__
if "self.backup_timer" not in text:
    text = text.replace('        self.tabs = tabs\n',
                        '        self.tabs = tabs\n\n        self.backup_timer = QTimer(self)\n        self.backup_timer.timeout.connect(self.backup_tick)\n        self.backup_timer.start(BACKUP_INTERVAL_MIN * 60 * 1000)\n')

# Add backup_tick method
if "def backup_tick" not in text:
    text = text.replace('    def show_receipt(self):\n',
                        '    def backup_tick(self):\n        try:\n            backup_database()\n        except Exception:\n            pass\n\n    def show_receipt(self):\n')

# Add search boxes for History and Customers
if "Order Search" not in text:
    text = text.replace('        orders_layout = QVBoxLayout(orders_tab)\n\n        self.table = QTableWidget(0, 7)\n',
                        '        orders_layout = QVBoxLayout(orders_tab)\n\n        search_row = QHBoxLayout()\n        search_label = QLabel("Order Search")\n        self.order_search = QLineEdit()\n        self.order_search.setPlaceholderText("Search by order no, date, amount...")\n        self.order_search.textChanged.connect(self.filter_orders)\n        search_row.addWidget(search_label)\n        search_row.addWidget(self.order_search)\n\n        self.table = QTableWidget(0, 7)\n')
    text = text.replace('        orders_layout.addWidget(self.table)\n',
                        '        orders_layout.addLayout(search_row)\n        orders_layout.addWidget(self.table)\n')

    text = text.replace('    def load_orders(self):\n',
                        '    def filter_orders(self):\n        query = self.order_search.text().strip().lower()\n        for row in range(self.table.rowCount()):\n            visible = False\n            for col in range(self.table.columnCount()):\n                item = self.table.item(row, col)\n                if item and query in item.text().lower():\n                    visible = True\n                    break\n            self.table.setRowHidden(row, not visible)\n\n    def load_orders(self):\n')

if "Customer Search" not in text:
    text = text.replace('        layout = QVBoxLayout(self)\n\n        self.table = QTableWidget(0, 5)\n',
                        '        layout = QVBoxLayout(self)\n\n        search_row = QHBoxLayout()\n        search_label = QLabel("Customer Search")\n        self.customer_search = QLineEdit()\n        self.customer_search.setPlaceholderText("Search by name or phone")\n        self.customer_search.textChanged.connect(self.filter_customers)\n        search_row.addWidget(search_label)\n        search_row.addWidget(self.customer_search)\n\n        self.table = QTableWidget(0, 5)\n')
    text = text.replace('        layout.addWidget(self.table)\n',
                        '        layout.addLayout(search_row)\n        layout.addWidget(self.table)\n')
    text = text.replace('    def load_customers(self):\n',
                        '    def filter_customers(self):\n        query = self.customer_search.text().strip().lower()\n        for row in range(self.table.rowCount()):\n            visible = False\n            for col in range(self.table.columnCount()):\n                item = self.table.item(row, col)\n                if item and query in item.text().lower():\n                    visible = True\n                    break\n            self.table.setRowHidden(row, not visible)\n\n    def load_customers(self):\n')

p.write_text(text, encoding="utf-8")
print("updated")

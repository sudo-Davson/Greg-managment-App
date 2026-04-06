import re
from pathlib import Path

path = Path(r"C:\Users\FOXY\Desktop\Greg_Managment\app.py")
text = path.read_text(encoding="utf-8")

if "QCheckBox" not in text:
    text = text.replace("    QDialog,\n", "    QDialog,\n    QCheckBox,\n")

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

new_class = r'''class ChangeCalculatorTab(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.current_items = []
        self.order_total = 0.0
        self.outstanding_balance = 0.0

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel("Change Calculator")
        title.setObjectName("title")

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)

        self.order_total_label = QLabel("Order Total: 0.00")
        self.order_total_label.setObjectName("success")

        self.amount_due = QLineEdit()
        self.amount_due.setPlaceholderText("Amount Due")
        self.amount_due.setReadOnly(True)

        self.amount_paid = QLineEdit()
        self.amount_paid.setPlaceholderText("Amount Paid")

        self.apply_balance = QCheckBox("Apply Outstanding Balance")
        self.apply_balance.setChecked(True)
        self.apply_balance.stateChanged.connect(self.update_due)

        validator = QDoubleValidator(0.0, 100000000, 2)
        self.amount_due.setValidator(validator)
        self.amount_paid.setValidator(validator)

        self.change_label = QLabel("Change: 0.00")
        self.change_label.setObjectName("success")

        grid.addWidget(self.order_total_label, 0, 0)
        grid.addWidget(self.apply_balance, 0, 1)
        grid.addWidget(QLabel("Amount Due"), 1, 0)
        grid.addWidget(self.amount_due, 1, 1)
        grid.addWidget(QLabel("Amount Paid"), 2, 0)
        grid.addWidget(self.amount_paid, 2, 1)
        grid.addWidget(self.change_label, 3, 0)

        customer_title = QLabel("Customer Details")
        customer_title.setObjectName("title")

        customer_grid = QGridLayout()
        customer_grid.setHorizontalSpacing(8)

        self.customer_select = QComboBox()
        self.customer_select.setPlaceholderText("Select customer")
        self.customer_select.currentIndexChanged.connect(self.on_customer_selected)

        self.customer_name = QLineEdit()
        self.customer_name.setPlaceholderText("Customer Name")
        self.customer_phone = QLineEdit()
        self.customer_phone.setPlaceholderText("Phone (optional)")

        self.balance_label = QLabel("Outstanding Balance: 0.00")
        self.balance_label.setObjectName("success")

        record_btn = QPushButton("Record Payment")
        record_btn.setObjectName("success")
        record_btn.clicked.connect(self.record_payment)

        customer_grid.addWidget(QLabel("Existing Customer"), 0, 0)
        customer_grid.addWidget(self.customer_select, 0, 1)
        customer_grid.addWidget(QLabel("Name"), 1, 0)
        customer_grid.addWidget(self.customer_name, 1, 1)
        customer_grid.addWidget(QLabel("Phone"), 2, 0)
        customer_grid.addWidget(self.customer_phone, 2, 1)
        customer_grid.addWidget(self.balance_label, 3, 0)
        customer_grid.addWidget(record_btn, 3, 1)

        self.amount_paid.textChanged.connect(self.update_change)

        layout.addWidget(title)
        layout.addLayout(grid)
        layout.addSpacing(10)
        layout.addWidget(customer_title)
        layout.addLayout(customer_grid)
        layout.addStretch()

        self.load_customers()
        self.update_due()

    def load_customers(self):
        self.customer_select.blockSignals(True)
        self.customer_select.clear()
        self.customer_select.addItem("New Customer", None)
        cur = self.db.cursor()
        cur.execute("SELECT id, name, phone FROM customers ORDER BY name")
        for cid, name, phone in cur.fetchall():
            label = name
            if phone:
                label = f"{name} ({phone})"
            self.customer_select.addItem(label, cid)
        self.customer_select.blockSignals(False)
        self.update_balance(None)

    def on_customer_selected(self):
        customer_id = self.customer_select.currentData()
        if customer_id is None:
            self.customer_name.setText("")
            self.customer_phone.setText("")
            self.update_balance(None)
            return
        cur = self.db.cursor()
        cur.execute("SELECT name, phone FROM customers WHERE id = ?", (customer_id,))
        row = cur.fetchone()
        if not row:
            return
        name, phone = row
        self.customer_name.setText(name)
        self.customer_phone.setText(phone or "")
        self.update_balance(customer_id)

    def update_balance(self, customer_id):
        if customer_id is None:
            self.outstanding_balance = 0.0
            self.balance_label.setText("Outstanding Balance: 0.00")
            self.update_due()
            return
        cur = self.db.cursor()
        cur.execute("SELECT COALESCE(SUM(amount_due - amount_paid), 0) FROM customer_debts WHERE customer_id = ?", (customer_id,))
        self.outstanding_balance = float(cur.fetchone()[0] or 0.0)
        self.balance_label.setText(f"Outstanding Balance: {money(self.outstanding_balance)}")
        self.update_due()

    def update_due(self):
        total_due = self.order_total
        if self.apply_balance.isChecked():
            total_due += self.outstanding_balance
        self.amount_due.setText(money(total_due))
        self.update_change()

    def update_change(self):
        paid = parse_float(self.amount_paid.text() or "0")
        due = parse_float(self.amount_due.text() or "0")
        change = paid - due
        self.change_label.setText(f"Change: {money(change)}")

    def set_order_context(self, items, total):
        self.current_items = items
        self.order_total = total
        self.order_total_label.setText(f"Order Total: {money(total)}")
        self.update_due()

    def record_payment(self):
        if self.order_total <= 0:
            QMessageBox.warning(self, "Invalid", "Order total must be greater than 0.")
            return

        paid = parse_float(self.amount_paid.text() or "0")
        total_due = parse_float(self.amount_due.text() or "0")
        if paid <= 0:
            QMessageBox.warning(self, "Invalid", "Amount paid must be greater than 0.")
            return

        name = self.customer_name.text().strip()
        phone = self.customer_phone.text().strip()
        customer_id = self.customer_select.currentData()

        if customer_id is None and not name:
            QMessageBox.warning(self, "Customer Required", "Please enter customer name.")
            return

        cur = self.db.cursor()
        if customer_id is None:
            cur.execute("INSERT INTO customers (name, phone, created_at) VALUES (?, ?, ?)", (name, phone, datetime.now().isoformat(timespec="seconds")))
            customer_id = cur.lastrowid
        else:
            cur.execute("UPDATE customers SET name = ?, phone = ? WHERE id = ?", (name, phone, customer_id))

        if paid < self.order_total:
            items_json = json.dumps(self.current_items)
            cur.execute("INSERT INTO customer_debts (customer_id, created_at, amount_due, amount_paid, items_json) VALUES (?, ?, ?, ?, ?)", (customer_id, datetime.now().isoformat(timespec="seconds"), self.order_total, paid, items_json))
            self.db.commit()
            self.load_customers()
            self.update_balance(customer_id)
            QMessageBox.information(self, "Recorded", "Debt recorded for this order.")
            return

        payment_to_balance = 0.0
        if self.apply_balance.isChecked() and self.outstanding_balance > 0:
            payment_to_balance = min(self.outstanding_balance, paid - self.order_total)

        if payment_to_balance > 0:
            items_json = json.dumps(self.current_items)
            cur.execute("INSERT INTO customer_debts (customer_id, created_at, amount_due, amount_paid, items_json) VALUES (?, ?, ?, ?, ?)", (customer_id, datetime.now().isoformat(timespec="seconds"), 0.0, payment_to_balance, items_json))

        self.db.commit()
        self.load_customers()
        self.update_balance(customer_id)

        if paid >= total_due:
            QMessageBox.information(self, "Recorded", "Payment recorded. Change can be returned.")
        else:
            QMessageBox.information(self, "Recorded", "Payment recorded. Remaining balance updated.")
'''

text = re.sub(r"class ChangeCalculatorTab\(QWidget\):[\s\S]*?class CustomersTab", new_class + "\n\nclass CustomersTab", text, count=1)

path.write_text(text, encoding="utf-8")

import json
import math
import os
import shutil
import sqlite3
from datetime import datetime

from PySide6.QtCore import Qt, QDate, QTimer, QUrl, QSizeF
from PySide6.QtGui import QDoubleValidator, QTextDocument, QPixmap, QPageSize
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QCheckBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

APP_TITLE = "Greg Management"
BASE_DIR = os.path.dirname(__file__)
PASSWORD = "admin"  # Change this password as needed
DB_FILE = os.path.join(BASE_DIR, "orders.db")
CLOSURE_DIR = os.path.join(BASE_DIR, "closures")
RECEIPT_DIR = os.path.join(BASE_DIR, "receipts")
BACKUP_DIR = os.path.join(BASE_DIR, "backups")
BACKUP_INTERVAL_MIN = 5
LOGO_PATH = os.path.join(os.path.dirname(__file__), "tyu.png")

ACCENT = "#FF5900"
SUCCESS = "#197B00"
TEXT = "#000000"
BG = "#FFFFFF"

UNIT_FACTORS_TO_INCH = {
    "in": 1.0,
    "ft": 12.0,
    "cm": 0.3937007874,
    "m": 39.37007874,
    "mm": 0.03937007874,
}

LARGE_FORMAT_ITEMS = [
    ("Sav", 2.4),
    ("Flexy", 2.9),
    ("One Way", 6.5),
    ("Reflective", 7.0),
    ("Transparent Sav", 2.8),
    ("Blue Back", 2.5),
]

LASER_PAPER_ITEMS = [
    ("A4 Colored (Front)", 3.5),
    ("A4 Black & White (Front)", 2.5),
    ("A4 Colored (Front & Back)", 5.0),
    ("A4 Black & White (Front & Back)", 4.0),
    ("A3 Colored (Front & Back)", 15.0),
    ("A3 Black & White (Front & Back)", 10.0),
    ("Photocopy A4 Colored", 3.5),
    ("Photocopy A4 Black & White", 1.5),
    ("Photocopy A3 Colored", 7.0),
    ("Photocopy A3 Black & White", 3.0),
]
LASER_CARD_ITEMS = [("A4", 10.0), ("A3", 20.0)]
INKJET_ITEMS = [
    ("A4", 15.0),
    ("A3", 30.0),
    ("5X7 Picture", 5.0),
    ("Passport Picture", 20.0),
]
OTHER_SERVICES_ITEMS = [
    ("Printing DTF A4", 6.0),
    ("Printing DTF A3", 12.0),
    ("Printing DTF A2", 18.0),
    ("UVDTF A4", 30.0),
    ("UVDTF A3", 60.0),
    ("Heating of Shirt F/B A4", 5.0),
    ("Heating of Shirt F/B A3", 10.0),
    ("Key Holders", 15.0),
    ("Hankerchief Printing", 8.0),
]


def money(value: float) -> str:
    return f"{value:.2f}"


def parse_float(text: str) -> float:
    if not text:
        return 0.0
    return float(text.replace(",", "."))


def format_number(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def round_up_if_over_half(value: float) -> float:
    frac = value - math.floor(value)
    if frac > 0.5:
        return float(math.ceil(value))
    return float(math.floor(value))


def convert_value(value: float, from_unit: str, to_unit: str) -> float:
    if from_unit == to_unit:
        return value
    inches = value * UNIT_FACTORS_TO_INCH[from_unit]
    return inches / UNIT_FACTORS_TO_INCH[to_unit]


def wrap_scroll(widget: QWidget) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(widget)
    scroll.setFrameShape(QScrollArea.NoFrame)
    return scroll


def ensure_dir(path: str):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)


def export_html_pdf(html: str, filepath: str):
    doc = QTextDocument()
    doc.setHtml(html)
    width_pt = 148.0 / 25.4 * 72.0
    height_pt = 105.0 / 25.4 * 72.0
    doc.setPageSize(QSizeF(width_pt, height_pt))

    printer = QPrinter(QPrinter.HighResolution)
    printer.setOutputFormat(QPrinter.PdfFormat)
    printer.setOutputFileName(filepath)
    printer.setPageSize(QPageSize(QSizeF(148.0, 105.0), QPageSize.Millimeter))
    doc.print_(printer)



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


class ReceiptDialog(QDialog):
    def __init__(self, receipt_html: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Customer Receipt")
        self.resize(700, 600)

        layout = QVBoxLayout(self)
        self.text = QTextEdit()
        self.text.setReadOnly(True)
        self.text.setHtml(receipt_html)

        btn_row = QHBoxLayout()
        export_btn = QPushButton("Export PDF")
        print_btn = QPushButton("Print Receipt")
        close_btn = QPushButton("Close")
        close_btn.setObjectName("neutral")

        export_btn.clicked.connect(self.export_pdf)
        print_btn.clicked.connect(self.print_receipt)
        close_btn.clicked.connect(self.accept)

        btn_row.addWidget(export_btn)
        btn_row.addWidget(print_btn)
        btn_row.addWidget(close_btn)

        layout.addWidget(self.text)
        layout.addLayout(btn_row)

    def export_pdf(self):
        try:
            ensure_dir(RECEIPT_DIR)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            default_path = os.path.join(RECEIPT_DIR, f"receipt_{stamp}.pdf")

            # Always save a copy to receipts folder
            export_html_pdf(self.text.toHtml(), default_path)

            # Optional: allow user to choose another location
            path, _ = QFileDialog.getSaveFileName(
                self, "Export Receipt", default_path, "PDF Files (*.pdf)"
            )
            if path:
                if not path.lower().endswith(".pdf"):
                    path += ".pdf"
                ensure_dir(os.path.dirname(path))
                try:
                    shutil.copy2(default_path, path)
                except Exception:
                    export_html_pdf(self.text.toHtml(), path)

            if os.path.exists(default_path) and os.path.getsize(default_path) > 0:
                QMessageBox.information(self, "Export", f"Receipt saved.\n{default_path}")
            else:
                QMessageBox.warning(self, "Export Failed", "Receipt export failed. Please try another location.")
        except Exception as exc:
            QMessageBox.critical(self, "Export Error", f"Export failed: {exc}")

    def print_receipt(self):
        printer = QPrinter(QPrinter.HighResolution)
        printer.setPageSize(QPageSize(QSizeF(148.0, 105.0), QPageSize.Millimeter))
        dialog = QPrintDialog(printer, self)
        if dialog.exec() == QDialog.Accepted:
            self.text.document().print_(printer)
            QMessageBox.information(self, "Print", "Receipt sent to printer.")



def logo_pixmap(max_width: int = 180) -> QPixmap | None:
    if not os.path.exists(LOGO_PATH):
        return None
    pix = QPixmap(LOGO_PATH)
    if pix.isNull():
        return None
    return pix.scaledToWidth(max_width, Qt.SmoothTransformation)


def logo_html(width: int = 140) -> str:
    if not os.path.exists(LOGO_PATH):
        return ""
    url = QUrl.fromLocalFile(LOGO_PATH).toString()
    return f"<img src='{url}' width='{width}' />"
class LoginPage(QWidget):
    def __init__(self, on_login):
        super().__init__()
        self.on_login = on_login

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(30, 30, 30, 30)
        container_layout.setSpacing(14)

        logo_label = QLabel()
        logo = logo_pixmap(160)
        if logo:
            logo_label.setPixmap(logo)
            logo_label.setAlignment(Qt.AlignCenter)
        else:
            logo_label.setFixedHeight(0)

        title = QLabel("Welcome")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignCenter)

        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("Enter password")

        login_btn = QPushButton("Login")
        login_btn.setFixedHeight(36)
        login_btn.clicked.connect(self.try_login)

        container_layout.addWidget(logo_label)
        container_layout.addWidget(title)
        container_layout.addWidget(self.password)
        container_layout.addWidget(login_btn)

        container.setFixedWidth(320)
        layout.addWidget(container, alignment=Qt.AlignCenter)

    def try_login(self):
        if self.password.text() == PASSWORD:
            self.on_login()
        else:
            QMessageBox.warning(self, "Login Failed", "Incorrect password.")


class LargeFormatRow(QWidget):
    def __init__(self, item_name: str, unit_price: float, on_add, on_message):
        super().__init__()
        self.item_name = item_name
        self.unit_price = unit_price
        self.on_add = on_add
        self.on_message = on_message
        self.last_unit_w = "in"
        self.last_unit_h = "in"

        layout = QVBoxLayout(self)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        name = QLabel(item_name)
        name.setStyleSheet("font-weight: 700;")
        name.setMinimumWidth(160)
        price = QLabel(f"Unit Price: {money(unit_price)}")
        top_row.addWidget(name)
        top_row.addWidget(price)
        top_row.addStretch()

        input_row = QGridLayout()
        input_row.setHorizontalSpacing(8)

        self.width = QLineEdit()
        self.height = QLineEdit()
        self.width.setPlaceholderText("Width")
        self.height.setPlaceholderText("Height")

        validator = QDoubleValidator(0.01, 1000000, 3)
        self.width.setValidator(validator)
        self.height.setValidator(validator)

        self.unit_w = QComboBox()
        self.unit_h = QComboBox()
        for u in UNIT_FACTORS_TO_INCH.keys():
            self.unit_w.addItem(u)
            self.unit_h.addItem(u)
        self.unit_w.setCurrentText("in")
        self.unit_h.setCurrentText("in")

        self.qty = QSpinBox()
        self.qty.setRange(1, 100000)
        self.qty.setValue(1)

        self.total = QLabel("Total: 0")
        self.total.setObjectName("success")

        add_btn = QPushButton("Add to Order")
        add_btn.clicked.connect(self.add_to_order)

        self.width.textChanged.connect(self.update_total)
        self.height.textChanged.connect(self.update_total)
        self.unit_w.currentTextChanged.connect(self.on_unit_w_changed)
        self.unit_h.currentTextChanged.connect(self.on_unit_h_changed)
        self.qty.valueChanged.connect(self.update_total)

        input_row.addWidget(QLabel("Width"), 0, 0)
        input_row.addWidget(self.width, 0, 1)
        input_row.addWidget(self.unit_w, 0, 2)
        input_row.addWidget(QLabel("Height"), 0, 3)
        input_row.addWidget(self.height, 0, 4)
        input_row.addWidget(self.unit_h, 0, 5)
        input_row.addWidget(QLabel("Qty"), 0, 6)
        input_row.addWidget(self.qty, 0, 7)
        input_row.addWidget(self.total, 1, 0)
        input_row.addWidget(add_btn, 1, 7)

        layout.addLayout(top_row)
        layout.addLayout(input_row)

    def on_unit_w_changed(self, new_unit: str):
        self._convert_input(self.width, self.last_unit_w, new_unit)
        self.last_unit_w = new_unit
        self.update_total()

    def on_unit_h_changed(self, new_unit: str):
        self._convert_input(self.height, self.last_unit_h, new_unit)
        self.last_unit_h = new_unit
        self.update_total()

    def _convert_input(self, edit: QLineEdit, from_unit: str, to_unit: str):
        text = edit.text().strip()
        if not text:
            return
        value = parse_float(text)
        if value <= 0:
            return
        converted = convert_value(value, from_unit, to_unit)
        edit.blockSignals(True)
        edit.setText(format_number(converted))
        edit.blockSignals(False)

    def compute_total(self):
        w = parse_float(self.width.text() or "0")
        h = parse_float(self.height.text() or "0")
        if w <= 0 or h <= 0:
            return 0.0
        w_in = w * UNIT_FACTORS_TO_INCH[self.unit_w.currentText()]
        h_in = h * UNIT_FACTORS_TO_INCH[self.unit_h.currentText()]
        qty = self.qty.value()
        raw_total = (w_in * h_in / 144.0) * self.unit_price * qty
        return round_up_if_over_half(raw_total)

    def update_total(self):
        total = self.compute_total()
        self.total.setText(f"Total: {format_number(total)}")

    def add_to_order(self):
        w = parse_float(self.width.text() or "0")
        h = parse_float(self.height.text() or "0")
        if w <= 0 or h <= 0:
            QMessageBox.warning(self, "Invalid Input", "Width and Height must be greater than 0.")
            return
        w_in = w * UNIT_FACTORS_TO_INCH[self.unit_w.currentText()]
        h_in = h * UNIT_FACTORS_TO_INCH[self.unit_h.currentText()]
        qty = self.qty.value()
        total = self.compute_total()
        size = f"W: {format_number(w)} {self.unit_w.currentText()}, H: {format_number(h)} {self.unit_h.currentText()}"
        self.on_add(
            {
                "category": "Large Format",
                "name": self.item_name,
                "size": size,
                "quantity": qty,
                "unit_price": self.unit_price,
                "total": total,
                "calc": {
                    "width_in": w_in,
                    "height_in": h_in,
                },
            }
        )


class ClassicRow(QWidget):
    def __init__(self, category: str, item_name: str, unit_price: float, on_add, on_message):
        super().__init__()
        self.category = category
        self.item_name = item_name
        self.unit_price = unit_price
        self.on_add = on_add
        self.on_message = on_message

        layout = QHBoxLayout(self)
        name = QLabel(item_name)
        price = QLabel(f"Unit Price: {money(unit_price)}")

        self.qty = QSpinBox()
        self.qty.setRange(1, 100000)
        self.qty.setValue(1)
        self.total = QLabel("Total: 0.00")
        self.total.setObjectName("success")

        add_btn = QPushButton("Add to Order")
        add_btn.clicked.connect(self.add_to_order)
        self.qty.valueChanged.connect(self.update_total)

        layout.addWidget(name)
        layout.addWidget(price)
        layout.addWidget(QLabel("Qty"))
        layout.addWidget(self.qty)
        layout.addWidget(self.total)
        layout.addWidget(add_btn)

    def update_total(self):
        total = self.qty.value() * self.unit_price
        self.total.setText(f"Total: {money(total)}")

    def add_to_order(self):
        qty = self.qty.value()
        if qty <= 0:
            QMessageBox.warning(self, "Invalid Input", "Quantity must be greater than 0.")
            return
        total = qty * self.unit_price
        self.on_add(
            {
                "category": self.category,
                "name": self.item_name,
                "size": "-",
                "quantity": qty,
                "unit_price": self.unit_price,
                "total": total,
                "calc": {},
            }
        )


class ChangeCalculatorTab(QWidget):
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

        self.customer_section = QWidget()
        customer_section_layout = QVBoxLayout(self.customer_section)
        customer_section_layout.setContentsMargins(0, 0, 0, 0)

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

        customer_section_layout.addWidget(customer_title)
        customer_section_layout.addLayout(customer_grid)

        self.amount_paid.textChanged.connect(self.update_change)

        layout.addWidget(title)
        layout.addLayout(grid)
        layout.addSpacing(10)
        layout.addWidget(self.customer_section)
        layout.addStretch()

        self.load_customers()
        self.update_due()
        self.update_customer_visibility(0.0)

    def filter_customers(self):
        query = self.customer_search.text().strip().lower()
        for row in range(self.table.rowCount()):
            visible = False
            for col in range(self.table.columnCount()):
                item = self.table.item(row, col)
                if item and query in item.text().lower():
                    visible = True
                    break
            self.table.setRowHidden(row, not visible)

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

    def update_customer_visibility(self, change_value: float):
        needs_customer = change_value < 0
        self.customer_section.setVisible(needs_customer)
        if not needs_customer:
            self.customer_select.setCurrentIndex(0)
            self.customer_name.setText("")
            self.customer_phone.setText("")

    def update_change(self):
        paid = parse_float(self.amount_paid.text() or "0")
        due = parse_float(self.amount_due.text() or "0")
        change = paid - due
        self.change_label.setText(f"Change: {money(change)}")
        self.update_customer_visibility(change)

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

        change = paid - total_due
        if change < 0 and customer_id is None and not name:
            QMessageBox.warning(self, "Customer Required", "Please enter customer name when payment is insufficient.")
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


class CustomersTab(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db = db

        layout = QVBoxLayout(self)

        search_row = QHBoxLayout()
        search_label = QLabel("Customer Search")
        self.customer_search = QLineEdit()
        self.customer_search.setPlaceholderText("Search by name or phone")
        self.customer_search.textChanged.connect(self.filter_customers)
        search_row.addWidget(search_label)
        search_row.addWidget(self.customer_search)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Name", "Phone", "Balance", "View Details", "Delete"])
        self.table.horizontalHeader().setStretchLastSection(True)

        layout.addLayout(search_row)
        layout.addWidget(self.table)

        self.load_customers()

    def showEvent(self, event):
        self.load_customers()
        super().showEvent(event)

    def filter_customers(self):
        query = self.customer_search.text().strip().lower()
        for row in range(self.table.rowCount()):
            visible = False
            for col in range(self.table.columnCount()):
                item = self.table.item(row, col)
                if item and query in item.text().lower():
                    visible = True
                    break
            self.table.setRowHidden(row, not visible)

    def load_customers(self):
        cur = self.db.cursor()
        cur.execute("SELECT id, name, phone FROM customers ORDER BY name")
        rows = cur.fetchall()
        self.table.setRowCount(len(rows))
        for r, (cid, name, phone) in enumerate(rows):
            balance = self.get_balance(cid)
            self.table.setItem(r, 0, QTableWidgetItem(name))
            self.table.setItem(r, 1, QTableWidgetItem(phone or ""))
            self.table.setItem(r, 2, QTableWidgetItem(money(balance)))

            view_btn = QPushButton("View Details")
            view_btn.clicked.connect(lambda _, c=cid: self.view_details(c))
            self.table.setCellWidget(r, 3, view_btn)

            del_btn = QPushButton("Delete")
            del_btn.setObjectName("neutral")
            del_btn.clicked.connect(lambda _, c=cid: self.delete_customer(c))
            self.table.setCellWidget(r, 4, del_btn)

    def get_balance(self, customer_id: int) -> float:
        cur = self.db.cursor()
        cur.execute(
            "SELECT COALESCE(SUM(amount_due - amount_paid), 0) FROM customer_debts WHERE customer_id = ?",
            (customer_id,),
        )
        return cur.fetchone()[0]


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

    def view_details(self, customer_id: int):
        cur = self.db.cursor()
        cur.execute("SELECT name, phone FROM customers WHERE id = ?", (customer_id,))
        row = cur.fetchone()
        if not row:
            return
        name, phone = row
        cur.execute(
            "SELECT created_at, amount_due, amount_paid, items_json FROM customer_debts WHERE customer_id = ? ORDER BY created_at DESC",
            (customer_id,),
        )
        debts = cur.fetchall()

        lines = []
        lines.append(f"<h2 style='color:{TEXT};'>CUSTOMER DETAILS</h2>")
        lines.append(f"<p><b>Name:</b> {name}</p>")
        if phone:
            lines.append(f"<p><b>Phone:</b> {phone}</p>")
        lines.append("<hr/>")

        total_balance = 0.0
        for created_at, amount_due, amount_paid, items_json in debts:
            balance = amount_due - amount_paid
            total_balance += balance
            lines.append(f"<p><b>Date:</b> {created_at}</p>")
            lines.append(f"<p>Due: {money(amount_due)} | Paid: {money(amount_paid)} | Balance: {money(balance)}</p>")
            items = json.loads(items_json)
            for item in items:
                lines.append(
                    f"<p>{item['category']} - {item['name']} | Qty: {item['quantity']} | Total: {money(item['total'])}</p>"
                )
            lines.append("<br/>")

        lines.append("<hr/>")
        lines.append(f"<h3 style='color:{SUCCESS};'>Total Outstanding: {money(total_balance)}</h3>")

        dlg = ReceiptDialog("\n".join(lines), self)
        dlg.exec()


class HistoryTab(QWidget):
    def __init__(self, db, on_message):
        super().__init__()
        self.db = db
        self.on_message = on_message

        layout = QVBoxLayout(self)
        tabs = QTabWidget()

        orders_tab = QWidget()
        orders_layout = QVBoxLayout(orders_tab)

        search_row = QHBoxLayout()
        search_label = QLabel("Order Search")
        self.order_search = QLineEdit()
        self.order_search.setPlaceholderText("Search by order no, date, amount...")
        self.order_search.textChanged.connect(self.filter_orders)
        search_row.addWidget(search_label)
        search_row.addWidget(self.order_search)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Order No", "Date", "Total", "Items", "View Details", "Delete"]
        )
        self.table.horizontalHeader().setStretchLastSection(True)

        close_day_btn = QPushButton("Close Day")
        close_day_btn.setObjectName("success")
        close_day_btn.clicked.connect(self.close_day)

        orders_layout.addLayout(search_row)
        orders_layout.addWidget(self.table)
        orders_layout.addWidget(close_day_btn)

        closures_tab = QWidget()
        closures_layout = QVBoxLayout(closures_tab)

        self.closures_table = QTableWidget(0, 5)
        self.closures_table.setHorizontalHeaderLabels(
            ["Date", "Total", "Orders", "View Details"]
        )
        self.closures_table.horizontalHeader().setStretchLastSection(True)

        closures_layout.addWidget(self.closures_table)

        tabs.addTab(orders_tab, "Orders")
        tabs.addTab(closures_tab, "Daily Closures")

        layout.addWidget(tabs)

        self.load_orders()
        self.load_closures()

    def filter_orders(self):
        query = self.order_search.text().strip().lower()
        for row in range(self.table.rowCount()):
            visible = False
            for col in range(self.table.columnCount()):
                item = self.table.item(row, col)
                if item and query in item.text().lower():
                    visible = True
                    break
            self.table.setRowHidden(row, not visible)

    def load_orders(self):
        cur = self.db.cursor()
        cur.execute("SELECT id, created_at, total, items_json FROM orders ORDER BY id DESC")
        rows = cur.fetchall()
        self.table.setRowCount(len(rows))
        for r, (order_id, created_at, total, items_json) in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(order_number(order_id, created_at)))
            self.table.setItem(r, 1, QTableWidgetItem(created_at))
            self.table.setItem(r, 2, QTableWidgetItem(money(total)))
            self.table.setItem(r, 3, QTableWidgetItem(str(len(json.loads(items_json)))))

            view_btn = QPushButton("View Details")
            view_btn.clicked.connect(lambda _, oid=order_id: self.view_details(oid))
            self.table.setCellWidget(r, 4, view_btn)

            del_btn = QPushButton("Delete")
            del_btn.setObjectName("neutral")
            del_btn.clicked.connect(lambda _, oid=order_id: self.delete_order(oid))
            self.table.setCellWidget(r, 5, del_btn)

    def load_closures(self):
        cur = self.db.cursor()
        cur.execute("SELECT day, total, orders_count FROM daily_closures ORDER BY day DESC")
        rows = cur.fetchall()
        self.closures_table.setRowCount(len(rows))
        for r, (day, total, orders_count) in enumerate(rows):
            self.closures_table.setItem(r, 0, QTableWidgetItem(day))
            self.closures_table.setItem(r, 1, QTableWidgetItem(money(total)))
            self.closures_table.setItem(r, 2, QTableWidgetItem(str(orders_count)))

            view_btn = QPushButton("View Details")
            view_btn.clicked.connect(lambda _, d=day: self.view_closure(d))
            self.closures_table.setCellWidget(r, 3, view_btn)

    def view_details(self, order_id):
        cur = self.db.cursor()
        cur.execute("SELECT created_at, total, items_json FROM orders WHERE id = ?", (order_id,))
        row = cur.fetchone()
        if not row:
            return
        created_at, total, items_json = row
        items = json.loads(items_json)
        receipt_html = build_receipt_html(items, total, created_at, order_id)
        dlg = ReceiptDialog(receipt_html, self)
        dlg.exec()

    def view_closure(self, day):
        cur = self.db.cursor()
        cur.execute(
            "SELECT created_at, total, items_json FROM orders_archive WHERE created_at LIKE ? ORDER BY created_at",
            (f"{day}%",),
        )
        rows = cur.fetchall()
        if not rows:
            QMessageBox.information(self, "Daily Closures", "No archived orders for this day.")
            return

        all_items = []
        daily_total = 0.0
        for created_at, total, items_json in rows:
            items = json.loads(items_json)
            all_items.append({"created_at": created_at, "items": items, "total": total})
            daily_total += total

        receipt_html = build_daily_closure_html(day, all_items, daily_total)
        dlg = ReceiptDialog(receipt_html, self)
        dlg.exec()

    def delete_order(self, order_id):
        confirm = QMessageBox.question(
            self, "Delete", "Delete this order?", QMessageBox.Yes | QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            cur = self.db.cursor()
            cur.execute("DELETE FROM orders WHERE id = ?", (order_id,))
            self.db.commit()
            self.load_orders()
            self.on_message("Order deleted successfully.")

    def close_day(self):
        today = QDate.currentDate().toString("yyyy-MM-dd")
        cur = self.db.cursor()
        cur.execute("SELECT id, created_at, total, items_json FROM orders")
        rows = cur.fetchall()

        daily_rows = []
        daily_total = 0.0
        for order_id, created_at, total, items_json in rows:
            if created_at.startswith(today):
                daily_rows.append((order_id, created_at, total, items_json))
                daily_total += total

        if not daily_rows:
            QMessageBox.information(self, "Close Day", "No orders for today.")
            return

        confirm = QMessageBox.question(
            self,
            "Close Day",
            f"Total for {today}: {money(daily_total)}. Archive these orders?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if confirm != QMessageBox.Yes:
            return

        for order_id, created_at, total, items_json in daily_rows:
            cur.execute(
                "INSERT INTO orders_archive (created_at, total, items_json) VALUES (?, ?, ?)",
                (created_at, total, items_json),
            )
            cur.execute("DELETE FROM orders WHERE id = ?", (order_id,))

        cur.execute(
            "INSERT INTO daily_closures (day, total, orders_count, created_at) VALUES (?, ?, ?, ?)",
            (today, daily_total, len(daily_rows), datetime.now().isoformat(timespec="seconds")),
        )

        ensure_dir(CLOSURE_DIR)
        receipt_html = build_daily_closure_html(today, [
            {"created_at": created_at, "items": json.loads(items_json), "total": total}
            for _, created_at, total, items_json in daily_rows
        ], daily_total)
        export_path = os.path.join(CLOSURE_DIR, f"daily_closure_{today}.pdf")
        export_html_pdf(receipt_html, export_path)

        self.db.commit()
        self.load_orders()
        self.load_closures()
        self.on_message(f"Orders archived. Daily total: {money(daily_total)}")


class MainInterface(QWidget):
    def __init__(self):
        super().__init__()
        self.order_items = []
        self.db = None
        self.init_db()

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        header = QLabel("Service Catalog")
        header.setObjectName("title")

        tabs = QTabWidget()
        tabs.addTab(self.build_large_format_tab(), "Large Format")
        tabs.addTab(self.build_classic_tab("Laser Printing Paper", LASER_PAPER_ITEMS), "Laser Printing Paper")
        tabs.addTab(self.build_classic_tab("Laser Printing Card", LASER_CARD_ITEMS), "Laser Printing Card")
        tabs.addTab(self.build_classic_tab("Inkjet PhotoCard", INKJET_ITEMS), "Inkjet PhotoCard")
        tabs.addTab(self.build_classic_tab("Other Services", OTHER_SERVICES_ITEMS), "Other Services")

        order_header = QLabel("Current Order")
        order_header.setObjectName("title")

        self.order_table = QTableWidget(0, 7)
        self.order_table.setHorizontalHeaderLabels(
            ["Category", "Item", "Size", "Quantity", "Unit Price", "Total per Item", "Action"]
        )
        self.order_table.horizontalHeader().setStretchLastSection(True)

        summary_row = QHBoxLayout()
        self.total_label = QLabel("Order Total: 0.00")
        self.total_label.setObjectName("success")
        self.total_label.setStyleSheet("font-size: 16px; font-weight: 700;")

        place_btn = QPushButton("Place Order")
        clear_btn = QPushButton("Clear Order")
        clear_btn.setObjectName("neutral")
        receipt_btn = QPushButton("Receipt")

        place_btn.clicked.connect(self.place_order)
        clear_btn.clicked.connect(self.clear_order)
        receipt_btn.clicked.connect(self.show_receipt)

        summary_row.addWidget(self.total_label)
        summary_row.addStretch()
        summary_row.addWidget(receipt_btn)
        summary_row.addWidget(place_btn)
        summary_row.addWidget(clear_btn)

        order_tabs = QTabWidget()
        order_tab = QWidget()
        order_layout = QVBoxLayout(order_tab)
        order_layout.setContentsMargins(0, 0, 0, 0)

        order_inner = QWidget()
        order_inner_layout = QVBoxLayout(order_inner)
        order_inner_layout.addWidget(self.order_table)
        order_inner_layout.addLayout(summary_row)
        order_inner_layout.addStretch()

        order_scroll = QScrollArea()
        order_scroll.setWidgetResizable(True)
        order_scroll.setFrameShape(QScrollArea.NoFrame)
        order_scroll.setWidget(order_inner)

        order_layout.addWidget(order_scroll)

        self.history_tab = HistoryTab(self.db, self.show_message)
        self.change_tab = ChangeCalculatorTab(self.db)
        self.customers_tab = CustomersTab(self.db)

        order_tabs.addTab(order_tab, "Order")
        order_tabs.addTab(self.history_tab, "History")
        order_tabs.addTab(self.change_tab, "Change Calculator")
        order_tabs.addTab(self.customers_tab, "Customers")

        self.status_label = QLabel("")
        self.status_label.setObjectName("success")

        layout.addWidget(header)

        splitter = QSplitter(Qt.Vertical)
        splitter.setChildrenCollapsible(False)
        splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        splitter.setHandleWidth(8)

        top_container = QWidget()
        top_layout = QVBoxLayout(top_container)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.addWidget(tabs)
        top_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        bottom_container = QWidget()
        bottom_layout = QVBoxLayout(bottom_container)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.addWidget(order_header)
        bottom_layout.addWidget(order_tabs)
        bottom_layout.addWidget(self.status_label)
        bottom_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        splitter.addWidget(top_container)
        splitter.addWidget(bottom_container)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        
        layout.addWidget(splitter)

        self.tabs = tabs

        self.backup_timer = QTimer(self)
        self.backup_timer.timeout.connect(self.backup_tick)
        self.backup_timer.start(BACKUP_INTERVAL_MIN * 60 * 1000)

    def init_db(self):
        self.db = sqlite3.connect(DB_FILE)
        cur = self.db.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                total REAL NOT NULL,
                items_json TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS orders_archive (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                total REAL NOT NULL,
                items_json TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_closures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                day TEXT NOT NULL,
                total REAL NOT NULL,
                orders_count INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS customer_debts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                amount_due REAL NOT NULL,
                amount_paid REAL NOT NULL,
                items_json TEXT NOT NULL,
                FOREIGN KEY(customer_id) REFERENCES customers(id)
            )
            """
        )
        self.db.commit()

    def build_large_format_tab(self):
        content = QWidget()
        layout = QVBoxLayout(content)
        for name, price in LARGE_FORMAT_ITEMS:
            row = LargeFormatRow(name, price, self.add_item, self.show_message)
            layout.addWidget(row)
        layout.addStretch()
        return wrap_scroll(content)

    def build_classic_tab(self, category, items):
        content = QWidget()
        layout = QVBoxLayout(content)
        for name, price in items:
            row = ClassicRow(category, name, price, self.add_item, self.show_message)
            layout.addWidget(row)
        layout.addStretch()
        return wrap_scroll(content)

    def show_message(self, text: str):
        self.status_label.setText(text)

    def add_item(self, item):
        self.order_items.append(item)
        self.refresh_order_table()
        self.show_message("Item added to order.")

    def refresh_order_table(self):
        self.order_table.setRowCount(len(self.order_items))
        for row, item in enumerate(self.order_items):
            self.order_table.setItem(row, 0, QTableWidgetItem(item["category"]))
            self.order_table.setItem(row, 1, QTableWidgetItem(item["name"]))
            self.order_table.setItem(row, 2, QTableWidgetItem(item["size"]))
            self.order_table.setItem(row, 3, QTableWidgetItem(str(item["quantity"])))
            self.order_table.setItem(row, 4, QTableWidgetItem(money(item["unit_price"])))
            self.order_table.setItem(row, 5, QTableWidgetItem(money(item["total"])))

            remove_btn = QPushButton("Remove")
            remove_btn.setObjectName("neutral")
            remove_btn.clicked.connect(lambda _, r=row: self.remove_item(r))
            self.order_table.setCellWidget(row, 6, remove_btn)

        total = sum(i["total"] for i in self.order_items)
        self.total_label.setText(f"Order Total: {money(total)}")
        self.change_tab.set_order_context(self.order_items, total)

    def remove_item(self, index):
        if 0 <= index < len(self.order_items):
            self.order_items.pop(index)
            self.refresh_order_table()

    def clear_order(self):
        self.order_items = []
        self.refresh_order_table()
        self.show_message("Order cleared.")

    def place_order(self):
        if not self.order_items:
            QMessageBox.warning(self, "Empty", "No items in the order.")
            return
        total = sum(i["total"] for i in self.order_items)
        payload = json.dumps(self.order_items)
        created_at = datetime.now().isoformat(timespec="seconds")
        cur = self.db.cursor()
        cur.execute(
            "INSERT INTO orders (created_at, total, items_json) VALUES (?, ?, ?)",
            (created_at, total, payload),
        )
        self.db.commit()
        self.show_message("Order saved successfully.")
        self.clear_order()
        self.history_tab.load_orders()

    def backup_tick(self):
        try:
            backup_database()
        except Exception:
            pass

    def show_receipt(self):
        if not self.order_items:
            QMessageBox.warning(self, "Empty", "No items to print a receipt.")
            return
        total = sum(i["total"] for i in self.order_items)
        receipt_html = build_receipt_html(self.order_items, total, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        dlg = ReceiptDialog(receipt_html, self)
        dlg.exec()


class AppWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(1200, 800)
        self.apply_window_icon()

        self.stack = QStackedWidget()
        self.login_page = LoginPage(self.show_main)
        self.main_page = MainInterface()

        self.stack.addWidget(self.login_page)
        self.stack.addWidget(self.main_page)

        self.setCentralWidget(self.stack)

    def show_main(self):
        self.stack.setCurrentWidget(self.main_page)

    def apply_window_icon(self):
        if not os.path.exists(LOGO_PATH):
            return
        pix = QPixmap(LOGO_PATH)
        if pix.isNull():
            return
        self.setWindowIcon(pix)


def build_receipt_html(items, total, created_at, order_id=None):
    lines = []
    lines.append(f"<html><head><style>"
                 f"body {{ font-family: 'Segoe UI', Arial, sans-serif; font-size: 10px; color: {TEXT}; margin: 4mm; }}"
                 f"h2 {{ font-size: 13px; margin: 0 0 4px 0; }}"
                 f"h3 {{ font-size: 12px; margin: 4px 0; }}"
                 f"p {{ margin: 2px 0; }}"
                 f"hr {{ margin: 4px 0; }}"
                 f"</style></head><body>")
    lines.append(f"<h2 style='color:{TEXT};'>GREG MANAGEMENT RECEIPT</h2>")
    if order_id is not None:
        lines.append(f"<p><b>Order ID:</b> {order_id}</p>")
    lines.append(f"<p><b>Date:</b> {created_at}</p>")
    lines.append("<hr/>")
    for i, item in enumerate(items, start=1):
        lines.append(f"<p><b>{i}. {item['category']} - {item['name']}</b></p>")
        lines.append(f"<p>Size: {item['size']}</p>")
        lines.append(f"<p>Qty: {item['quantity']} | Unit: {money(item['unit_price'])}</p>")
        lines.append(f"<p>Total: {money(item['total'])}</p>")
        lines.append("<br/>")
    lines.append("<hr/>")
    lines.append(f"<h3 style='color:{SUCCESS};'>Order Total: {money(total)}</h3>")
    lines.append("</body></html>")
    return "\n".join(lines)


def build_daily_closure_html(day, orders, total):
    lines = []
    lines.append(f"<h2 style='color:{TEXT};'>DAILY CLOSURE</h2>")
    lines.append(f"<p><b>Date:</b> {day}</p>")
    lines.append("<hr/>")

    for idx, order in enumerate(orders, start=1):
        lines.append(f"<p><b>Order {idx} - {order['created_at']}</b></p>")
        for item in order["items"]:
            lines.append(f"<p>{item['category']} - {item['name']} | Qty: {item['quantity']} | Total: {money(item['total'])}</p>")
        lines.append(f"<p><b>Order Total:</b> {money(order['total'])}</p>")
        lines.append("<br/>")

    lines.append("<hr/>")
    lines.append(f"<h3 style='color:{SUCCESS};'>Daily Total: {money(total)}</h3>")
    return "\n".join(lines)


def apply_styles(app: QApplication):
    app.setStyleSheet(
        f"""
        QWidget {{
            background: {BG};
            color: {TEXT};
            font-family: 'Segoe UI', Arial, sans-serif;
            font-size: 13px;
        }}
        QLabel#title {{
            font-size: 18px;
            font-weight: 700;
            color: {TEXT};
        }}
        QLabel#success {{
            color: {SUCCESS};
            font-weight: 600;
        }}
        QLineEdit, QComboBox, QSpinBox, QTextEdit {{
            background: #FFFFFF;
            border: 1px solid #D6D6D6;
            border-radius: 8px;
            padding: 6px;
        }}
        QPushButton {{
            background: {ACCENT};
            color: #FFFFFF;
            border: none;
            border-radius: 8px;
            padding: 8px 14px;
            font-weight: 600;
        }}
        QPushButton#success {{
            background: {SUCCESS};
            color: #FFFFFF;
        }}
        QPushButton#neutral {{
            background: {TEXT};
            color: #FFFFFF;
        }}
        QPushButton:hover {{
            background: #FF6B1A;
        }}
        QPushButton#success:hover {{
            background: #1B8A00;
        }}
        QPushButton#neutral:hover {{
            background: #222222;
        }}
        QPushButton:disabled {{
            background: #CCCCCC;
            color: #666666;
        }}
        QTabBar::tab {{
            background: #F2F2F2;
            color: {TEXT};
            padding: 10px 16px;
            margin-right: 4px;
            border-top-left-radius: 8px;
            border-top-right-radius: 8px;
        }}
        QTabBar::tab:selected {{
            background: {ACCENT};
            color: #FFFFFF;
        }}
        QHeaderView::section {{
            background: #F7F7F7;
            color: {TEXT};
            padding: 6px;
            border: 1px solid #E0E0E0;
        }}
        QMessageBox QLabel {{
            color: {TEXT};
        }}
        """
    )


def main():
    app = QApplication([])
    apply_styles(app)
    window = AppWindow()
    window.show()
    app.exec()


if __name__ == "__main__":
    main()












def logo_pixmap(max_width: int = 180) -> QPixmap | None:
    if not os.path.exists(LOGO_PATH):
        return None
    pix = QPixmap(LOGO_PATH)
    if pix.isNull():
        return None
    return pix.scaledToWidth(max_width, Qt.SmoothTransformation)


def logo_html(width: int = 140) -> str:
    if not os.path.exists(LOGO_PATH):
        return ""
    url = QUrl.fromLocalFile(LOGO_PATH).toString()
    return f"<img src='{url}' width='{width}' />"












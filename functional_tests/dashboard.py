"""
OctoPrint Functional Test Dashboard
=====================================
Qt6-based GUI for running, monitoring, and reviewing the 5 functional
test suites for the Fracktal Works OctoPrint fork.

Features:
  - Select individual tests or run all at once
  - Start / Stop controls
  - Real-time status updates per test
  - Detailed results view with pass/fail explanations
  - Summary statistics (total passed, failed, run time)
"""

import json
import os
import subprocess
import sys
import time
from datetime import datetime

from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

# ---------------------------------------------------------------------------
# Test definitions
# ---------------------------------------------------------------------------
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
VENV_PYTHON = os.path.join(TESTS_DIR, "..", "venv", "Scripts", "python.exe")
if not os.path.isfile(VENV_PYTHON):
    VENV_PYTHON = sys.executable

AVAILABLE_TESTS = [
    {
        "id": "gcode_parsing",
        "name": "1. GCode Parsing & Interpreter",
        "script": os.path.join(TESTS_DIR, "test_gcode_parsing.py"),
        "description": "Tests GCode analysis: Vector3D math, bounding boxes, "
                       "G0/G1 moves, relative mode, layer tracking, comment parsing.",
    },
    {
        "id": "temperature_protocol",
        "name": "2. Temperature & Serial Protocol",
        "script": os.path.join(TESTS_DIR, "test_temperature_protocol.py"),
        "description": "Tests firmware serial parsing: temperature reports (T/B/H heaters), "
                       "position reports, SD progress, GCode identification, Marlin kill errors.",
    },
    {
        "id": "printer_profile",
        "name": "3. Printer Profile Management",
        "script": os.path.join(TESTS_DIR, "test_printer_profile.py"),
        "description": "Tests printer profile system: default structure, volume, extruder config, "
                       "axes speeds, bed form factors, dict merge, Fracktal secondary heaters.",
    },
    {
        "id": "event_system",
        "name": "4. Event System & GCode Mapping",
        "script": os.path.join(TESTS_DIR, "test_event_system.py"),
        "description": "Tests event definitions and GCode-to-event mapping: server events, "
                       "printer connection, print lifecycle, file management, filament change.",
    },
    {
        "id": "print_time_estimation",
        "name": "5. Print Time Estimation",
        "script": os.path.join(TESTS_DIR, "test_print_time_estimation.py"),
        "description": "Tests print time estimation: rolling averages, stability detection, "
                       "instability handling, convergence simulation, edge cases.",
    },
]


# ---------------------------------------------------------------------------
# Worker thread – runs tests in background
# ---------------------------------------------------------------------------
class TestRunner(QThread):
    test_started = pyqtSignal(str)          # test id
    test_finished = pyqtSignal(str, dict)   # test id, result dict
    all_done = pyqtSignal(float)            # total elapsed seconds

    def __init__(self, tests_to_run):
        super().__init__()
        self._tests = tests_to_run
        self._stop_requested = False

    def request_stop(self):
        self._stop_requested = True

    def run(self):
        t0 = time.time()
        for test_info in self._tests:
            if self._stop_requested:
                break
            self.test_started.emit(test_info["id"])
            result = self._run_single(test_info)
            self.test_finished.emit(test_info["id"], result)
        elapsed = time.time() - t0
        self.all_done.emit(elapsed)

    def _run_single(self, test_info):
        try:
            proc = subprocess.run(
                [VENV_PYTHON, "-W", "ignore::UserWarning", test_info["script"]],
                capture_output=True,
                text=True,
                timeout=60,
            )
            stdout = proc.stdout.strip()
            if stdout:
                return json.loads(stdout)
            else:
                return {
                    "test_name": test_info["name"],
                    "results": [{
                        "name": "Execution",
                        "status": "FAIL",
                        "detail": f"No JSON output.\nstderr: {proc.stderr[:500]}"
                    }],
                    "passed": 0, "failed": 1, "total": 1,
                }
        except subprocess.TimeoutExpired:
            return {
                "test_name": test_info["name"],
                "results": [{"name": "Timeout", "status": "FAIL",
                             "detail": "Test exceeded 60s timeout."}],
                "passed": 0, "failed": 1, "total": 1,
            }
        except Exception as ex:
            return {
                "test_name": test_info["name"],
                "results": [{"name": "Error", "status": "FAIL",
                             "detail": str(ex)}],
                "passed": 0, "failed": 1, "total": 1,
            }


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------
class DashboardWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("OctoPrint Functional Test Dashboard – Fracktal Works")
        self.setMinimumSize(1000, 650)
        self._runner = None
        self._results = {}
        self._build_ui()

    # -- UI construction -----------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(12, 12, 12, 12)

        # Title
        title = QLabel("🖨️  OctoPrint Functional Test Dashboard")
        title.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        root_layout.addWidget(title)

        subtitle = QLabel("Fracktal Works fork  •  Automated functional tests with simulated inputs")
        subtitle.setFont(QFont("Segoe UI", 9))
        subtitle.setStyleSheet("color: #666;")
        root_layout.addWidget(subtitle)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        root_layout.addWidget(sep)

        # Main splitter: left = controls/tests, right = details
        splitter = QSplitter(Qt.Orientation.Horizontal)
        root_layout.addWidget(splitter, stretch=1)

        # ---- Left panel ----
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)

        # Test selection group
        sel_group = QGroupBox("Select Tests")
        sel_layout = QVBoxLayout(sel_group)
        self._checkboxes = {}
        for t in AVAILABLE_TESTS:
            cb = QCheckBox(t["name"])
            cb.setChecked(True)
            cb.setToolTip(t["description"])
            self._checkboxes[t["id"]] = cb
            sel_layout.addWidget(cb)

        # Select-all / deselect-all
        sel_btn_row = QHBoxLayout()
        btn_all = QPushButton("Select All")
        btn_all.clicked.connect(lambda: self._set_all_checks(True))
        btn_none = QPushButton("Deselect All")
        btn_none.clicked.connect(lambda: self._set_all_checks(False))
        sel_btn_row.addWidget(btn_all)
        sel_btn_row.addWidget(btn_none)
        sel_layout.addLayout(sel_btn_row)

        left_layout.addWidget(sel_group)

        # Controls
        ctrl_group = QGroupBox("Controls")
        ctrl_layout = QHBoxLayout(ctrl_group)
        self._btn_start = QPushButton("▶  Start")
        self._btn_start.setStyleSheet(
            "QPushButton { background-color: #27ae60; color: white; font-weight: bold; "
            "padding: 8px 16px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #2ecc71; }"
        )
        self._btn_start.clicked.connect(self._on_start)
        self._btn_stop = QPushButton("⏹  Stop")
        self._btn_stop.setEnabled(False)
        self._btn_stop.setStyleSheet(
            "QPushButton { background-color: #c0392b; color: white; font-weight: bold; "
            "padding: 8px 16px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #e74c3c; }"
            "QPushButton:disabled { background-color: #888; }"
        )
        self._btn_stop.clicked.connect(self._on_stop)
        ctrl_layout.addWidget(self._btn_start)
        ctrl_layout.addWidget(self._btn_stop)
        left_layout.addWidget(ctrl_group)

        # Progress
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._progress.setTextVisible(True)
        self._progress.setFormat("Ready")
        left_layout.addWidget(self._progress)

        # Summary
        summary_group = QGroupBox("Summary")
        summary_layout = QVBoxLayout(summary_group)
        self._lbl_status = QLabel("Status: Idle")
        self._lbl_status.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self._lbl_passed = QLabel("Passed: -")
        self._lbl_passed.setStyleSheet("color: #27ae60; font-weight: bold;")
        self._lbl_failed = QLabel("Failed: -")
        self._lbl_failed.setStyleSheet("color: #c0392b; font-weight: bold;")
        self._lbl_time = QLabel("Time: -")
        summary_layout.addWidget(self._lbl_status)
        summary_layout.addWidget(self._lbl_passed)
        summary_layout.addWidget(self._lbl_failed)
        summary_layout.addWidget(self._lbl_time)
        left_layout.addWidget(summary_group)

        left_layout.addStretch()
        splitter.addWidget(left)

        # ---- Right panel ----
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)

        right_label = QLabel("Test Results")
        right_label.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        right_layout.addWidget(right_label)

        # Results tree
        self._tree = QTreeWidget()
        self._tree.setHeaderLabels(["Test / Sub-test", "Status", "Detail"])
        self._tree.setColumnCount(3)
        header = self._tree.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self._tree.setAlternatingRowColors(True)
        self._tree.itemClicked.connect(self._on_tree_item_clicked)
        right_layout.addWidget(self._tree, stretch=2)

        # Detail text
        detail_label = QLabel("Detail View")
        detail_label.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        right_layout.addWidget(detail_label)
        self._detail_text = QTextEdit()
        self._detail_text.setReadOnly(True)
        self._detail_text.setFont(QFont("Consolas", 9))
        self._detail_text.setPlaceholderText("Click a test result above to see detailed explanation...")
        right_layout.addWidget(self._detail_text, stretch=1)

        splitter.addWidget(right)
        splitter.setSizes([320, 680])

    # -- Helpers ------------------------------------------------------------
    def _set_all_checks(self, state):
        for cb in self._checkboxes.values():
            cb.setChecked(state)

    def _selected_tests(self):
        return [t for t in AVAILABLE_TESTS if self._checkboxes[t["id"]].isChecked()]

    # -- Actions ------------------------------------------------------------
    def _on_start(self):
        selected = self._selected_tests()
        if not selected:
            self._lbl_status.setText("Status: No tests selected!")
            return

        self._results.clear()
        self._tree.clear()
        self._detail_text.clear()
        self._lbl_passed.setText("Passed: 0")
        self._lbl_failed.setText("Failed: 0")
        self._lbl_time.setText("Time: running...")
        self._lbl_status.setText("Status: Running...")
        self._progress.setValue(0)
        self._progress.setFormat("Running 0/%d" % len(selected))
        self._btn_start.setEnabled(False)
        self._btn_stop.setEnabled(True)

        # Create tree placeholders
        self._tree_items = {}
        for t in selected:
            item = QTreeWidgetItem([t["name"], "⏳ Pending", ""])
            item.setForeground(1, QColor("#f39c12"))
            self._tree.addTopLevelItem(item)
            self._tree_items[t["id"]] = item

        self._total_tests = len(selected)
        self._completed = 0

        self._runner = TestRunner(selected)
        self._runner.test_started.connect(self._on_test_started)
        self._runner.test_finished.connect(self._on_test_finished)
        self._runner.all_done.connect(self._on_all_done)
        self._runner.start()

    def _on_stop(self):
        if self._runner:
            self._runner.request_stop()
            self._lbl_status.setText("Status: Stopping...")

    def _on_test_started(self, test_id):
        item = self._tree_items.get(test_id)
        if item:
            item.setText(1, "🔄 Running")
            item.setForeground(1, QColor("#2980b9"))

    def _on_test_finished(self, test_id, result):
        self._results[test_id] = result
        self._completed += 1

        item = self._tree_items.get(test_id)
        if item:
            passed = result.get("passed", 0)
            failed = result.get("failed", 0)
            total = result.get("total", 0)

            if failed == 0:
                item.setText(1, f"✅ PASS ({passed}/{total})")
                item.setForeground(1, QColor("#27ae60"))
            else:
                item.setText(1, f"❌ FAIL ({passed}/{total})")
                item.setForeground(1, QColor("#c0392b"))

            item.setText(2, f"{passed} passed, {failed} failed")

            # Add sub-test children
            for sub in result.get("results", []):
                child = QTreeWidgetItem([
                    sub["name"],
                    "✅ PASS" if sub["status"] == "PASS" else "❌ FAIL",
                    sub["detail"][:120],
                ])
                if sub["status"] == "PASS":
                    child.setForeground(1, QColor("#27ae60"))
                else:
                    child.setForeground(1, QColor("#c0392b"))
                child.setData(0, Qt.ItemDataRole.UserRole, sub["detail"])
                item.addChild(child)

            item.setExpanded(True)

        # Update summary
        total_passed = sum(r.get("passed", 0) for r in self._results.values())
        total_failed = sum(r.get("failed", 0) for r in self._results.values())
        self._lbl_passed.setText(f"Passed: {total_passed}")
        self._lbl_failed.setText(f"Failed: {total_failed}")

        pct = int(self._completed / self._total_tests * 100)
        self._progress.setValue(pct)
        self._progress.setFormat(f"Completed {self._completed}/{self._total_tests}")

    def _on_all_done(self, elapsed):
        self._btn_start.setEnabled(True)
        self._btn_stop.setEnabled(False)

        total_passed = sum(r.get("passed", 0) for r in self._results.values())
        total_failed = sum(r.get("failed", 0) for r in self._results.values())
        total_sub = total_passed + total_failed

        self._lbl_time.setText(f"Time: {elapsed:.2f}s")
        self._progress.setValue(100)

        if total_failed == 0:
            self._lbl_status.setText(f"Status: ALL PASSED ✅  ({total_sub} sub-tests)")
            self._lbl_status.setStyleSheet("color: #27ae60; font-weight: bold;")
            self._progress.setFormat(f"All {total_sub} sub-tests passed ✅")
        else:
            self._lbl_status.setText(
                f"Status: {total_failed} FAILED ❌  ({total_passed}/{total_sub} passed)")
            self._lbl_status.setStyleSheet("color: #c0392b; font-weight: bold;")
            self._progress.setFormat(f"{total_failed} failures ❌")

    def _on_tree_item_clicked(self, item, column):
        detail = item.data(0, Qt.ItemDataRole.UserRole)
        if detail:
            self._detail_text.setPlainText(detail)
        else:
            # Top-level item: show all sub-test details
            test_id = None
            for tid, titem in self._tree_items.items():
                if titem is item:
                    test_id = tid
                    break
            if test_id and test_id in self._results:
                result = self._results[test_id]
                lines = [f"Test Suite: {result.get('test_name', test_id)}",
                         f"Passed: {result.get('passed', 0)}, "
                         f"Failed: {result.get('failed', 0)}, "
                         f"Total: {result.get('total', 0)}",
                         "=" * 60]
                for sub in result.get("results", []):
                    icon = "✅" if sub["status"] == "PASS" else "❌"
                    lines.append(f"\n{icon} {sub['name']} [{sub['status']}]")
                    lines.append(f"   {sub['detail']}")
                self._detail_text.setPlainText("\n".join(lines))
            else:
                test_info = next(
                    (t for t in AVAILABLE_TESTS
                     if self._tree_items.get(t["id"]) is item), None)
                if test_info:
                    self._detail_text.setPlainText(
                        f"Test: {test_info['name']}\n\n{test_info['description']}")


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = DashboardWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

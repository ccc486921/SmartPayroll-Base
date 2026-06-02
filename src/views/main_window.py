"""Main application window with tabbed navigation and month selector."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.app_state import AppState
from src.views.tab_calculator import TabCalculator
from src.views.tab_employee import TabEmployee
from src.views.tab_history import TabHistory
from src.views.tab_monthly_data import TabMonthlyData
from src.views.widgets.month_combo import MonthComboBox


class MainWindow(QMainWindow):
    """Top-level application window.

    Comprises a global month selector at the top and a tab widget
    occupying the main area.  Changing the month selector immediately
    updates ``AppState.current_month`` so that all other views can
    react via the ``current_month_changed`` signal.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._app_state = AppState.instance()
        self._setup_window()
        self._build_ui()
        self._connect_signals()

    # ── window basics ───────────────────────────────────────────────

    def _setup_window(self) -> None:
        self.setWindowTitle("智能薪资计算系统")
        self.resize(1280, 800)

    # ── UI construction ─────────────────────────────────────────────

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)

        # -- top bar: month selector --------------------------------
        top_layout = QHBoxLayout()
        self.month_combo = MonthComboBox()
        top_layout.addWidget(self.month_combo)
        root_layout.addLayout(top_layout)

        # -- tab widget ---------------------------------------------
        self._tab_widget = QTabWidget()

        # Tab 1: Employee management (full implementation)
        self.tab1 = TabEmployee()
        self._tab_widget.addTab(self.tab1, "📋 员工档案管理")

        # Tab 2: Monthly data import & policy config
        self.tab2 = TabMonthlyData()
        self._tab_widget.addTab(self.tab2, "📊 月度数据流转")

        # Tab 3: Batch payroll calculation
        self.tab3 = TabCalculator()
        self._tab_widget.addTab(self.tab3, "⚡ 一键智能算薪")

        # Tab 4: History query (includes export)
        self.tab4 = TabHistory()
        self._tab_widget.addTab(self.tab4, "🔍 历史明细查询(含导出)")

        root_layout.addWidget(self._tab_widget)

    # ── signal wiring ──────────────────────────────────────────────

    def _connect_signals(self) -> None:
        self.month_combo.month_changed.connect(self._on_month_changed)

    def _on_month_changed(self, month: str) -> None:
        self._app_state.current_month = month

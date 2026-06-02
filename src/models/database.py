"""Database connection management and schema creation."""

import os
import shutil
import sqlite3
from datetime import datetime

from src.utils.sqlite_decimal import register as register_decimal


def get_app_data_dir() -> str:
    """Return the application data directory.

    On Windows this is %APPDATA%\\SmartPayroll; on other platforms it
    falls back to ~/SmartPayroll.
    """
    base = os.environ.get("APPDATA", os.path.expanduser("~"))
    return os.path.join(base, "SmartPayroll")


def get_db_path() -> str:
    """Return the full path to the SQLite database file."""
    return os.path.join(get_app_data_dir(), "payroll.db")


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    """Create and return a configured sqlite3.Connection.

    Parameters
    ----------
    db_path : str or None
        Path to the database file.  When ``None`` the path returned by
        ``get_db_path()`` is used (after ensuring the parent directory
        exists).

    Returns
    -------
    sqlite3.Connection
        A connection with WAL journaling, foreign keys enabled,
        ``sqlite3.Row`` row factory, and Decimal adapter/converter
        registered.
    """
    path = db_path if db_path is not None else get_db_path()

    # Ensure the parent directory exists for file-based databases.
    if path != ":memory:":
        os.makedirs(os.path.dirname(path), exist_ok=True)

    conn = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row

    register_decimal()

    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    """Create all application tables and indexes if they do not exist.

    Tables
    ------
    - t_employee
    - t_attendance
    - t_performance
    - t_policy_config
    - t_payroll_result
    """
    cursor = conn.cursor()

    # ── Employee master table ─────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS t_employee (
            emp_id       TEXT    PRIMARY KEY,
            emp_name     TEXT    NOT NULL,
            dept_name    TEXT,
            position     TEXT,
            job_grade    TEXT,
            base_salary  decimal,
            perf_base    decimal,
            bank_account TEXT,
            hire_date    TEXT,
            status       INTEGER DEFAULT 1
        )
    """)

    # ── Monthly attendance ────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS t_attendance (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            month_id          TEXT,
            emp_id            TEXT    NOT NULL,
            std_days          decimal DEFAULT '21.75',
            act_days          decimal,
            sick_leave        decimal,
            compassionate_leave decimal,
            absent_days       decimal,
            ot_hours          decimal,
            FOREIGN KEY (emp_id) REFERENCES t_employee(emp_id)
        )
    """)
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_attendance_month ON t_attendance(month_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_attendance_emp ON t_attendance(emp_id)"
    )

    # ── Monthly performance data ──────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS t_performance (
            id                 INTEGER PRIMARY KEY AUTOINCREMENT,
            month_id           TEXT,
            emp_id             TEXT    NOT NULL,
            perf_score         decimal DEFAULT '1.0',
            one_time_bonus     decimal DEFAULT '0',
            one_time_deduction decimal DEFAULT '0',
            FOREIGN KEY (emp_id) REFERENCES t_employee(emp_id)
        )
    """)
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_performance_month ON t_performance(month_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_performance_emp ON t_performance(emp_id)"
    )

    # ── Policy configuration (single-row table) ───────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS t_policy_config (
            id                 INTEGER PRIMARY KEY CHECK (id = 1),
            pension_rate       decimal,
            medical_rate       decimal,
            unemployment_rate  decimal,
            housing_fund_rate  decimal,
            tax_threshold      decimal
        )
    """)
    cursor.execute("""
        INSERT OR IGNORE INTO t_policy_config (
            id, pension_rate, medical_rate, unemployment_rate,
            housing_fund_rate, tax_threshold
        ) VALUES (1, '0.08', '0.02', '0.005', '0.07', '5000.0000')
    """)

    # ── Payroll result (one row per employee per month) ───────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS t_payroll_result (
            id                    TEXT    PRIMARY KEY,
            month_id              TEXT,
            emp_id                TEXT    NOT NULL,
            gross_base_pay        decimal,
            gross_perf_pay        decimal,
            gross_ot_pay          decimal,
            total_gross_pay       decimal,
            five_insurances_deduct decimal,
            housing_fund_deduct   decimal,
            income_tax            decimal,
            one_time_adjust       decimal,
            manual_adjust         decimal DEFAULT '0.0000',
            manual_reason         TEXT DEFAULT '',
            net_pay               decimal,
            is_archived           INTEGER DEFAULT 0,
            FOREIGN KEY (emp_id) REFERENCES t_employee(emp_id)
        )
    """)
    # Migrate existing tables: add columns if they don't exist
    for col, col_def in [
        ("manual_adjust", "decimal DEFAULT '0.0000'"),
        ("manual_reason", "TEXT DEFAULT ''"),
    ]:
        try:
            cursor.execute(
                f"ALTER TABLE t_payroll_result ADD COLUMN {col} {col_def}"
            )
        except sqlite3.OperationalError:
            pass  # column already exists
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_payroll_month ON t_payroll_result(month_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_payroll_emp ON t_payroll_result(emp_id)"
    )

    conn.commit()


def get_backup_dir() -> str:
    """Return the backup directory path."""
    path = os.path.join(get_app_data_dir(), "backup")
    os.makedirs(path, exist_ok=True)
    return path


def backup_database() -> str:
    """Copy the current database file to the backup folder with a timestamp.

    Returns the path of the backup file created.
    """
    src = get_db_path()
    if not os.path.exists(src):
        raise FileNotFoundError(f"Database file not found: {src}")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = os.path.join(get_backup_dir(), f"payroll_backup_{timestamp}.db")
    shutil.copy2(src, dst)
    return dst


def init_database(db_path: str | None = None) -> None:
    """Initialise the database: open a connection, create the schema,
    and close the connection.

    Parameters
    ----------
    db_path : str or None
        Database file path (``None`` uses the default path).
    """
    conn = get_connection(db_path)
    try:
        create_schema(conn)
    finally:
        conn.close()

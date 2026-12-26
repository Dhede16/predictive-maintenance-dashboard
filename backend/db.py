"""MySQL/MariaDB (XAMPP) connection and schema bootstrap for Predictive Maintenance."""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

import pymysql
from pymysql.cursors import DictCursor

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "predictive_maintenance"),
    "charset": "utf8mb4",
}


def init_db() -> None:
    """Create the database and required MVP tables if they do not exist."""
    db_name = DB_CONFIG["database"]
    server_cfg = {k: v for k, v in DB_CONFIG.items() if k != "database"}

    conn = pymysql.connect(**server_cfg, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        conn.close()

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS prediction_batches (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    filename VARCHAR(255) NOT NULL,
                    total_rows INT NOT NULL,
                    failure_count INT NOT NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS predictions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    batch_id INT NULL,
                    product_id VARCHAR(50) NULL,
                    type CHAR(1) NOT NULL,
                    air_temp_k FLOAT NOT NULL,
                    process_temp_k FLOAT NOT NULL,
                    rotational_speed_rpm INT NOT NULL,
                    torque_nm FLOAT NOT NULL,
                    tool_wear_min INT NOT NULL,
                    prediction TINYINT(1) NOT NULL,
                    risk_score FLOAT NOT NULL,
                    risk_level VARCHAR(16) NOT NULL,
                    model_name VARCHAR(50) NOT NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_predictions_batch
                        FOREIGN KEY (batch_id) REFERENCES prediction_batches(id)
                        ON DELETE SET NULL,
                    INDEX idx_predictions_created_at (created_at),
                    INDEX idx_predictions_risk_level (risk_level),
                    INDEX idx_predictions_product_id (product_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )


@contextmanager
def get_conn() -> Iterator[pymysql.connections.Connection]:
    conn = pymysql.connect(**DB_CONFIG, cursorclass=DictCursor, autocommit=False)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

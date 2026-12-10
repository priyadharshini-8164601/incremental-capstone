"""Database connection manager using pyodbc and PropertyUtil."""

from typing import Optional

import pyodbc

from util.property_util import PropertyUtil


class DBConnection:
    """Manages a reusable class-level SQL Server connection via pyodbc."""

    connection: Optional[pyodbc.Connection] = None

    @staticmethod
    def _is_connection_alive(conn: Optional[pyodbc.Connection]) -> bool:
        if conn is None:
            return False
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.close()
            return True
        except Exception:
            return False

    @staticmethod
    def get_connection(config_path: Optional[str] = None) -> pyodbc.Connection:
        """Return an open SQL Server connection, creating one only when needed."""
        if DBConnection._is_connection_alive(DBConnection.connection):
            return DBConnection.connection  # type: ignore[return-value]

        conn_str = PropertyUtil.get_property_string(config_path=config_path)
        try:
            DBConnection.connection = pyodbc.connect(conn_str, autocommit=False, timeout=5)
            return DBConnection.connection
        except pyodbc.Error as exc:
            DBConnection.connection = None
            raise ConnectionError(
                f"Failed to connect to SQL Server database: {exc}"
            ) from exc

    @staticmethod
    def close_connection() -> None:
        """Close the shared class-level connection if it is open."""
        if DBConnection.connection is not None:
            try:
                DBConnection.connection.close()
            except Exception:
                pass
            finally:
                DBConnection.connection = None

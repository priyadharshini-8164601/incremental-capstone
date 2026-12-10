"""Unit tests for PropertyUtil, DBConnection, DatabaseContext, and transaction rollback."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pyodbc
import pytest

from dao.database_context import DatabaseContext
from util.db_connection import DBConnection
from util.property_util import PropertyUtil


def test_property_util_reads_trusted_connection_config(tmp_path: Path, monkeypatch):
    for var in [
        "FOODEXPRESS_ODBC_DRIVER",
        "FOODEXPRESS_DB_SERVER",
        "FOODEXPRESS_DB_PORT",
        "FOODEXPRESS_DB_NAME",
        "FOODEXPRESS_TRUSTED_CONNECTION",
        "FOODEXPRESS_TRUST_SERVER_CERTIFICATE",
        "FOODEXPRESS_DB_USER",
        "FOODEXPRESS_DB_PASSWORD",
    ]:
        monkeypatch.delenv(var, raising=False)

    cfg = tmp_path / "config.ini"
    cfg.write_text(
        "[DATABASE]\n"
        "driver = ODBC Driver 17 for SQL Server\n"
        "server = localhost\n"
        "port = 1433\n"
        "database = FoodExpressDB\n"
        "trusted_connection = yes\n"
        "trust_server_certificate = yes\n",
        encoding="utf-8",
    )

    conn_str = PropertyUtil.get_property_string(str(cfg))
    assert "DRIVER={ODBC Driver 17 for SQL Server}" in conn_str
    assert "SERVER=localhost,1433" in conn_str
    assert "DATABASE=FoodExpressDB" in conn_str
    assert "Trusted_Connection=yes" in conn_str


def test_property_util_named_instance_and_sql_auth(tmp_path: Path, monkeypatch):
    for var in [
        "FOODEXPRESS_ODBC_DRIVER",
        "FOODEXPRESS_DB_SERVER",
        "FOODEXPRESS_DB_PORT",
        "FOODEXPRESS_DB_NAME",
        "FOODEXPRESS_TRUSTED_CONNECTION",
        "FOODEXPRESS_TRUST_SERVER_CERTIFICATE",
        "FOODEXPRESS_DB_USER",
        "FOODEXPRESS_DB_PASSWORD",
    ]:
        monkeypatch.delenv(var, raising=False)

    cfg = tmp_path / "config.ini"
    cfg.write_text(
        "[DATABASE]\n"
        "driver = ODBC Driver 18 for SQL Server\n"
        "server = .\\SQLEXPRESS\n"
        "port = 1433\n"
        "database = FoodExpressDB\n"
        "trusted_connection = no\n"
        "username = sa_test\n"
        "password = secret_test\n",
        encoding="utf-8",
    )

    conn_str = PropertyUtil.get_property_string(str(cfg))
    assert "SERVER=.\\SQLEXPRESS;" in conn_str
    assert "UID=sa_test" in conn_str
    assert "PWD=secret_test" in conn_str


def test_db_connection_reuses_live_connection_and_handles_failure():
    DBConnection.connection = None
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor

    with patch("util.db_connection.PropertyUtil.get_property_string", return_value="DRIVER={X};"):
        with patch("util.db_connection.pyodbc.connect", return_value=mock_conn) as mock_connect:
            c1 = DBConnection.get_connection()
            c2 = DBConnection.get_connection()
            assert c1 is mock_conn
            assert c2 is mock_conn
            assert mock_connect.call_count == 1

    DBConnection.close_connection()
    assert DBConnection.connection is None

    with patch("util.db_connection.PropertyUtil.get_property_string", return_value="DRIVER={X};"):
        with patch("util.db_connection.pyodbc.connect", side_effect=pyodbc.Error("SQL down")):
            with pytest.raises(ConnectionError, match="Failed to connect to SQL Server"):
                DBConnection.get_connection()


def test_database_context_commits_and_rolls_back_on_error():
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    ctx = DatabaseContext(connection=mock_conn)

    with ctx.transaction() as cur:
        cur.execute("SELECT 1")
    mock_conn.commit.assert_called_once()
    mock_cursor.close.assert_called_once()

    mock_conn.reset_mock()
    mock_cursor.reset_mock()
    with pytest.raises(RuntimeError, match="boom"):
        with ctx.transaction() as cur:
            cur.execute("INSERT INTO X VALUES (1)")
            raise RuntimeError("boom")
    mock_conn.rollback.assert_called_once()
    mock_conn.commit.assert_not_called()
    mock_cursor.close.assert_called_once()

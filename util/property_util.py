"""Configuration utility for reading SQL Server settings from config.ini."""

from configparser import ConfigParser
import os
from pathlib import Path
from typing import Optional


class PropertyUtil:
    """Reads database connection settings from config.ini without hardcoding credentials."""

    DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.ini"

    @staticmethod
    def _is_truthy(value: str) -> bool:
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}

    @staticmethod
    def get_property_string(config_path: Optional[str] = None) -> str:
        """Read config.ini and return a pyodbc SQL Server connection string."""
        path = Path(config_path) if config_path else PropertyUtil.DEFAULT_CONFIG_PATH
        if not path.exists():
            raise FileNotFoundError(f"Database configuration file not found: {path}")

        parser = ConfigParser()
        parser.read(path, encoding="utf-8")

        if not parser.has_section("DATABASE"):
            raise ValueError(f"Missing [DATABASE] section in configuration file: {path}")

        section = parser["DATABASE"]
        driver = os.getenv("FOODEXPRESS_ODBC_DRIVER") or section.get(
            "driver", "ODBC Driver 17 for SQL Server"
        ).strip()
        server = os.getenv("FOODEXPRESS_DB_SERVER") or section.get(
            "server", section.get("hostname", "localhost")
        ).strip()
        port = os.getenv("FOODEXPRESS_DB_PORT") or section.get("port", "").strip()
        database = os.getenv("FOODEXPRESS_DB_NAME") or section.get(
            "database", "FoodExpressDB"
        ).strip()
        username = os.getenv("FOODEXPRESS_DB_USER") or section.get("username", "").strip()
        password = os.getenv("FOODEXPRESS_DB_PASSWORD") or section.get("password", "").strip()
        trusted_raw = os.getenv("FOODEXPRESS_TRUSTED_CONNECTION") or section.get(
            "trusted_connection", "yes"
        )
        cert_raw = os.getenv("FOODEXPRESS_TRUST_SERVER_CERTIFICATE") or section.get(
            "trust_server_certificate", "yes"
        )

        if not server or not database:
            raise ValueError("Database server and database name must not be blank in config.ini.")

        # Named instances (e.g. .\SQLEXPRESS) and LocalDB must not append ,port
        server_spec = f"{server},{port}" if (port and "\\" not in server) else server

        parts = [
            f"DRIVER={{{driver}}}",
            f"SERVER={server_spec}",
            f"DATABASE={database}",
        ]

        if PropertyUtil._is_truthy(trusted_raw) or not username:
            parts.append("Trusted_Connection=yes")
        else:
            parts.append(f"UID={username}")
            parts.append(f"PWD={password}")

        if PropertyUtil._is_truthy(cert_raw):
            parts.append("TrustServerCertificate=yes")

        return ";".join(parts) + ";"

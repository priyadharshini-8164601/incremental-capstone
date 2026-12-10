"""Centralized database connection and transaction context manager."""

from contextlib import contextmanager
from typing import Any, Callable, Iterator, Optional

from util.db_connection import DBConnection


class DatabaseContext:
    """Centralizes SQL Server cursor lifecycle and transaction commit/rollback."""

    def __init__(
        self,
        connection: Optional[Any] = None,
        connection_factory: Optional[Callable[[], Any]] = None,
    ) -> None:
        self._injected_connection = connection
        self._connection_factory = connection_factory or DBConnection.get_connection

    @property
    def connection(self) -> Any:
        """Return the active connection, lazily acquiring it if needed."""
        if self._injected_connection is not None:
            return self._injected_connection
        return self._connection_factory()

    @contextmanager
    def transaction(self) -> Iterator[Any]:
        """Yield a cursor inside an atomic transaction (commit on success, rollback on error)."""
        conn = self.connection
        cursor = conn.cursor()
        try:
            yield cursor
            conn.commit()
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        finally:
            cursor.close()

    @contextmanager
    def cursor(self) -> Iterator[Any]:
        """Yield a read cursor and ensure it is always closed."""
        conn = self.connection
        cur = conn.cursor()
        try:
            yield cur
        finally:
            cur.close()

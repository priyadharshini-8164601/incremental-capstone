"""Abstract interface and base person class for FoodExpress participants."""

from abc import ABC, abstractmethod
from typing import Optional


class OrderParticipant(ABC):
    """Interface defining common polymorphic behavior for order participants."""

    @abstractmethod
    def get_role_summary(self) -> str:
        """Return a concise role-specific summary for runtime polymorphism."""


class Person(OrderParticipant, ABC):
    """Abstract base class representing a person in the FoodExpress platform."""

    def __init__(
        self,
        first_name: str = "",
        last_name: str = "",
        phone: Optional[str] = None,
    ) -> None:
        self._first_name: str = ""
        self._last_name: str = ""
        self._phone: str = ""

        self.first_name = first_name
        self.last_name = last_name
        if phone is not None:
            self.phone = phone

    @property
    def first_name(self) -> str:
        return self._first_name

    @first_name.setter
    def first_name(self, value: str) -> None:
        self._first_name = (value or "").strip()

    @property
    def last_name(self) -> str:
        return self._last_name

    @last_name.setter
    def last_name(self, value: str) -> None:
        self._last_name = (value or "").strip()

    @property
    def phone(self) -> str:
        return self._phone

    @phone.setter
    def phone(self, value: str) -> None:
        cleaned = (value or "").strip() if value is not None else ""
        if not cleaned:
            raise ValueError("Phone number must not be blank.")
        self._phone = cleaned

    def get_full_name(self) -> str:
        """Return the person's full name."""
        return f"{self._first_name} {self._last_name}".strip()

    @abstractmethod
    def describe_activity(self) -> str:
        """Describe the participant's current activity in the delivery workflow."""

    def __str__(self) -> str:
        return f"{self.get_full_name()} (Phone: {self._phone or 'N/A'})"

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(first_name={self._first_name!r}, "
            f"last_name={self._last_name!r}, phone={self._phone!r})"
        )

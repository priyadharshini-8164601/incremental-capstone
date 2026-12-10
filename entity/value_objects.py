"""Immutable value objects used across the FoodExpress domain layer."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Coordinate:
    """Immutable geographic coordinate pair for proximity calculations."""

    latitude: float
    longitude: float

    def __post_init__(self) -> None:
        if not (-90.0 <= float(self.latitude) <= 90.0):
            raise ValueError("Latitude must be between -90 and 90 degrees.")
        if not (-180.0 <= float(self.longitude) <= 180.0):
            raise ValueError("Longitude must be between -180 and 180 degrees.")

    def distance_to(self, other: "Coordinate") -> float:
        """Return approximate distance in kilometers between two coordinates."""
        lat_km = (float(self.latitude) - float(other.latitude)) * 111.0
        avg_lat_rad = math.radians((float(self.latitude) + float(other.latitude)) / 2.0)
        lon_km = (float(self.longitude) - float(other.longitude)) * 111.0 * math.cos(avg_lat_rad)
        return round(math.hypot(lat_km, lon_km), 3)

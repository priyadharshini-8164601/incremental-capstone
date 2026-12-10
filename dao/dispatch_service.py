"""Dispatch and concurrency service implementing Sprint 3 concurrent scenarios."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import threading
import time
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from entity.order import Order
from entity.rider import Rider
from entity.value_objects import Coordinate
from exception.custom_exceptions import RiderUnavailableError


class DispatchService:
    """Handles rider assignment, retry on unavailability, and concurrent dispatch workflows."""

    def __init__(self) -> None:
        self._lock = threading.Lock()

    def assign_rider(self, order: Order, rider: Optional[Rider]) -> Rider:
        """Assign a single rider to an order, raising RiderUnavailableError if BUSY/unavailable."""
        with self._lock:
            if rider is None:
                raise RiderUnavailableError("No rider provided for assignment.")
            order.assign_rider(rider)
            return rider

    def assign_best_available_rider(
        self,
        order: Order,
        candidate_riders: Iterable[Rider],
    ) -> Rider:
        """Attempt assignment in priority order; catch RiderUnavailableError and retry next."""
        last_error: Optional[RiderUnavailableError] = None
        for rider in candidate_riders:
            try:
                return self.assign_rider(order, rider)
            except RiderUnavailableError as exc:
                last_error = exc
                continue
        raise RiderUnavailableError(
            f"All candidate riders unavailable for Order #{order.order_id}."
        ) from last_error

    @staticmethod
    def _score_rider(
        order: Order,
        rider: Rider,
        simulated_io_delay: float = 0.05,
    ) -> Dict[str, object]:
        """Evaluate a single rider's eligibility, proximity, and workload."""
        if simulated_io_delay > 0:
            time.sleep(simulated_io_delay)

        if not rider.is_available():
            raise RiderUnavailableError(
                f"Rider #{rider.rider_id} ({rider.get_full_name()}) is {rider.status}."
            )

        restaurant_loc = (
            order.restaurant.location
            if order.restaurant is not None and order.restaurant.location is not None
            else Coordinate(12.9716, 77.5946)
        )
        rider_loc = rider.location or Coordinate(12.9750, 77.5990)
        distance_km = restaurant_loc.distance_to(rider_loc)
        current_load = 1 if rider.current_order is not None else 0
        score = round(distance_km + (current_load * 5.0), 3)

        return {
            "rider": rider,
            "rider_id": rider.rider_id,
            "rider_name": rider.get_full_name(),
            "distance_km": distance_km,
            "current_load": current_load,
            "score": score,
        }

    # ------------------------------------------------------------------
    # Concurrency Scenario 1: Parallel rider matching
    # ------------------------------------------------------------------
    def parallel_rider_matching(
        self,
        order: Order,
        riders: List[Rider],
        max_workers: int = 4,
        simulated_io_delay: float = 0.05,
        assign: bool = True,
    ) -> Dict[str, object]:
        """Evaluate AVAILABLE riders concurrently and assign the best match."""
        start_ts = datetime.now()
        t0 = time.perf_counter()

        eligible_candidates: List[Dict[str, object]] = []
        rejected: List[str] = []

        available_riders = [r for r in riders if r.is_available()]
        if not available_riders:
            raise RiderUnavailableError(
                f"No AVAILABLE riders found for Order #{order.order_id}."
            )

        with ThreadPoolExecutor(max_workers=min(max_workers, len(available_riders))) as executor:
            future_to_rider = {
                executor.submit(self._score_rider, order, rider, simulated_io_delay): rider
                for rider in available_riders
            }
            for future in as_completed(future_to_rider):
                rider = future_to_rider[future]
                try:
                    result = future.result()
                    with self._lock:
                        eligible_candidates.append(result)
                except Exception as exc:
                    with self._lock:
                        rejected.append(f"Rider #{rider.rider_id}: {exc}")

        if not eligible_candidates:
            raise RiderUnavailableError(
                f"Parallel matching found no eligible rider for Order #{order.order_id}."
            )

        eligible_candidates.sort(key=lambda item: float(item["score"]))
        ordered_riders = [entry["rider"] for entry in eligible_candidates if isinstance(entry["rider"], Rider)]
        best_rider = ordered_riders[0]

        if assign:
            best_rider = self.assign_best_available_rider(order, ordered_riders)

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        end_ts = datetime.now()
        return {
            "order_id": order.order_id,
            "selected_rider": best_rider,
            "evaluations": eligible_candidates,
            "rejected": rejected,
            "started_at": start_ts,
            "completed_at": end_ts,
            "elapsed_ms": elapsed_ms,
        }

    def compare_sequential_vs_parallel_matching(
        self,
        order: Order,
        riders: List[Rider],
        simulated_io_delay: float = 0.05,
    ) -> Dict[str, object]:
        """Measure sequential vs concurrent rider scoring for demonstration."""
        available = [r for r in riders if r.is_available()]
        seq_t0 = time.perf_counter()
        for rider in available:
            self._score_rider(order, rider, simulated_io_delay)
        seq_ms = round((time.perf_counter() - seq_t0) * 1000, 2)

        par_result = self.parallel_rider_matching(
            order=order,
            riders=riders,
            simulated_io_delay=simulated_io_delay,
            assign=False,
        )
        par_ms = float(par_result["elapsed_ms"])
        speedup = round(seq_ms / par_ms, 2) if par_ms > 0 else 1.0
        return {
            "sequential_ms": seq_ms,
            "concurrent_ms": par_ms,
            "speedup": speedup,
            "best_rider": par_result["selected_rider"],
            "started_at": par_result["started_at"],
            "completed_at": par_result["completed_at"],
        }

    # ------------------------------------------------------------------
    # Concurrency Scenario 2: Multi-restaurant order fan-out
    # ------------------------------------------------------------------
    def fan_out_multi_restaurant_orders(
        self,
        suborders: List[Order],
        submit_fn: Optional[Callable[[Order], Order]] = None,
        max_workers: int = 4,
        simulated_io_delay: float = 0.04,
    ) -> Dict[str, object]:
        """Submit independent restaurant suborders concurrently and aggregate results."""
        if not suborders:
            return {"succeeded": [], "failed": [], "elapsed_ms": 0.0}

        start_ts = datetime.now()
        t0 = time.perf_counter()
        succeeded: List[Order] = []
        failed: List[Tuple[Optional[int], str]] = []

        def _process_suborder(suborder: Order) -> Order:
            if simulated_io_delay > 0:
                time.sleep(simulated_io_delay)
            if submit_fn is not None:
                return submit_fn(suborder)
            if suborder.restaurant is not None:
                suborder.restaurant.accept_order(suborder)
            suborder.calculate_total()
            return suborder

        with ThreadPoolExecutor(max_workers=min(max_workers, len(suborders))) as executor:
            future_to_suborder = {
                executor.submit(_process_suborder, suborder): suborder
                for suborder in suborders
            }
            for future in as_completed(future_to_suborder):
                suborder = future_to_suborder[future]
                try:
                    saved = future.result()
                    with self._lock:
                        succeeded.append(saved)
                except Exception as exc:
                    with self._lock:
                        failed.append((suborder.restaurant_id, str(exc)))

        return {
            "succeeded": succeeded,
            "failed": failed,
            "started_at": start_ts,
            "completed_at": datetime.now(),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    # ------------------------------------------------------------------
    # Concurrency Scenario 3: Delivery ETA recalculation
    # ------------------------------------------------------------------
    def recalculate_delivery_etas(
        self,
        orders: List[Order],
        max_workers: int = 4,
        simulated_io_delay: float = 0.03,
    ) -> Dict[str, object]:
        """Recalculate delivery ETAs for active orders concurrently."""
        active_orders = [
            o
            for o in orders
            if o.status.strip().upper() not in {"DELIVERED", "CANCELLED"}
        ]
        if not active_orders:
            return {"updated_etas": {}, "errors": {}, "elapsed_ms": 0.0}

        start_ts = datetime.now()
        t0 = time.perf_counter()
        updated_etas: Dict[Optional[int], float] = {}
        errors: Dict[Optional[int], str] = {}

        def _compute_eta(order: Order) -> float:
            if simulated_io_delay > 0:
                time.sleep(simulated_io_delay)
            base_prep = 15.0
            item_factor = max(1, len(order.items)) * 2.5
            queue_factor = (
                order.restaurant.current_queue_size * 1.5
                if order.restaurant is not None
                else 3.0
            )
            eta = round(base_prep + item_factor + queue_factor, 1)
            with self._lock:
                order.estimated_minutes = eta
            return eta

        with ThreadPoolExecutor(max_workers=min(max_workers, len(active_orders))) as executor:
            future_to_order = {
                executor.submit(_compute_eta, order): order for order in active_orders
            }
            for future in as_completed(future_to_order):
                order = future_to_order[future]
                try:
                    eta = future.result()
                    with self._lock:
                        updated_etas[order.order_id] = eta
                except Exception as exc:
                    with self._lock:
                        errors[order.order_id] = str(exc)

        return {
            "updated_etas": updated_etas,
            "errors": errors,
            "started_at": start_ts,
            "completed_at": datetime.now(),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    # ------------------------------------------------------------------
    # Concurrency Scenario 4: Dashboard load
    # ------------------------------------------------------------------
    def load_dashboard(
        self,
        orders: List[Order],
        riders: List[Rider],
        restaurant_id: Optional[int] = None,
        simulated_io_delay: float = 0.04,
    ) -> Dict[str, object]:
        """Concurrently load queue info, active/available riders, and revenue."""
        start_ts = datetime.now()
        t0 = time.perf_counter()

        def _fetch_queue() -> Dict[str, int]:
            if simulated_io_delay > 0:
                time.sleep(simulated_io_delay)
            scoped = [
                o
                for o in orders
                if (restaurant_id is None or o.restaurant_id == restaurant_id)
                and o.status.strip().upper() in {"PLACED", "PREPARING"}
            ]
            return {"active_queue_count": len(scoped)}

        def _fetch_riders() -> Dict[str, int]:
            if simulated_io_delay > 0:
                time.sleep(simulated_io_delay)
            available = sum(1 for r in riders if r.status.strip().upper() == "AVAILABLE")
            busy = sum(1 for r in riders if r.status.strip().upper() == "BUSY")
            return {"available_riders": available, "busy_riders": busy}

        def _fetch_revenue() -> Dict[str, float]:
            if simulated_io_delay > 0:
                time.sleep(simulated_io_delay)
            scoped = [
                o
                for o in orders
                if (restaurant_id is None or o.restaurant_id == restaurant_id)
                and o.status.strip().upper() != "CANCELLED"
            ]
            total_rev = round(sum(float(o.total_amount) for o in scoped), 2)
            return {"revenue": total_rev}

        results: Dict[str, object] = {}
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = {
                "queue": executor.submit(_fetch_queue),
                "riders": executor.submit(_fetch_riders),
                "revenue": executor.submit(_fetch_revenue),
            }
            for key, future in futures.items():
                results.update(future.result())

        results["started_at"] = start_ts
        results["completed_at"] = datetime.now()
        results["elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        return results

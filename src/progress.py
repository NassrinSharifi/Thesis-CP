"""Live CP-SAT search telemetry and bound history."""

from __future__ import annotations

import csv
from math import isfinite
from threading import Event, Lock, Thread
from time import perf_counter
from typing import TextIO

from tqdm.auto import tqdm


def relative_gap(incumbent: int | float, bound: float) -> float:
    """Return CP-SAT's relative gap for a minimization objective."""
    return abs(incumbent - bound) / max(1, abs(incumbent))


class SearchProgress:
    """Write bound events and show solver time, incumbent, bound, and gap."""

    def __init__(
        self, stream: TextIO, objective: str, budget: float,
        target: float, scale: float, unit: str, display: bool,
    ) -> None:
        """Initialize the bound log and the optional elapsed-time display."""
        self._stream = stream
        self._writer = csv.writer(stream)
        self._writer.writerow(["wall_time_s", "best_bound"])
        self._stream.flush()
        self._clock = perf_counter()
        self._lock = Lock()
        self._stop = Event()
        self._bound = None
        self._incumbent = None
        self._budget = budget
        self._target = target
        self._scale = scale
        self._unit = unit
        self._bar = None
        self._thread = None
        if display:
            self._bar = tqdm(total=budget, desc=f"CP-SAT {objective}", unit="s",
                             dynamic_ncols=True, smoothing=0)
            self._refresh()
            self._thread = Thread(target=self._heartbeat, daemon=True)
            self._thread.start()

    def _heartbeat(self) -> None:
        while not self._stop.wait(1.0):
            with self._lock:
                self._refresh()

    def _refresh(self) -> None:
        if self._bar is None:
            return
        gap = (relative_gap(self._incumbent, self._bound)
               if self._incumbent is not None and self._bound is not None else None)
        best = "waiting" if self._incumbent is None else self._format(self._incumbent)
        bound = "waiting" if self._bound is None else self._format(self._bound)
        current_gap = "—" if gap is None else f"{gap:.4%}"
        self._bar.set_postfix_str(
            f"best {best} | bound {bound} | gap {current_gap} / {self._target:.4%}",
            refresh=False,
        )
        self._bar.n = int(min(self._budget, perf_counter() - self._clock))
        self._bar.refresh()

    def _format(self, value: int | float) -> str:
        shown = f"{value * self._scale:,.2f}".rstrip("0").rstrip(".")
        return f"{shown} {self._unit}"

    def record_bound(self, bound: float) -> None:
        """Save improved lower bounds, including events with no new solution."""
        with self._lock:
            self._record_bound(bound)

    def _record_bound(self, bound: float) -> None:
        if isfinite(bound) and (self._bound is None or bound > self._bound):
            self._bound = bound
            self._writer.writerow([perf_counter() - self._clock, bound])
            self._stream.flush()

    def record_solution(self, incumbent: int | float, bound: float) -> None:
        """Record the best incumbent and its accompanying lower bound."""
        with self._lock:
            if self._incumbent is None or incumbent < self._incumbent:
                self._incumbent = incumbent
            self._record_bound(bound)

    def close(self, status: str) -> None:
        """Stop the display at elapsed solver time and show the final status."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        if self._bar is not None:
            self._bar.set_description_str(f"CP-SAT · {status}", refresh=False)
            self._refresh()
            self._bar.close()

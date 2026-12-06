"""Reference DTW for ``pare-dtw-slope2-v1`` (research R2-007), written for clarity, not speed.

Plain Python loops only (no NumPy), so it shares no code or vectorisation trick with
``pare.matching.dtw``. Definitions:

* local distance ``d(i, j)`` = Euclidean distance between frame ``a[i]`` and frame ``b[j]``;
* steps into ``(i, j)`` with their weights (Sakoe-Chiba symmetric, slope constraint P = 1):

  - from ``(i-1, j-1)``: ``2·d(i, j)``
  - from ``(i-1, j-2)``: ``2·d(i, j-1) + d(i, j)``   (intermediate cell ``(i, j-1)``)
  - from ``(i-2, j-1)``: ``2·d(i-1, j) + d(i, j)``   (intermediate cell ``(i-1, j)``)

* start ``D(0, 0) = 2·d(0, 0)`` so every complete path has total weight ``n + m``;
* Sakoe-Chiba band around the length-scaled diagonal, radius
  ``r = max(ceil(band_ratio · max(n, m)), |n − m|)``: cell ``(i, j)`` (and every intermediate
  cell) is allowed iff ``|j·(n−1) − i·(m−1)| <= r·max(n−1, m−1)`` (the distance from the
  length-scaled diagonal in units of the longer axis, so the band is symmetric in ``a`` and ``b``);
* infeasible (``None``) when ``max(n, m) > max_length_ratio · min(n, m)`` or no path exists;
* ties are broken in the step order listed above;
* normalised distance = ``D(n−1, m−1) / (n + m)``.

The returned path lists unit cells from ``(0, 0)`` to ``(n−1, m−1)``; slope steps are expanded
through their intermediate cell.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

Frame = Sequence[float]
INF = float("inf")


def local(a: Frame, b: Frame) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b, strict=True)))


def band_radius(n: int, m: int, band_ratio: float) -> int:
    return max(math.ceil(band_ratio * max(n, m)), abs(n - m))


def in_band(i: int, j: int, n: int, m: int, r: int) -> bool:
    if n == 1 or m == 1:
        return i == 0 and j == 0
    return abs(j * (n - 1) - i * (m - 1)) <= r * max(n - 1, m - 1)


def dtw_ref(
    a: Sequence[Frame],
    b: Sequence[Frame],
    *,
    band_ratio: float = 0.25,
    max_length_ratio: float = 2.0,
) -> tuple[float, float, list[tuple[int, int]]] | None:
    n, m = len(a), len(b)
    if n == 0 or m == 0 or max(n, m) > max_length_ratio * min(n, m):
        return None
    r = band_radius(n, m, band_ratio)

    def ok(i: int, j: int) -> bool:
        return 0 <= i < n and 0 <= j < m and in_band(i, j, n, m, r)

    d = [[local(a[i], b[j]) for j in range(m)] for i in range(n)]
    acc = [[INF] * m for _ in range(n)]
    back: list[list[int]] = [[-1] * m for _ in range(n)]
    acc[0][0] = 2.0 * d[0][0]
    for i in range(n):
        for j in range(m):
            if (i, j) == (0, 0) or not ok(i, j):
                continue
            best, choice = INF, -1
            if ok(i - 1, j - 1) and acc[i - 1][j - 1] < INF:
                cost = acc[i - 1][j - 1] + 2.0 * d[i][j]
                if cost < best:
                    best, choice = cost, 0
            if ok(i - 1, j - 2) and ok(i, j - 1) and acc[i - 1][j - 2] < INF:
                cost = acc[i - 1][j - 2] + 2.0 * d[i][j - 1] + d[i][j]
                if cost < best:
                    best, choice = cost, 1
            if ok(i - 2, j - 1) and ok(i - 1, j) and acc[i - 2][j - 1] < INF:
                cost = acc[i - 2][j - 1] + 2.0 * d[i - 1][j] + d[i][j]
                if cost < best:
                    best, choice = cost, 2
            acc[i][j], back[i][j] = best, choice
    raw = acc[n - 1][m - 1]
    if raw == INF:
        return None
    path: list[tuple[int, int]] = []
    i, j = n - 1, m - 1
    while (i, j) != (0, 0):
        path.append((i, j))
        step = back[i][j]
        if step == 0:
            i, j = i - 1, j - 1
        elif step == 1:
            path.append((i, j - 1))
            i, j = i - 1, j - 2
        else:
            path.append((i - 1, j))
            i, j = i - 2, j - 1
    path.append((0, 0))
    path.reverse()
    return raw, raw / (n + m), path


def brute_force(
    a: Sequence[Frame], b: Sequence[Frame], *, band_ratio: float = 0.25
) -> float | None:
    """Minimum over every legal step sequence (exponential; for tiny inputs only)."""
    n, m = len(a), len(b)
    r = band_radius(n, m, band_ratio)
    best = INF

    def ok(i: int, j: int) -> bool:
        return 0 <= i < n and 0 <= j < m and in_band(i, j, n, m, r)

    def walk(i: int, j: int, cost: float) -> None:
        nonlocal best
        if (i, j) == (n - 1, m - 1):
            best = min(best, cost)
            return
        if ok(i + 1, j + 1):
            walk(i + 1, j + 1, cost + 2 * local(a[i + 1], b[j + 1]))
        if ok(i + 1, j + 1) and ok(i + 1, j + 2):
            walk(i + 1, j + 2, cost + 2 * local(a[i + 1], b[j + 1]) + local(a[i + 1], b[j + 2]))
        if ok(i + 1, j + 1) and ok(i + 2, j + 1):
            walk(i + 2, j + 1, cost + 2 * local(a[i + 1], b[j + 1]) + local(a[i + 2], b[j + 1]))

    if not ok(0, 0):
        return None
    walk(0, 0, 2 * local(a[0], b[0]))
    return None if best == INF else best

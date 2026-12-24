"""Доменная модель каталога и пользовательских предпочтений."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Laptop:
    model: str
    cpu: str
    price_rub: float
    cpu_mark: float
    ram_gb: float
    ssd_gb: float
    battery_wh: float
    weight_kg: float
    screen_score: float
    spec_source: str = ""
    cpu_source: str = ""


@dataclass(frozen=True)
class PreferenceProfile:
    min_price: float
    max_price: float
    weights: dict[str, float]

    def validate(self, criterion_keys: list[str]) -> None:
        if not isfinite(self.min_price) or not isfinite(self.max_price) or self.min_price < 0 or self.max_price <= 0:
            raise ValueError("Ценовые границы должны быть положительными")
        if self.min_price > self.max_price:
            raise ValueError("Минимальная цена не может превышать максимальную")
        if set(self.weights) != set(criterion_keys):
            raise ValueError("Нужно задать вес для каждого критерия")
        if any(not isfinite(weight) or weight < 0 for weight in self.weights.values()):
            raise ValueError("Веса критериев не могут быть отрицательными")
        if sum(self.weights.values()) <= 0:
            raise ValueError("Сумма весов должна быть положительной")


@dataclass(frozen=True)
class Recommendation:
    laptop: Laptop
    closeness: float
    rank: int

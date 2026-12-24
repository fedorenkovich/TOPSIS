"""Ранжирование ноутбуков методом TOPSIS на основе data/laptops.csv."""

import csv
from math import sqrt
from pathlib import Path


PROJECT_DIR = Path(__file__).parent
DATA_FILE = PROJECT_DIR / "data" / "laptops.csv"

# 1 — чем больше значение, тем лучше; -1 — чем меньше, тем лучше.
CRITERIA = [
    ("price_rub", "Цена, руб.", -1),
    ("cpu_mark", "Производительность CPU (PassMark CPU Mark)", 1),
    ("ram_gb", "Оперативная память, ГБ", 1),
    ("ssd_gb", "SSD, ГБ", 1),
    ("battery_wh", "Ёмкость батареи, Вт·ч", 1),
    ("weight_kg", "Масса, кг", -1),
    ("screen_score", "Тип матрицы (IPS = 2, TN = 1)", 1),
]

# Второй сценарий отражает учебный выбор: цена важна, но производительность,
# объём памяти и автономность также заметно влияют на пригодность ноутбука.
WEIGHT_SCENARIOS = [
    ("Равные веса (базовый сценарий)", [1.0] * len(CRITERIA)),
    (
        "Студенческий сценарий (умеренный приоритет цены)",
        [0.25, 0.20, 0.15, 0.10, 0.15, 0.10, 0.05],
    ),
]


def load_alternatives(path: Path) -> list[dict[str, str | float]]:
    """Загружает альтернативы из CSV и преобразует числовые поля."""
    numeric_fields = [criterion[0] for criterion in CRITERIA]
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    if not rows:
        raise ValueError(f"В файле {path} нет альтернатив")

    for row in rows:
        for field in numeric_fields:
            try:
                row[field] = float(row[field])
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f"Проверь значение поля {field!r} в CSV") from error
    return rows


def calculate_topsis(
    matrix: list[list[float]], weights: list[float], impacts: list[int]
) -> list[float]:
    """Возвращает коэффициенты близости TOPSIS для каждой альтернативы.

    Матрица задана как строки-альтернативы и столбцы-критерии.
    impacts: 1 — критерий максимизируется, -1 — минимизируется.
    """
    if not matrix or not matrix[0]:
        raise ValueError("Матрица решений не должна быть пустой")

    criterion_count = len(matrix[0])
    if any(len(row) != criterion_count for row in matrix):
        raise ValueError("Все строки матрицы должны иметь одинаковое число критериев")
    if len(weights) != criterion_count or len(impacts) != criterion_count:
        raise ValueError("Число весов и направлений должно совпадать с числом критериев")
    if any(weight < 0 for weight in weights) or sum(weights) <= 0:
        raise ValueError("Веса должны быть неотрицательными, а их сумма — положительной")
    if any(impact not in (-1, 1) for impact in impacts):
        raise ValueError("Для каждого критерия укажите 1 (max) или -1 (min)")

    norms = [sqrt(sum(row[j] ** 2 for row in matrix)) for j in range(criterion_count)]
    if any(norm == 0 for norm in norms):
        raise ValueError("Столбец, состоящий только из нулей, нормировать нельзя")
    normalized = [[row[j] / norms[j] for j in range(criterion_count)] for row in matrix]

    weight_sum = sum(weights)
    normalized_weights = [weight / weight_sum for weight in weights]
    weighted = [
        [normalized[i][j] * normalized_weights[j] for j in range(criterion_count)]
        for i in range(len(matrix))
    ]

    ideal_best = []
    ideal_worst = []
    for j, impact in enumerate(impacts):
        column = [row[j] for row in weighted]
        ideal_best.append(max(column) if impact == 1 else min(column))
        ideal_worst.append(min(column) if impact == 1 else max(column))

    scores = []
    for row in weighted:
        distance_best = sqrt(
            sum((row[j] - ideal_best[j]) ** 2 for j in range(criterion_count))
        )
        distance_worst = sqrt(
            sum((row[j] - ideal_worst[j]) ** 2 for j in range(criterion_count))
        )
        denominator = distance_best + distance_worst
        scores.append(distance_worst / denominator if denominator else 0.0)
    return scores


def print_ranking(
    alternatives: list[dict[str, str | float]],
    weights: list[float],
    impacts: list[int],
    scenario_name: str,
) -> None:
    """Рассчитывает и печатает рейтинг для одного набора весов."""
    criteria_keys = [criterion[0] for criterion in CRITERIA]
    decision_matrix = [
        [float(alternative[key]) for key in criteria_keys]
        for alternative in alternatives
    ]
    scores = calculate_topsis(decision_matrix, weights, impacts)
    ranking = sorted(enumerate(scores), key=lambda item: item[1], reverse=True)

    print(f"\n{scenario_name}")
    weight_sum = sum(weights)
    normalized_weights = [weight / weight_sum for weight in weights]
    weight_labels = [criterion[1] for criterion in CRITERIA]
    print(
        "Нормированные веса: "
        + "; ".join(
            f"{label} — {weight:.1%}"
            for label, weight in zip(weight_labels, normalized_weights)
        )
    )
    for rank, (index, score) in enumerate(ranking, start=1):
        alternative = alternatives[index]
        print(
            f"{rank}. {alternative['model']} — {score:.4f}; "
            f"{float(alternative['price_rub']):,.0f} руб."
        )


def main() -> None:
    alternatives = load_alternatives(DATA_FILE)
    impacts = [criterion[2] for criterion in CRITERIA]

    print("TOPSIS: выбор ноутбука для студента")
    print(f"Альтернатив: {len(alternatives)}; критериев: {len(CRITERIA)}")
    for scenario_name, weights in WEIGHT_SCENARIOS:
        print_ranking(alternatives, weights, impacts, scenario_name)


if __name__ == "__main__":
    main()

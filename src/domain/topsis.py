"""Расчёт рейтинга TOPSIS."""

from math import sqrt


def calculate_topsis(
    matrix: list[list[float]], weights: list[float], impacts: list[int]
) -> list[float]:
    """Вычисляет коэффициенты относительной близости для строк матрицы."""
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

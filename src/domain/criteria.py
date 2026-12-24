"""Критерии предметной области и их направления оптимизации."""

CRITERIA = [
    ("price_rub", "Цена, руб.", -1),
    ("cpu_mark", "Производительность CPU (PassMark CPU Mark)", 1),
    ("ram_gb", "Оперативная память, ГБ", 1),
    ("ssd_gb", "SSD, ГБ", 1),
    ("battery_wh", "Ёмкость батареи, Вт·ч", 1),
    ("weight_kg", "Масса, кг", -1),
    ("screen_score", "Тип матрицы (IPS = 2, TN = 1)", 1),
]

DEFAULT_WEIGHTS = {
    "price_rub": 0.25,
    "cpu_mark": 0.20,
    "ram_gb": 0.15,
    "ssd_gb": 0.10,
    "battery_wh": 0.15,
    "weight_kg": 0.10,
    "screen_score": 0.05,
}

EQUAL_WEIGHTS = {criterion[0]: 1 / len(CRITERIA) for criterion in CRITERIA}

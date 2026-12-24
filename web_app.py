"""Запуск локального веб-сервиса TOPSIS."""

from pathlib import Path

from src.presentation.http_server import serve


if __name__ == "__main__":
    serve(Path(__file__).parent)

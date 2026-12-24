"""Прикладной сценарий фильтрации каталога и расчёта рекомендаций."""

from math import isfinite

from src.domain.criteria import CRITERIA
from src.domain.entities import Laptop, PreferenceProfile, Recommendation
from src.domain.events import DomainEvent
from src.domain.topsis import calculate_topsis


class RankingService:
    def __init__(self, repository) -> None:
        self.repository = repository

    @staticmethod
    def _laptop_dict(laptop: Laptop) -> dict:
        return {"model": laptop.model, "cpu": laptop.cpu,
                **{key: getattr(laptop,key) for key,_,_ in CRITERIA},
                "spec_source": laptop.spec_source, "cpu_source": laptop.cpu_source}

    def catalog(self) -> list[dict]:
        return self.repository.list_alternatives()

    def save_alternative(self, payload: dict, alternative_id: int | None = None) -> int:
        keys = [key for key,_,_ in CRITERIA]
        if not isinstance(payload.get("model"), str) or not payload["model"].strip():
            raise ValueError("Укажите модель ноутбука")
        if not isinstance(payload.get("cpu"), str) or not payload["cpu"].strip():
            raise ValueError("Укажите модель процессора")
        normalized = {"model": payload["model"].strip(), "cpu": payload["cpu"].strip()}
        for key in keys:
            value = float(payload[key])
            if not isfinite(value) or value < 0:
                raise ValueError(f"Значение {key} не может быть отрицательным")
            normalized[key] = value
        normalized["spec_source"] = str(payload.get("spec_source", "")).strip()
        normalized["cpu_source"] = str(payload.get("cpu_source", "")).strip()
        if alternative_id is None:
            new_id = self.repository.add_alternative(normalized)
            event_name = "AlternativeAdded"
        else:
            if not self.repository.update_alternative(alternative_id, normalized):
                raise ValueError("Ноутбук не найден")
            new_id = alternative_id
            event_name = "AlternativeUpdated"
        self.repository.append_event(DomainEvent.create(event_name, {"id": new_id, "model": normalized["model"]}))
        return new_id

    def delete_alternative(self, alternative_id: int) -> None:
        if not self.repository.delete_alternative(alternative_id):
            raise ValueError("Ноутбук не найден")
        self.repository.append_event(DomainEvent.create("AlternativeDeleted", {"id": alternative_id}))

    def save_preferences(self, profile: PreferenceProfile, username: str) -> None:
        profile.validate([key for key,_,_ in CRITERIA])
        payload = {"min_price":profile.min_price,"max_price":profile.max_price,"weights":profile.weights}
        self.repository.save_profile(username,payload)
        self.repository.append_event(DomainEvent.create("PreferencesUpdated",{"username":username,**payload}))

    def rank(self, profile: PreferenceProfile, username: str) -> list[Recommendation]:
        profile.validate([key for key,_,_ in CRITERIA])
        candidates = [Laptop(**{key: item[key] for key in ("model","cpu",*[c[0] for c in CRITERIA],"spec_source","cpu_source")})
                      for item in self.catalog()
                      if profile.min_price <= float(item["price_rub"]) <= profile.max_price]
        if not candidates:
            raise ValueError("В выбранном диапазоне цены ноутбуки не найдены")
        matrix = [[getattr(item,key) for key,_,_ in CRITERIA] for item in candidates]
        scores = calculate_topsis(matrix,[profile.weights[key] for key,_,_ in CRITERIA],[impact for _,_,impact in CRITERIA])
        ranked = sorted(zip(candidates,scores),key=lambda item:item[1],reverse=True)
        result = [Recommendation(laptop,score,rank) for rank,(laptop,score) in enumerate(ranked,start=1)]
        self.save_preferences(profile, username)
        self.repository.append_event(DomainEvent.create("RankingCalculated",{"username":username,"candidates":len(candidates),"winner":ranked[0][0].model}))
        return result

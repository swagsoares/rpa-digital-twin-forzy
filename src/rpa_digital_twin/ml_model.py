"""Modelo de ML real para detecção de anomalias (Sprint 4).

Atende ao feedback da Sprint 3 ("o modelo de ML é só um score fixo no simulador").
Usa um Isolation Forest (scikit-learn), treinado apenas com leituras de operação
saudável. Esse é o cenário realista na indústria: há muitos dados normais e poucos
exemplos rotulados de falha. O modelo aprende o comportamento normal, e leituras
fora dele recebem um score alto.

Score em [0, 1]: 0,5 corresponde ao percentil 99 das leituras normais de treino, e
0,95 a um ponto de referência muito fora da operação (220 °C, 180 °C, 15 mm/s, 1,8 x In).
Acima disso, a leitura é mais estranha do que 99% da operação saudável observada.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest

from .simulator import NOMINAL_CURRENT_A, normal_operation

FEATURES = ["winding_temp_c", "bearing_temp_c", "vibration_mm_s", "current_ratio"]
ANOMALY_LABEL_THRESHOLD = 0.55  # mesmo limiar de "Alerta por score" usado no motor de regras


def _features(reading: dict[str, Any]) -> list[float]:
    nominal = reading.get("nominal_current_a") or NOMINAL_CURRENT_A
    return [reading["winding_temp_c"], reading["bearing_temp_c"], reading["vibration_mm_s"],
            reading["current_a"] / nominal]


class AnomalyModel:
    """Isolation Forest com calibração do score para o intervalo [0, 1]."""

    def __init__(self, n_train: int = 3000, seed: int = 42) -> None:
        self.n_train, self.seed = n_train, seed
        self.forest: IsolationForest | None = None
        self.center = self.scale = 0.0
        self.trained_at = ""

    def fit(self) -> "AnomalyModel":
        X = normal_operation(self.n_train, seed=self.seed)
        self.forest = IsolationForest(n_estimators=300, max_samples=256, random_state=self.seed).fit(X)
        raw = -self.forest.score_samples(X)              # maior = mais anômalo
        self.center = float(np.quantile(raw, 0.99))       # score 0,5 no percentil 99 do normal
        # Ponto de referência muito fora da operação normal recebe score 0,95.
        extremo = -self.forest.score_samples(np.array([[220.0, 180.0, 15.0, 1.8]]))[0]
        self.scale = max(float(extremo - self.center) / np.log(19), 1e-6)
        self.trained_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return self

    def score_matrix(self, X: np.ndarray) -> np.ndarray:
        if self.forest is None:
            raise RuntimeError("Modelo não treinado.")
        raw = -self.forest.score_samples(np.asarray(X, dtype=float))
        return 1.0 / (1.0 + np.exp(-(raw - self.center) / self.scale))

    def score(self, reading: dict[str, Any]) -> float:
        return float(self.score_matrix(np.array([_features(reading)]))[0])

    def metadata(self) -> dict[str, Any]:
        return {"algoritmo": "IsolationForest", "n_estimators": 300, "amostras_treino": self.n_train,
                "features": FEATURES, "semente": self.seed, "treinado_em_utc": self.trained_at,
                "calibracao": "sigmoide; score 0,5 = percentil 99 do treino normal; 0,95 = ponto extremo de referência",
                "limiar_rotulo_anomalia": ANOMALY_LABEL_THRESHOLD}


def load_or_train(model_path: Path) -> tuple[AnomalyModel, str]:
    """Carrega o modelo salvo; se não existir ou estiver corrompido, treina e salva um novo."""

    try:
        model = joblib.load(model_path)
        if not isinstance(model, AnomalyModel) or model.forest is None:
            raise ValueError("Arquivo de modelo inválido.")
        return model, "carregado"
    except Exception:
        model = AnomalyModel().fit()
        model_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, model_path)
        (model_path.with_suffix(".json")).write_text(
            json.dumps(model.metadata(), indent=2, ensure_ascii=False), encoding="utf-8")
        return model, "treinado"


def score_readings(model: AnomalyModel, readings: list) -> None:
    """Preenche ml_anomaly_score e ml_label de cada leitura (objeto SensorReading)."""

    if not readings:
        return
    X = np.array([_features(r.to_dict()) for r in readings])
    scores = model.score_matrix(X)
    for reading, s in zip(readings, scores):
        reading.ml_anomaly_score = round(float(s), 3)
        reading.ml_label = "anomaly" if s >= ANOMALY_LABEL_THRESHOLD else "normal"

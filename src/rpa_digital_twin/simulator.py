"""Gera leituras de sensores do motor: cenários de demonstração e série temporal.

Sprint 4: o score de anomalia deixou de ser um número fixo. Cada leitura agora é
avaliada pelo modelo de ML real (Isolation Forest, ver ml_model.py), e a demo ganhou
uma série temporal com degradações progressivas, além dos três cenários originais.
"""

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

import numpy as np


@dataclass
class SensorReading:
    """Representa uma observação recebida pelo Digital Twin."""

    asset_id: str
    scenario: str
    timestamp: str
    winding_temp_c: float
    bearing_temp_c: float
    vibration_mm_s: float
    current_a: float
    nominal_current_a: float
    ml_anomaly_score: float = 0.0
    ml_label: str = "pendente"
    injected_fault: str = "nenhuma"

    def to_dict(self) -> dict:
        """Converte a leitura para o formato usado pelos outros módulos."""

        return asdict(self)


NOMINAL_CURRENT_A = 30.0


def normal_operation(n: int, seed: int = 7) -> np.ndarray:
    """Amostras de operação saudável (enrolamento, rolamento, vibração, razão de corrente).

    As variáveis são correlacionadas pela carga do motor: mais carga significa mais
    corrente e mais temperatura, como em um motor real.
    """

    rng = np.random.default_rng(seed)
    load = np.clip(rng.normal(0.88, 0.07, n), 0.6, 1.05)          # fração da carga nominal
    current_ratio = load + rng.normal(0, 0.02, n)
    winding = 55 + 35 * load + rng.normal(0, 3.0, n)               # ~86 °C em carga típica
    bearing = 50 + 25 * load + rng.normal(0, 2.5, n)               # ~72 °C
    vibration = np.clip(rng.lognormal(np.log(2.1), 0.15, n), 0.8, None)
    return np.column_stack([winding, bearing, vibration, current_ratio])


def generate_demo_readings() -> list[SensorReading]:
    """Os três cenários fixos da Sprint 3 (mantidos para os testes e para a apresentação).

    O score de ML não vem mais escrito aqui: é calculado pelo modelo em ml_model.score_readings().
    """

    now = datetime.now().isoformat(timespec="seconds")
    return [
        SensorReading("MTR-001", "Normal", now, 82.0, 72.0, 2.1, 28.2, NOMINAL_CURRENT_A),
        SensorReading("MTR-001", "Alerta", now, 142.0, 96.0, 4.8, 34.5, NOMINAL_CURRENT_A, injected_fault="aquecimento"),
        SensorReading("MTR-001", "Crítico", now, 158.0, 123.0, 8.7, 39.8, NOMINAL_CURRENT_A, injected_fault="multipla"),
    ]


# Fases da série temporal: (nome do cenário, falha injetada, número de leituras)
SERIES_PHASES = [
    ("Operação normal", "nenhuma", 100),
    ("Obstrução da ventilação", "aquecimento_enrolamento", 60),
    ("Pós-manutenção", "nenhuma", 20),
    ("Desgaste de rolamento", "rolamento", 60),
    ("Sobrecarga mecânica", "sobrecarga", 48),
]


def generate_time_series(seed: int = 42, interval_min: int = 10,
                         start: datetime | None = None) -> list[SensorReading]:
    """Série de 288 leituras (48 h, uma a cada 10 min) com três degradações progressivas.

    Cada falha cresce gradualmente, partindo da operação normal, para que seja possível
    medir com quanta antecedência o robô emite Alerta antes de atingir o desligamento.
    """

    rng = np.random.default_rng(seed)
    start = start or datetime(2026, 11, 28, 0, 0)
    readings: list[SensorReading] = []
    i = 0
    for phase_index, (scenario, fault, n) in enumerate(SERIES_PHASES):
        base = normal_operation(n, seed=seed + 100 * phase_index)
        ramp = np.linspace(0, 1, n) ** 1.3  # degradação que acelera com o tempo
        winding, bearing, vibration, ratio = base.T.copy()
        if fault == "aquecimento_enrolamento":
            winding += 80 * ramp                      # ~86 °C -> ~166 °C
            ratio += 0.06 * ramp
        elif fault == "rolamento":
            bearing += 55 * ramp                      # ~72 °C -> ~127 °C
            vibration += 7.0 * ramp + rng.normal(0, 0.3, n) * ramp
        elif fault == "sobrecarga":
            ratio += 0.42 * ramp                      # ~0,9 -> ~1,3 x nominal
            winding += 40 * ramp
            bearing += 8 * ramp
        for k in range(n):
            ts = (start + timedelta(minutes=interval_min * i)).isoformat(timespec="seconds")
            readings.append(SensorReading(
                "MTR-001", scenario, ts,
                round(float(winding[k]), 1), round(float(bearing[k]), 1),
                round(float(vibration[k]), 2), round(float(ratio[k] * NOMINAL_CURRENT_A), 1),
                NOMINAL_CURRENT_A, injected_fault=fault,
            ))
            i += 1
    return readings

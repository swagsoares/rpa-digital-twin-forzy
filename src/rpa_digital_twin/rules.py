"""Motor de regras que transforma sensores e score de IA em um status."""

import re

from typing import Any


def _limit_for(context: dict[str, Any], component: str, application: str) -> dict[str, Any]:
    """Localiza no contexto o limite correspondente ao componente analisado."""

    for item in context.get("temperature_limits", []):
        same_component = item.get("component") == component
        same_application = item.get("application") == application
        if same_component and same_application:
            return item
    raise ValueError(f"Limite não encontrado para {component}/{application}.")


def _validate_reading(reading: dict[str, Any]) -> None:
    """Verifica se a leitura possui os campos mínimos para a classificação."""

    required_fields = {
        "asset_id",
        "scenario",
        "timestamp",
        "winding_temp_c",
        "bearing_temp_c",
        "vibration_mm_s",
        "current_a",
        "nominal_current_a",
        "ml_anomaly_score",
    }
    missing_fields = sorted(required_fields.difference(reading))
    if missing_fields:
        raise ValueError(f"Campos ausentes na leitura: {', '.join(missing_fields)}.")
    if reading["nominal_current_a"] <= 0:
        raise ValueError("A corrente nominal precisa ser maior que zero.")


def classify_status(
    reading: dict[str, Any],
    context: dict[str, Any],
    winding_application: str = "rib_cooled",
    bearing_application: str = "rolling_bearing",
) -> dict[str, Any]:
    """Classifica o ativo como Normal, Alerta ou Crítico-Manutenção."""

    _validate_reading(reading)
    winding = _limit_for(context, "winding", winding_application)
    bearing = _limit_for(context, "bearing", bearing_application)
    current_ratio = reading["current_a"] / reading["nominal_current_a"]

    reasons: list[str] = []
    critical: list[str] = []
    alert: list[str] = []

    # Sprint 4: cada regra registra o próprio motivo (antes, motivos eram agrupados),
    # para que o log e o dashboard mostrem exatamente qual sensor ou modelo disparou.
    # Crítico: só limites físicos (manual do fabricante, vibração e corrente).
    if reading["winding_temp_c"] >= winding["trip_c"]:
        critical.append(f"enrolamento {reading['winding_temp_c']:.1f} °C ≥ desligamento do manual ({winding['trip_c']} °C)")
    if reading["bearing_temp_c"] >= bearing["trip_c"]:
        critical.append(f"rolamento {reading['bearing_temp_c']:.1f} °C ≥ desligamento do manual ({bearing['trip_c']} °C)")
    if reading["vibration_mm_s"] >= 7.1:
        critical.append(f"vibração {reading['vibration_mm_s']:.1f} mm/s ≥ 7,1 mm/s (zona de dano)")
    if current_ratio >= 1.20:
        critical.append(f"corrente {current_ratio:.0%} da nominal (≥ 120%), possível sobrecarga")

    # Alerta: limites de alarme do manual, desvios moderados e o modelo de ML.
    if reading["winding_temp_c"] >= winding["alarm_c"]:
        alert.append(f"enrolamento ≥ alarme do manual ({winding['alarm_c']} °C)")
    if reading["bearing_temp_c"] >= bearing["alarm_c"]:
        alert.append(f"rolamento ≥ alarme do manual ({bearing['alarm_c']} °C)")
    if 4.5 <= reading["vibration_mm_s"] < 7.1:
        alert.append(f"vibração {reading['vibration_mm_s']:.1f} mm/s ≥ 4,5 mm/s")
    if 1.10 <= current_ratio < 1.20:
        alert.append(f"corrente {current_ratio:.0%} da nominal (≥ 110%)")
    # O modelo de ML (Isolation Forest, treinado só com operação normal) mede o quão
    # incomum é a leitura, não o quão perigosa: por isso ele eleva no máximo até Alerta.
    if reading["ml_anomaly_score"] >= 0.55:
        alert.append(f"modelo de ML: score de anomalia {reading['ml_anomaly_score']:.2f} ≥ 0,55")

    if critical:
        status = "Crítico-Manutenção"
        reasons = critical + alert
    elif alert:
        status = "Alerta"
        reasons = alert
    else:
        status = "Normal"

    if not reasons:
        reasons.append("leituras dentro do baseline operacional")
    # Decimais no padrão brasileiro (142,0 °C) nos motivos gravados no log e no banco.
    reasons = [re.sub(r"(\d)\.(\d)", lambda m: m.group(1) + "," + m.group(2), reason) for reason in reasons]

    return {
        "asset_id": reading["asset_id"],
        "scenario": reading["scenario"],
        "timestamp": reading["timestamp"],
        "status": status,
        "reasons": reasons,
        "current_ratio": round(current_ratio, 3),
    }

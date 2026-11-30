"""Gera recomendações iniciais a partir dos sensores e do manual técnico.

Sprint 4: quando o troubleshooting vem do scraping, cada ação é escolhida pela causa
provável que combina com o sintoma observado (ex.: corrente alta → "Overload") e é
citada com a tabela do manual de origem. Sem scraping, a base local continua valendo.
"""

from typing import Any

# Palavras da coluna "Possible causes" do manual que combinam com cada sintoma observado.
CAUSE_KEYWORDS = {
    "winding_hot": ("cooling", "dirty", "fan", "air"),
    "overcurrent": ("overload", "voltage", "unbalance", "phase", "starts", "nameplate"),
    "bearing_hot": ("grease", "load", "belt"),
    "vibration": ("balanc", "align", "bolt", "coupling", "foundation", "bent", "shaft"),
}


def _alarm_limit(context: dict[str, Any], component: str, application: str) -> float:
    """Obtém o limite de alarme sem repetir valores fixos no código."""

    for item in context.get("temperature_limits", []):
        if item.get("component") == component and item.get("application") == application:
            return float(item["alarm_c"])
    raise ValueError(f"Alarme não encontrado para {component}/{application}.")


def _actions_for(item: dict[str, Any] | None, condition: str, limit: int) -> list[str]:
    """Seleciona ações do item de troubleshooting relevantes para a condição."""

    if not item:
        return []
    pairs = item.get("pairs")
    if not pairs:  # base local (fallback): ações já em português
        return item.get("corrective_actions", [])[:limit]
    keywords = CAUSE_KEYWORDS[condition]
    relevant = [p for p in pairs if any(k in p["cause"].lower() for k in keywords)]
    chosen = (relevant or pairs)[:limit]
    section = item.get("manual_section", "manual WEG").split(" – ")[0]
    return [f"[Manual WEG, {section}] {p['action']} (causa provável: {p['cause']})" for p in chosen]


def recommend_actions(
    reading: dict[str, Any],
    decision: dict[str, Any],
    context: dict[str, Any],
) -> list[str]:
    """Cruza sintomas observados com as ações corretivas do contexto técnico."""

    actions: list[str] = []
    troubleshooting = {item["symptom"]: item for item in context.get("troubleshooting", [])}

    # Os limites vêm do JSON enriquecido pelo scraping, e não de números isolados.
    winding_alarm = _alarm_limit(context, "winding", "rib_cooled")
    bearing_alarm = _alarm_limit(context, "bearing", "rolling_bearing")

    if reading["winding_temp_c"] >= winding_alarm:
        actions.extend(_actions_for(troubleshooting.get("motor_overheating"), "winding_hot", 2))
    if decision["current_ratio"] >= 1.10:
        actions.extend(_actions_for(troubleshooting.get("motor_overheating"), "overcurrent", 2))
    if reading["bearing_temp_c"] >= bearing_alarm:
        actions.extend(_actions_for(troubleshooting.get("bearing_overheating"), "bearing_hot", 2))
    if reading["vibration_mm_s"] >= 4.5:
        actions.extend(_actions_for(troubleshooting.get("abnormal_noise_or_vibration"), "vibration", 3))
    if decision["status"] != "Normal" and not actions and reading.get("ml_anomaly_score", 0) >= 0.55:
        actions.append("Modelo de ML indicou padrão incomum sem limite físico violado: inspecionar o motor "
                       "e comparar as leituras com o histórico antes da próxima intervenção.")

    # A última ação resume a prioridade operacional definida pelo motor de regras.
    if decision["status"] == "Normal":
        actions.append("Manter o monitoramento automático e registrar a leitura no histórico.")
    elif decision["status"] == "Alerta":
        actions.append(
            "Abrir uma verificação preventiva e acompanhar a tendência nas próximas leituras."
        )
    else:
        actions.append(
            "Priorizar uma parada segura e a inspeção antes de manter o motor em operação."
        )

    # dict.fromkeys remove duplicidades e mantém a ordem em que as ações apareceram.
    return list(dict.fromkeys(actions))

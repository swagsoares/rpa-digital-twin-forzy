"""Mede o desempenho do robô na série temporal (Sprint 4).

Como a série é simulada, sabemos em que leitura cada falha começa (injected_fault).
Isso permite medir alarmes falsos na operação normal, detecção das falhas e com
quanta antecedência o Alerta acontece antes do estado Crítico.
"""

from datetime import datetime
from typing import Any

import numpy as np


def _minutes(a: str, b: str) -> float:
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 60


def evaluate_series(events: list[dict[str, Any]]) -> dict[str, Any]:
    phases: dict[str, list[dict[str, Any]]] = {}
    for e in events:
        phases.setdefault(e["scenario"], []).append(e)

    resumo_fases = []
    for scenario, evs in phases.items():
        fault = evs[0].get("injected_fault", "nenhuma")
        status = [e["status"] for e in evs]
        first_alert = next((e for e in evs if e["status"] != "Normal"), None)
        first_crit = next((e for e in evs if e["status"] == "Crítico-Manutenção"), None)
        # Leituras em que o modelo de ML era o único motivo do Alerta
        ml_only = [e for e in evs if e["status"] == "Alerta" and all(r.startswith("modelo de ML") for r in e["reasons"])]
        first_reason = first_alert["reasons"] if first_alert else []
        linha = {
            "cenario": scenario, "falha_injetada": fault, "leituras": len(evs),
            "normal": status.count("Normal"), "alerta": status.count("Alerta"),
            "critico": status.count("Crítico-Manutenção"),
            "primeiro_alerta": first_alert["timestamp"] if first_alert else None,
            "primeiro_critico": first_crit["timestamp"] if first_crit else None,
            "antecedencia_alerta_antes_critico_min": (
                _minutes(first_alert["timestamp"], first_crit["timestamp"]) if first_alert and first_crit else None),
            "motivo_do_primeiro_alerta": first_reason,
            "leituras_em_que_so_o_ml_alertou": len(ml_only),
            "score_ml_medio": round(float(np.mean([e["ml_anomaly_score"] for e in evs])), 3),
        }
        resumo_fases.append(linha)

    normais = [e for e in events if e.get("injected_fault", "nenhuma") == "nenhuma"]
    falhas = [e for e in events if e.get("injected_fault", "nenhuma") != "nenhuma"]
    return {
        "total_leituras": len(events),
        "taxa_alarme_falso_operacao_normal": round(sum(e["status"] != "Normal" for e in normais) / max(1, len(normais)), 4),
        "falhas_injetadas_detectadas": sum(1 for f in resumo_fases if f["falha_injetada"] != "nenhuma" and f["primeiro_alerta"]),
        "falhas_injetadas_total": sum(1 for f in resumo_fases if f["falha_injetada"] != "nenhuma"),
        "leituras_com_falha_sinalizadas": round(sum(e["status"] != "Normal" for e in falhas) / max(1, len(falhas)), 4),
        "fases": resumo_fases,
    }

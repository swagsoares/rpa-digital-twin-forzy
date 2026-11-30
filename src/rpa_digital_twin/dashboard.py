"""Geração de uma interface HTML simples para representar o Digital Twin.

Sprint 4: com a série temporal, o painel ganhou gráficos de tendência (SVG gerado em
Python, sem bibliotecas externas), uma faixa de status por leitura, contadores por
estado, a origem do contexto técnico (scraping ou fallback) e os dados do modelo de ML.
"""

import html
import json
from pathlib import Path
from typing import Any


# As cores seguem a semântica operacional comum: verde, amarelo e vermelho.
STATUS_COLORS = {
    "Normal": "#2f855a",
    "Alerta": "#b7791f",
    "Crítico-Manutenção": "#c53030",
}


def _first_recommendation(event: dict[str, Any]) -> str:
    """Lê com segurança a primeira recomendação salva como JSON no banco."""

    try:
        recommendations = json.loads(event["recommendations_json"])
        return str(recommendations[0]) if recommendations else "Sem recomendação."
    except (json.JSONDecodeError, KeyError, TypeError):
        return "Recomendação indisponível."


def _line_chart(title: str, events: list[dict[str, Any]], series: list[tuple[str, str, str]],
                ymin: float, ymax: float, hlines: list[tuple[float, str, str]], width: int = 1060,
                height: int = 190) -> str:
    """Desenha um gráfico de linhas em SVG. series = (campo, rótulo, cor)."""

    if len(events) < 2:
        return ""
    left, right, top, bottom = 46, 10, 26, 22
    w, h = width - left - right, height - top - bottom
    n = len(events)
    x = lambda i: left + w * i / (n - 1)
    y = lambda v: top + h * (1 - (min(max(v, ymin), ymax) - ymin) / (ymax - ymin))
    parts = [f"<svg viewBox='0 0 {width} {height}' class='chart' role='img' aria-label='{html.escape(title)}'>",
             f"<text x='{left}' y='16' class='ct'>{html.escape(title)}</text>"]
    # faixa de fundo colorida por status
    for i, e in enumerate(events):
        cor = STATUS_COLORS.get(e["status"], "#999")
        parts.append(f"<rect x='{x(i) - w / (2 * (n - 1)):.1f}' y='{top}' width='{w / (n - 1) + 0.6:.1f}' "
                     f"height='{h}' fill='{cor}' opacity='0.09'/>")
    for value, label, color in hlines:
        parts.append(f"<line x1='{left}' x2='{left + w}' y1='{y(value):.1f}' y2='{y(value):.1f}' stroke='{color}' "
                     f"stroke-dasharray='5 4' stroke-width='1.2'/><text x='{left + w - 4}' y='{y(value) - 3:.1f}' "
                     f"text-anchor='end' class='hl' fill='{color}'>{html.escape(label)}</text>")
    for v in (ymin, (ymin + ymax) / 2, ymax):
        parts.append(f"<text x='{left - 6}' y='{y(v) + 4:.1f}' text-anchor='end' class='ax'>{v:g}</text>")
    for field, label, color in series:
        pts = " ".join(f"{x(i):.1f},{y(float(e[field])):.1f}" for i, e in enumerate(events))
        parts.append(f"<polyline points='{pts}' fill='none' stroke='{color}' stroke-width='1.8'/>")
    legend_x = left + 8 + 7.2 * len(title) + 30
    for field, label, color in series:
        parts.append(f"<rect x='{legend_x}' y='8' width='12' height='4' fill='{color}'/>"
                     f"<text x='{legend_x + 16}' y='14' class='lg'>{html.escape(label)}</text>")
        legend_x += 24 + 7 * len(label)
    parts.append("</svg>")
    return "".join(parts)


def _limit(context: dict[str, Any] | None, component: str, application: str, key: str, default: float) -> float:
    for item in (context or {}).get("temperature_limits", []):
        if item.get("component") == component and item.get("application") == application:
            return float(item[key])
    return default


def render_dashboard(events: list[dict[str, Any]], output_path: Path, context: dict[str, Any] | None = None,
                     model_info: dict[str, Any] | None = None, summary: dict[str, Any] | None = None) -> None:
    """Monta o painel com o estado atual, as tendências e o histórico das ocorrências."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    last_event = events[-1] if events else {}
    rows: list[str] = []

    # A tabela mostra as 25 ocorrências mais recentes; o histórico completo fica no SQLite.
    for event in events[-25:][::-1]:
        row_color = STATUS_COLORS.get(event["status"], "#4a5568")
        rows.append(
            "<tr>"
            f"<td>{event['id']}</td>"
            f"<td>{html.escape(str(event['timestamp']))}</td>"
            f"<td>{html.escape(str(event['scenario']))}</td>"
            f"<td>{event['winding_temp_c']:.1f} °C</td>"
            f"<td>{event['bearing_temp_c']:.1f} °C</td>"
            f"<td>{event['vibration_mm_s']:.1f} mm/s</td>"
            f"<td>{event['ml_anomaly_score']:.2f}</td>"
            f"<td><span class='badge' style='background:{row_color}'>"
            f"{html.escape(str(event['status']))}</span></td>"
            f"<td>{html.escape(_first_recommendation(event))}</td>"
            "</tr>"
        )

    status = str(last_event.get("status", "Sem dados"))
    asset_id = str(last_event.get("asset_id", "MTR-001"))
    color = STATUS_COLORS.get(status, "#4a5568")
    timestamp = str(last_event.get("timestamp", "-"))
    counts = {s: sum(e["status"] == s for e in events) for s in STATUS_COLORS}
    cards = "".join(f"<div class='card' style='border-color:{c}'><span>{html.escape(s)}</span><b style='color:{c}'>{counts[s]}</b></div>"
                    for s, c in STATUS_COLORS.items())

    charts = ""
    if len(events) > 3:
        charts = (
            _line_chart("Temperaturas (°C)", events,
                        [("winding_temp_c", "enrolamento", "#c05621"), ("bearing_temp_c", "rolamento", "#2b6cb0")], 40, 180,
                        [(_limit(context, "winding", "rib_cooled", "trip_c", 155), "desligamento enrolamento", "#c53030"),
                         (_limit(context, "winding", "rib_cooled", "alarm_c", 140), "alarme enrolamento", "#b7791f"),
                         (_limit(context, "bearing", "rolling_bearing", "trip_c", 120), "desligamento rolamento", "#9b2c2c")])
            + _line_chart("Score de anomalia do modelo de ML (Isolation Forest)", events,
                          [("ml_anomaly_score", "score ML", "#6b46c1")], 0, 1, [(0.55, "limiar de alerta 0,55", "#b7791f")])
            + _line_chart("Vibração (mm/s)", events, [("vibration_mm_s", "vibração", "#2c7a7b")], 0, 12,
                          [(7.1, "crítico 7,1", "#c53030"), (4.5, "alerta 4,5", "#b7791f")])
        )

    info = []
    if context:
        ev = context.get("scraped_evidence") or {}
        origem_ts = sorted({t.get("origin", "fallback_local") for t in context.get("troubleshooting", [])})
        info.append(f"<li><b>Contexto técnico:</b> {html.escape(str(context.get('collected_with')))} · limites extraídos "
                    f"{ev.get('temperature_limits_extracted', 0)}/{ev.get('temperature_limits_expected', 3)} · troubleshooting "
                    f"{ev.get('troubleshooting_symptoms_extracted', 0)}/{ev.get('troubleshooting_symptoms_expected', 3)} sintomas, "
                    f"{ev.get('troubleshooting_actions_extracted', 0)} ações ({html.escape(', '.join(origem_ts))})</li>")
    if model_info:
        info.append(f"<li><b>Modelo de ML:</b> {html.escape(model_info['algoritmo'])} · {model_info['n_estimators']} árvores · "
                    f"{model_info['amostras_treino']} leituras normais de treino · treinado em {html.escape(model_info['treinado_em_utc'])}</li>")
    if summary:
        info.append(f"<li><b>Avaliação da série:</b> {summary['total_leituras']} leituras · alarme falso na operação normal "
                    f"{100 * summary['taxa_alarme_falso_operacao_normal']:.1f}% · falhas detectadas "
                    f"{summary['falhas_injetadas_detectadas']}/{summary['falhas_injetadas_total']}</li>")

    # O HTML fica em uma única variável para facilitar o uso local e no Colab.
    content = f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Digital Twin - Status do Motor</title>
  <style>
    body {{ margin: 0; font-family: Arial, sans-serif; background: #f7fafc; color: #1a202c; }}
    main {{ max-width: 1120px; margin: 0 auto; padding: 28px; }}
    h1 {{ font-size: 26px; margin: 0 0 16px; }}
    h2 {{ font-size: 18px; margin: 22px 0 8px; }}
    .status {{ background: {color}; color: white; padding: 18px; border-radius: 8px; margin-bottom: 14px; }}
    .status strong {{ display: block; font-size: 24px; margin: 4px 0; }}
    .cards {{ display: flex; gap: 12px; margin-bottom: 14px; }}
    .card {{ flex: 1; background: white; border: 1px solid #e2e8f0; border-left: 6px solid; border-radius: 8px; padding: 10px 14px; }}
    .card span {{ display: block; font-size: 13px; color: #4a5568; }} .card b {{ font-size: 26px; }}
    .info {{ background: white; border: 1px solid #e2e8f0; border-radius: 8px; padding: 10px 14px 10px 30px; font-size: 13.5px; }}
    .info li {{ margin: 4px 0; }}
    .chart {{ width: 100%; background: white; border: 1px solid #e2e8f0; border-radius: 8px; margin-bottom: 10px; }}
    .ct {{ font: bold 13px Arial; fill: #1a202c; }} .ax, .hl, .lg {{ font: 11px Arial; fill: #4a5568; }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; min-width: 920px; border-collapse: collapse; background: white; border: 1px solid #e2e8f0; }}
    th, td {{ padding: 8px; border-bottom: 1px solid #e2e8f0; text-align: left; font-size: 13px; }}
    th {{ background: #edf2f7; }}
    .badge {{ display: inline-block; color: white; padding: 5px 8px; border-radius: 6px; white-space: nowrap; }}
  </style>
</head>
<body>
  <main>
    <h1>Digital Twin - Motor {html.escape(asset_id)}</h1>
    <section class="status" aria-live="polite">
      Estado atual do ativo
      <strong>{html.escape(status)}</strong>
      Última atualização: {html.escape(timestamp)}
    </section>
    <div class="cards">{cards}</div>
    <ul class="info">{''.join(info)}</ul>
    {"<h2>Tendências da série temporal</h2>" + charts if charts else ""}
    <h2>Ocorrências mais recentes</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>ID</th><th>Leitura</th><th>Cenário</th><th>Enrolamento</th><th>Rolamento</th>
            <th>Vibração</th><th>Score ML</th><th>Status</th><th>Ação inicial</th>
          </tr>
        </thead>
        <tbody>{''.join(rows)}</tbody>
      </table>
    </div>
  </main>
</body>
</html>"""
    output_path.write_text(content, encoding="utf-8")

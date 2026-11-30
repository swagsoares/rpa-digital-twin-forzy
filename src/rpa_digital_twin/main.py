"""Orquestra o fluxo completo de RPA aplicado ao Digital Twin.

Sprint 4:
- o score de anomalia vem de um modelo de ML real (Isolation Forest, ml_model.py);
- além dos 3 cenários fixos (--modo demo), há uma série temporal de 288 leituras
  com degradações progressivas (--modo serie, padrão), avaliada em evaluation.py;
- o troubleshooting usado nas recomendações é extraído do manual pelo scraper.
"""

import argparse
import json
import logging
from pathlib import Path

from .dashboard import render_dashboard
from .database import clear_events, fetch_events, init_db, insert_events
from .evaluation import evaluate_series
from .ml_model import load_or_train, score_readings
from .recommendations import recommend_actions
from .rules import classify_status
from .scraper import run_scraper
from .simulator import generate_demo_readings, generate_time_series


# Os caminhos são calculados a partir do pacote para funcionar em qualquer máquina.
ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
LOG_DIR = ROOT / "logs"
MODELS_DIR = ROOT / "models"
DB_PATH = DATA_DIR / "events.db"
DASHBOARD_PATH = ROOT / "dashboard.html"


def configure_logging(reset_log: bool = False) -> logging.Logger:
    """Configura um arquivo de log próprio para a automação."""

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("rpa_digital_twin")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    # Recriar o handler evita linhas duplicadas em ambientes como o Jupyter.
    for handler in logger.handlers:
        handler.close()
    logger.handlers.clear()

    file_handler = logging.FileHandler(
        LOG_DIR / "events.log",
        mode="w" if reset_log else "a",
        encoding="utf-8",
    )
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    )
    logger.addHandler(file_handler)
    return logger


def run_pipeline(reset_database: bool = False, mode: str = "serie") -> list[dict]:
    """Executa scraping, ML, decisão, persistência, log e atualização da interface."""

    logger = configure_logging(reset_log=reset_database)
    context = run_scraper(DATA_DIR)
    logger.info("contexto técnico coletado via %s | evidências=%s", context.get("collected_with"),
                context.get("scraped_evidence") or context.get("scraper_error"))

    model, model_origin = load_or_train(MODELS_DIR / "anomaly_model.joblib")
    logger.info("modelo de ML %s (%s)", model_origin, model.metadata()["algoritmo"])

    init_db(DB_PATH)
    # O modo reset é útil para uma demonstração reproduzível; sem ele, o histórico
    # permanece no SQLite entre diferentes execuções.
    if reset_database:
        clear_events(DB_PATH)

    readings = generate_time_series() if mode == "serie" else generate_demo_readings()
    score_readings(model, readings)

    processed: list[dict] = []
    to_store = []
    for reading_object in readings:
        try:
            reading = reading_object.to_dict()
            decision = classify_status(reading, context)
            recommendations = recommend_actions(reading, decision, context)
            to_store.append((reading, decision, recommendations))
            logger.info(
                "ativo=%s cenário=%s leitura=%s status=%s score_ml=%.2f motivos=%s",
                reading["asset_id"], reading["scenario"], reading["timestamp"],
                decision["status"], reading["ml_anomaly_score"], "; ".join(decision["reasons"]),
            )
            processed.append({**reading, **decision, "recommendations": recommendations})
        except Exception as exc:
            # Uma leitura inválida é registrada, mas não interrompe as demais.
            logger.exception("Falha ao processar a leitura %s: %s", reading_object, exc)

    insert_events(DB_PATH, to_store)

    summary = evaluate_series(processed) if mode == "serie" else None
    if summary:
        (DATA_DIR / "avaliacao_serie.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("avaliação da série: alarme falso=%.1f%% | falhas detectadas=%s/%s",
                    100 * summary["taxa_alarme_falso_operacao_normal"],
                    summary["falhas_injetadas_detectadas"], summary["falhas_injetadas_total"])

    # O dashboard usa todo o histórico disponível e destaca o evento mais recente.
    events = fetch_events(DB_PATH)
    render_dashboard(events, DASHBOARD_PATH, context=context, model_info=model.metadata(), summary=summary)
    (DATA_DIR / "processed_events.json").write_text(
        json.dumps(processed, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return processed


def _parse_arguments() -> argparse.Namespace:
    """Lê as opções de execução."""

    parser = argparse.ArgumentParser(
        description="Executa o robô de RPA aplicado ao Digital Twin."
    )
    parser.add_argument("--reset", action="store_true",
                        help="limpa os eventos anteriores antes de executar")
    parser.add_argument("--modo", choices=["serie", "demo"], default="serie",
                        help="serie = 288 leituras com degradações (padrão); demo = 3 cenários fixos")
    return parser.parse_args()


if __name__ == "__main__":
    # Este bloco só roda quando o módulo é chamado diretamente pelo terminal.
    arguments = _parse_arguments()
    try:
        results = run_pipeline(reset_database=arguments.reset, mode=arguments.modo)
        print(f"Pipeline executado com sucesso ({len(results)} leituras, modo {arguments.modo}).")
        if arguments.modo == "demo":
            for item in results:
                print(f"- {item['scenario']}: {item['status']} | score ML {item['ml_anomaly_score']:.2f} | "
                      f"{'; '.join(item['reasons'])}")
        else:
            resumo = json.loads((DATA_DIR / "avaliacao_serie.json").read_text(encoding="utf-8"))
            for fase in resumo["fases"]:
                print(f"- {fase['cenario']}: Normal {fase['normal']} | Alerta {fase['alerta']} | "
                      f"Crítico {fase['critico']} | antecedência {fase['antecedencia_alerta_antes_critico_min']} min")
        print(f"Dashboard: {DASHBOARD_PATH}")
        print(f"Banco SQLite: {DB_PATH}")
    except Exception as exc:
        # Uma falha geral termina com mensagem curta; os detalhes ficam no log.
        logging.getLogger("rpa_digital_twin").exception(
            "Falha geral na execução: %s", exc
        )
        raise SystemExit(f"Não foi possível concluir o pipeline: {exc}") from exc

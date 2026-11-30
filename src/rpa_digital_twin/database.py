"""Persistência dos eventos operacionais em um banco de dados SQLite.

Sprint 4: as conexões passaram a ser fechadas explicitamente (closing). Na Sprint 3,
o arquivo .db ficava travado no Windows e um dos testes falhava ao limpar a pasta temporária.
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any


def init_db(db_path: Path) -> None:
    """Cria a pasta e a tabela de eventos quando elas ainda não existem."""

    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as connection, connection:
        # A chave autoincremental ajuda a conservar a ordem histórica dos eventos.
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                asset_id TEXT NOT NULL,
                scenario TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                status TEXT NOT NULL,
                ml_anomaly_score REAL NOT NULL,
                winding_temp_c REAL NOT NULL,
                bearing_temp_c REAL NOT NULL,
                vibration_mm_s REAL NOT NULL,
                current_a REAL NOT NULL,
                reasons_json TEXT NOT NULL,
                recommendations_json TEXT NOT NULL
            )
            """
        )


def clear_events(db_path: Path) -> None:
    """Limpa somente os eventos da demonstração quando uma execução nova é desejada."""

    if not db_path.exists():
        return
    with closing(sqlite3.connect(db_path)) as connection, connection:
        connection.execute("DELETE FROM events")
        connection.execute("DELETE FROM sqlite_sequence WHERE name = 'events'")


def insert_event(
    db_path: Path,
    reading: dict[str, Any],
    decision: dict[str, Any],
    recommendations: list[str],
) -> None:
    """Registra uma ocorrência e seus detalhes de maneira parametrizada."""

    with closing(sqlite3.connect(db_path)) as connection, connection:
        # Os parâmetros ? evitam concatenar conteúdo externo diretamente no SQL.
        connection.execute(
            """
            INSERT INTO events (
                asset_id, scenario, timestamp, status, ml_anomaly_score,
                winding_temp_c, bearing_temp_c, vibration_mm_s, current_a,
                reasons_json, recommendations_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                reading["asset_id"],
                reading["scenario"],
                reading["timestamp"],
                decision["status"],
                reading["ml_anomaly_score"],
                reading["winding_temp_c"],
                reading["bearing_temp_c"],
                reading["vibration_mm_s"],
                reading["current_a"],
                json.dumps(decision["reasons"], ensure_ascii=False),
                json.dumps(recommendations, ensure_ascii=False),
            ),
        )


def insert_events(db_path: Path, items: list[tuple[dict[str, Any], dict[str, Any], list[str]]]) -> None:
    """Registra várias ocorrências em uma única transação (série temporal)."""

    with closing(sqlite3.connect(db_path)) as connection, connection:
        connection.executemany(
            """
            INSERT INTO events (
                asset_id, scenario, timestamp, status, ml_anomaly_score,
                winding_temp_c, bearing_temp_c, vibration_mm_s, current_a,
                reasons_json, recommendations_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [(r["asset_id"], r["scenario"], r["timestamp"], d["status"], r["ml_anomaly_score"],
              r["winding_temp_c"], r["bearing_temp_c"], r["vibration_mm_s"], r["current_a"],
              json.dumps(d["reasons"], ensure_ascii=False), json.dumps(rec, ensure_ascii=False))
             for r, d, rec in items],
        )


def fetch_events(db_path: Path) -> list[dict[str, Any]]:
    """Recupera o histórico em uma lista de dicionários pronta para o dashboard."""

    with closing(sqlite3.connect(db_path)) as connection, connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute("SELECT * FROM events ORDER BY id")
        return [dict(row) for row in rows]

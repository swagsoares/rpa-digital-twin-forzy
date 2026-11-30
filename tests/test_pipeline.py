"""Testes principais da automação desenvolvida para a Sprint 3."""

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from rpa_digital_twin.dashboard import render_dashboard
from rpa_digital_twin.database import fetch_events, init_db, insert_event
from rpa_digital_twin.fallback_source import FALLBACK_TECHNICAL_CONTEXT
from rpa_digital_twin.recommendations import recommend_actions
from rpa_digital_twin.rules import classify_status
from rpa_digital_twin.scraper import MotorManualScraper
from rpa_digital_twin.simulator import generate_demo_readings


class ScraperParserTest(unittest.TestCase):
    """Confere a extração da tabela técnica sem depender da internet."""

    def test_parse_temperature_table(self) -> None:
        # O trecho simula o texto que o leitor de PDF entrega ao scraper.
        sample_text = (
            "Temperature values for alarm and tripping "
            "Winding Rib-cooled motors 140 155 "
            "Bearings 110 120 Sleeve Bearings 100 110 "
            + ("Maintenance instructions. " * 30)
        )
        context = MotorManualScraper().parse(sample_text)
        limits = {
            (item["component"], item["application"]): (
                item["alarm_c"],
                item["trip_c"],
            )
            for item in context["temperature_limits"]
        }

        self.assertEqual(limits[("winding", "rib_cooled")], (140, 155))
        self.assertEqual(limits[("bearing", "rolling_bearing")], (110, 120))
        self.assertEqual(limits[("bearing", "sleeve_bearing")], (100, 110))
        # Sprint 4: o scraper também procura o troubleshooting. Como este trecho só
        # contém a tabela de temperaturas, a coleta é registrada como complementada.
        self.assertEqual(context["collected_with"], "web_scraping_complementado_por_fallback")
        self.assertEqual(context["scraped_evidence"]["temperature_limits_extracted"], 3)


class RulesEngineTest(unittest.TestCase):
    """Garante que os exemplos percorrem os três estados esperados."""

    def test_demo_scenarios(self) -> None:
        context = deepcopy(FALLBACK_TECHNICAL_CONTEXT)
        readings = [reading.to_dict() for reading in generate_demo_readings()]

        statuses = [
            classify_status(reading, context)["status"] for reading in readings
        ]

        self.assertEqual(statuses, ["Normal", "Alerta", "Crítico-Manutenção"])

    def test_invalid_nominal_current(self) -> None:
        context = deepcopy(FALLBACK_TECHNICAL_CONTEXT)
        reading = generate_demo_readings()[0].to_dict()
        reading["nominal_current_a"] = 0

        with self.assertRaisesRegex(ValueError, "maior que zero"):
            classify_status(reading, context)


class PersistenceAndDashboardTest(unittest.TestCase):
    """Valida o registro no SQLite e a atualização da interface HTML."""

    def test_database_and_dashboard(self) -> None:
        context = deepcopy(FALLBACK_TECHNICAL_CONTEXT)
        reading = generate_demo_readings()[1].to_dict()
        decision = classify_status(reading, context)
        recommendations = recommend_actions(reading, decision, context)

        # A pasta temporária impede que o teste altere as evidências da entrega.
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary_path = Path(temporary_directory)
            database_path = temporary_path / "events.db"
            dashboard_path = temporary_path / "dashboard.html"

            init_db(database_path)
            insert_event(database_path, reading, decision, recommendations)
            events = fetch_events(database_path)
            render_dashboard(events, dashboard_path)

            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["status"], "Alerta")
            self.assertTrue(dashboard_path.exists())
            dashboard_text = dashboard_path.read_text(encoding="utf-8")
            self.assertIn("Estado atual do ativo", dashboard_text)
            self.assertIn("Alerta", dashboard_text)
            self.assertTrue(json.loads(events[0]["recommendations_json"]))


if __name__ == "__main__":
    # Permite rodar este arquivo isoladamente durante o desenvolvimento.
    unittest.main()

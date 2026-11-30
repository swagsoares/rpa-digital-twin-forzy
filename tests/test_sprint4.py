"""Testes das evoluções da Sprint 4 (atendem ao feedback da Sprint 3)."""

import unittest
from copy import deepcopy

import numpy as np

from rpa_digital_twin.evaluation import evaluate_series
from rpa_digital_twin.fallback_source import FALLBACK_TECHNICAL_CONTEXT
from rpa_digital_twin.ml_model import AnomalyModel, score_readings
from rpa_digital_twin.recommendations import recommend_actions
from rpa_digital_twin.rules import classify_status
from rpa_digital_twin.scraper import MotorManualScraper
from rpa_digital_twin.simulator import SERIES_PHASES, generate_demo_readings, generate_time_series, normal_operation

MODEL = AnomalyModel().fit()


class MLModelTest(unittest.TestCase):
    """Feedback 1: o score de anomalia vem de um modelo treinado, não de um número fixo."""

    def test_false_alarm_rate_on_unseen_normal_data(self) -> None:
        scores = MODEL.score_matrix(normal_operation(2000, seed=2024))
        self.assertLess(float(np.mean(scores >= 0.55)), 0.02)

    def test_scores_rank_scenarios(self) -> None:
        readings = generate_demo_readings()
        score_readings(MODEL, readings)
        normal, alerta, critico = (r.ml_anomaly_score for r in readings)
        self.assertLess(normal, 0.55)
        self.assertGreaterEqual(alerta, 0.55)
        self.assertGreaterEqual(critico, 0.55)

    def test_ml_alone_raises_at_most_to_alert(self) -> None:
        reading = generate_demo_readings()[0].to_dict()
        reading["ml_anomaly_score"] = 0.99  # sensores normais, modelo muito desconfiado
        decision = classify_status(reading, deepcopy(FALLBACK_TECHNICAL_CONTEXT))
        self.assertEqual(decision["status"], "Alerta")
        self.assertTrue(decision["reasons"][0].startswith("modelo de ML"))


class TimeSeriesTest(unittest.TestCase):
    """Feedback 2: a demo deixa de ter só 3 leituras prontas."""

    def setUp(self) -> None:
        self.context = deepcopy(FALLBACK_TECHNICAL_CONTEXT)
        self.readings = generate_time_series()
        score_readings(MODEL, self.readings)
        self.events = []
        for r in self.readings:
            reading = r.to_dict()
            self.events.append({**reading, **classify_status(reading, self.context)})

    def test_series_size_and_phases(self) -> None:
        self.assertEqual(len(self.readings), sum(n for _, _, n in SERIES_PHASES))
        self.assertEqual({r.scenario for r in self.readings}, {p[0] for p in SERIES_PHASES})

    def test_faults_detected_before_critical_with_few_false_alarms(self) -> None:
        summary = evaluate_series(self.events)
        self.assertEqual(summary["falhas_injetadas_detectadas"], summary["falhas_injetadas_total"])
        self.assertLess(summary["taxa_alarme_falso_operacao_normal"], 0.05)
        for fase in summary["fases"]:
            if fase["falha_injetada"] != "nenhuma":
                self.assertIsNotNone(fase["primeiro_critico"])
                self.assertGreater(fase["antecedencia_alerta_antes_critico_min"], 0)


class TroubleshootingScrapingTest(unittest.TestCase):
    """Feedback 3: o troubleshooting é extraído do manual, não só da base local."""

    SAMPLE = (
        "Temperature values for alarm and tripping Winding Rib-cooled motors 140 155 "
        "Bearings 110 120 Sleeve Bearings 100 110 "
        "Stator winding becomes very hot under load Insufficient cooling due to dirty air channels; "
        "Open and clean the air channels; Overload; Measure the stator current, decrease the load; "
        "Dirty windings; Clean; Abnormal noise during operation on load. Base not aligned; "
        "Realign the motor; Defective coupling; Repair or replace the coupling; Fastening bolts loose; "
        "Retighten and lock the bolts; TROUBLESHOOTING CHART ABOUT BEARINGS "
        "Bearing overheating Excess of grease; Remove the grease drain plug; Lack of grease; "
        "Add grease to the bearing; Foreign body in the grease; Wash the bearings and lubricate; "
        "Dark spots on one side " + ("Maintenance instructions. " * 30)
    )

    def test_parse_troubleshooting_pairs(self) -> None:
        context = MotorManualScraper().parse(self.SAMPLE)
        items = {t["symptom"]: t for t in context["troubleshooting"]}
        self.assertEqual(context["collected_with"], "web_scraping")
        self.assertEqual(items["motor_overheating"]["origin"], "web_scraping")
        self.assertIn({"cause": "Overload", "action": "Measure the stator current, decrease the load"},
                      items["motor_overheating"]["pairs"])
        self.assertEqual(len(items["bearing_overheating"]["corrective_actions"]), 3)

    def test_recommendation_cites_manual_and_matches_cause(self) -> None:
        context = MotorManualScraper().parse(self.SAMPLE)
        reading = generate_demo_readings()[2].to_dict()  # corrente 133% e temperaturas acima do desligamento
        decision = classify_status(reading, context)
        actions = recommend_actions(reading, decision, context)
        self.assertTrue(any(a.startswith("[Manual WEG, Tabela 10-1]") and "Overload" in a for a in actions))

    def test_partial_section_keeps_local_fallback(self) -> None:
        context = MotorManualScraper().parse(self.SAMPLE.split("Bearing overheating")[0] + ("x " * 300))
        origins = {t["symptom"]: t["origin"] for t in context["troubleshooting"]}
        self.assertEqual(origins["bearing_overheating"], "fallback_local")
        self.assertEqual(context["collected_with"], "web_scraping_complementado_por_fallback")


if __name__ == "__main__":
    unittest.main()

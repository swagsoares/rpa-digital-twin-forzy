"""Coleta e estrutura dados técnicos de um manual público da WEG."""

import csv
import json
import re
from copy import deepcopy
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .fallback_source import FALLBACK_TECHNICAL_CONTEXT, OFFICIAL_WEG_MANUAL_URL


# A fonte padrão é um PDF hospedado no domínio oficial da fabricante.
DEFAULT_SOURCE_URL = OFFICIAL_WEG_MANUAL_URL


class MotorManualScraper:
    """Baixa o manual e procura limites de temperatura no texto extraído."""

    def __init__(self, url: str = DEFAULT_SOURCE_URL, timeout: int = 30) -> None:
        """Guarda a origem e o tempo máximo de espera de cada requisição."""

        self.url = url
        self.timeout = timeout

    @staticmethod
    def _build_session() -> requests.Session:
        """Cria uma sessão HTTP com novas tentativas para falhas temporárias."""

        # As tentativas tornam o robô mais resistente a oscilações do servidor.
        retry = Retry(
            total=3,
            connect=3,
            read=3,
            backoff_factor=0.8,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET"}),
        )
        session = requests.Session()
        session.mount("https://", HTTPAdapter(max_retries=retry))
        session.mount("http://", HTTPAdapter(max_retries=retry))
        return session

    def fetch_document(self) -> tuple[bytes, str]:
        """Baixa o documento e devolve os bytes junto ao tipo de conteúdo."""

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (compatible; Sprint3RPAStudentBot/1.0; "
                "+https://github.com/student/rpa-digital-twin)"
            )
        }

        # A sessão é fechada mesmo quando ocorre uma exceção durante o download.
        with self._build_session() as session:
            response = session.get(self.url, headers=headers, timeout=self.timeout)
            response.raise_for_status()

        content = response.content
        content_type = response.headers.get("Content-Type", "").lower()
        if len(content) < 1_024:
            raise ValueError("O documento recebido é pequeno demais para ser um manual válido.")
        return content, content_type

    @staticmethod
    def extract_text(content: bytes, content_type: str) -> str:
        """Extrai texto de PDF ou HTML sem depender do formato da fonte."""

        is_pdf = content.startswith(b"%PDF") or "application/pdf" in content_type
        if is_pdf:
            reader = PdfReader(BytesIO(content))
            pages = [page.extract_text() or "" for page in reader.pages]
            raw_text = " ".join(pages)
        else:
            # O caminho HTML mantém o coletor reutilizável para outras fontes.
            soup = BeautifulSoup(content, "html.parser")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            raw_text = soup.get_text(" ", strip=True)

        normalized_text = re.sub(r"\s+", " ", raw_text).strip()
        if len(normalized_text) < 500:
            raise ValueError("Não foi possível extrair texto técnico suficiente do manual.")
        return normalized_text

    @staticmethod
    def _numbers_after_label(text: str, label_pattern: str) -> tuple[int, int] | None:
        """Procura os dois primeiros valores de temperatura após um rótulo."""

        label = re.search(label_pattern, text, flags=re.IGNORECASE)
        if not label:
            return None

        # A janela curta reduz o risco de capturar números de outra linha da tabela.
        nearby_text = text[label.end() : label.end() + 180]
        values = [
            int(value)
            for value in re.findall(r"(?<!\d)(\d{2,3})(?!\d)", nearby_text)
            if 60 <= int(value) <= 220
        ]
        return (values[0], values[1]) if len(values) >= 2 else None

    # ------------------------------------------------------------------ Sprint 4
    # Feedback da Sprint 3: "o guia de troubleshooting vem da base local, não do
    # scraping". Agora as tabelas 10-1 e 10-2 do manual também são extraídas do PDF.
    TROUBLESHOOTING_SECTIONS = [
        # (sintoma interno, título no manual, onde começa, onde termina)
        ("motor_overheating", "Tabela 10-1 – Stator winding becomes very hot under load",
         r"Stator winding becomes very hot under load", r"Abnormal noise during operation on load"),
        ("abnormal_noise_or_vibration", "Tabela 10-1 – Abnormal noise / Noisy operation",
         r"Abnormal noise during operation on load", r"TROUBLESHOOTING CHART ABOUT BEARINGS"),
        ("bearing_overheating", "Tabela 10-2 – Bearing overheating",
         r"Bearing overheating", r"Dark spots on one side"),
    ]
    # No PDF, causas e ações vêm em sequência separadas por ";". As ações do manual
    # começam com verbo no imperativo, o que permite separar uma da outra.
    ACTION_VERBS = (
        "check", "measure", "replace", "clean", "open", "correct", "reduce", "don't", "don’t",
        "maintain", "remove", "decrease", "add", "wash", "realign", "repair", "invert", "align",
        "rewind", "provide", "perform", "retighten", "balance", "adjust", "set", "recover",
        "apply", "avoid", "contact", "from time to time",
    )

    @classmethod
    def _is_action(cls, fragment: str) -> bool:
        return fragment.lower().startswith(cls.ACTION_VERBS)

    @classmethod
    def parse_troubleshooting(cls, text: str) -> list[dict[str, Any]]:
        """Extrai causas e ações corretivas das tabelas de troubleshooting do manual."""

        # Remove rodapés de página que o leitor de PDF intercala no meio da tabela.
        clean = re.sub(r"\d+\s*\|\s*Flameproof motors\s*www\.weg\.net", " ", text)
        clean = re.sub(r"Flameproof motors\s*\|\s*\d+\s*www\.weg\.net", " ", clean)
        items: list[dict[str, Any]] = []
        for symptom, title, start_pattern, end_pattern in cls.TROUBLESHOOTING_SECTIONS:
            start = re.search(start_pattern, clean, flags=re.IGNORECASE)
            if not start:
                continue
            end = re.search(end_pattern, clean[start.end():], flags=re.IGNORECASE)
            body = clean[start.end(): start.end() + (end.start() if end else 2_500)]
            fragments = [f.strip(" .") for f in body.split(";")]
            fragments = [re.sub(r"\s+", " ", f) for f in fragments if 3 <= len(f) <= 220]
            pairs, causes, cause = [], [], None
            for fragment in fragments:
                if cls._is_action(fragment):
                    if cause:
                        pairs.append({"cause": cause, "action": fragment})
                else:
                    cause = fragment
                    causes.append(fragment)
            actions = list(dict.fromkeys(p["action"] for p in pairs))
            if len(actions) >= 3:  # só aceita a seção se ela foi reconhecida de fato
                items.append({
                    "symptom": symptom, "manual_section": title, "origin": "web_scraping",
                    "possible_causes": causes, "corrective_actions": actions, "pairs": pairs,
                })
        return items

    def parse(self, text: str) -> dict[str, Any]:
        """Combina valores encontrados no manual com o contexto de contingência."""

        context = deepcopy(FALLBACK_TECHNICAL_CONTEXT)
        context["source_url"] = self.url
        context["collected_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

        # A busca começa perto do título da tabela para evitar números de outras seções.
        table_title = re.search(
            r"temperature values for alarm and tripping",
            text,
            flags=re.IGNORECASE,
        )
        table_text = text[table_title.start() : table_title.start() + 2_500] if table_title else text

        patterns = [
            ("winding", "rib_cooled", r"Winding\s+(?:Rib[-\s]?cooled motors?)"),
            ("bearing", "rolling_bearing", r"(?<!Sleeve\s)Bearings?"),
            ("bearing", "sleeve_bearing", r"Sleeve\s+Bearings?"),
        ]
        extracted_limits: list[dict[str, Any]] = []
        for component, application, pattern in patterns:
            temperatures = self._numbers_after_label(table_text, pattern)
            if temperatures:
                alarm_c, trip_c = temperatures
                extracted_limits.append(
                    {
                        "component": component,
                        "application": application,
                        "alarm_c": alarm_c,
                        "trip_c": trip_c,
                        "note": "Valor extraído automaticamente da tabela do manual oficial.",
                    }
                )

        # Cada item extraído substitui apenas seu equivalente local. Se uma linha
        # não for reconhecida, o limite de contingência continua disponível.
        for extracted in extracted_limits:
            for index, stored in enumerate(context["temperature_limits"]):
                same_key = (
                    stored["component"] == extracted["component"]
                    and stored["application"] == extracted["application"]
                )
                if same_key:
                    context["temperature_limits"][index] = extracted
                    break

        # Troubleshooting extraído substitui o equivalente local, sintoma a sintoma.
        for item in context["troubleshooting"]:
            item.setdefault("origin", "fallback_local")
        extracted_troubleshooting = self.parse_troubleshooting(text)
        for extracted in extracted_troubleshooting:
            for index, stored in enumerate(context["troubleshooting"]):
                if stored["symptom"] == extracted["symptom"]:
                    context["troubleshooting"][index] = extracted
                    break

        expected_items = len(context["temperature_limits"])
        expected_troubleshooting = len(context["troubleshooting"])
        complete = (len(extracted_limits) == expected_items
                    and len(extracted_troubleshooting) == expected_troubleshooting)
        context["collected_with"] = (
            "web_scraping" if complete else "web_scraping_complementado_por_fallback"
        )
        context["scraped_evidence"] = {
            "manual_downloaded": True,
            "text_characters": len(text),
            "temperature_limits_extracted": len(extracted_limits),
            "temperature_limits_expected": expected_items,
            "troubleshooting_symptoms_extracted": len(extracted_troubleshooting),
            "troubleshooting_symptoms_expected": expected_troubleshooting,
            "troubleshooting_actions_extracted": sum(len(t["corrective_actions"]) for t in extracted_troubleshooting),
            "contains_maintenance_section": "maintenance" in text.lower(),
        }
        return context

    def scrape(self) -> dict[str, Any]:
        """Executa a coleta completa e ativa a contingência se algo falhar."""

        try:
            content, content_type = self.fetch_document()
            text = self.extract_text(content, content_type)
            return self.parse(text)
        except Exception as exc:
            # O erro fica registrado no JSON para deixar a execução auditável.
            context = deepcopy(FALLBACK_TECHNICAL_CONTEXT)
            context["scraper_error"] = f"{type(exc).__name__}: {exc}"
            return context


def save_context(context: dict[str, Any], data_dir: Path) -> None:
    """Salva o contexto completo em JSON e os limites em CSV."""

    data_dir.mkdir(parents=True, exist_ok=True)
    json_path = data_dir / "motor_context.json"
    csv_path = data_dir / "temperature_limits.csv"

    # O JSON preserva a estrutura completa, incluindo troubleshooting e evidências.
    with json_path.open("w", encoding="utf-8") as file:
        json.dump(context, file, indent=2, ensure_ascii=False)

    # O CSV facilita a leitura dos limites em planilhas e outras automações.
    fieldnames = ["component", "application", "alarm_c", "trip_c", "note"]
    with csv_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(context["temperature_limits"])


def run_scraper(data_dir: Path) -> dict[str, Any]:
    """Oferece uma função simples para executar e salvar o scraping."""

    context = MotorManualScraper().scrape()
    save_context(context, data_dir)
    return context

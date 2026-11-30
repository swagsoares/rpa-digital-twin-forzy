# RPA + Digital Twin de Motor Elétrico – versão final (Sprint 4)

Projeto de **AI for Robotic Process Automation**. Um robô de software coleta dados
técnicos do manual oficial do fabricante, avalia leituras de sensores com um modelo
de Machine Learning, classifica o estado do motor e registra tudo automaticamente
(SQLite, log e dashboard), sugerindo a ação de manutenção.

🔗 **Repositório:** https://github.com/swagsoares/rpa-digital-twin-forzy

📄 **Documentação final:** `docs/Documentacao_Final_Sprint4_RPA.pdf` (também em `.docx`)

## Integrantes

- Arthur Baptista – RM565346
- João – RM561738
- Nelson – RM565603
- Pietro Boroto Rodrigues – RM562407
- Vitor Soares Gonçalves – RM566181

## O que mudou da Sprint 3 para a Sprint 4

Todas as mudanças atendem ao feedback do professor na Sprint 3:

| Feedback da Sprint 3 | O que foi feito na Sprint 4 |
|---|---|
| "O modelo de ML é só um score fixo no simulador" | `ml_model.py`: **Isolation Forest** (scikit-learn) treinado com 3.000 leituras de operação normal; o score de cada leitura é calculado pelo modelo e salvo em `models/` |
| "São só 3 leituras prontas na demo" | `simulator.py`: **série temporal de 288 leituras** (48 h) com três degradações progressivas, avaliada em `evaluation.py`; os 3 cenários continuam disponíveis em `--modo demo` |
| "O guia de troubleshooting vem da base local, não do scraping" | `scraper.py`: extrai as **tabelas 10-1 e 10-2 do manual WEG** (31 pares causa → ação); as recomendações citam a tabela e a causa provável; a base local virou só contingência |

Também foram feitas melhorias de robustez:
- conexões SQLite fechadas explicitamente (na Sprint 3, um teste falhava no Windows);
- motivos detalhados por regra no log e no banco;
- o ML eleva o status no máximo até Alerta, porque a severidade crítica vem dos limites físicos do fabricante;
- o dashboard ganhou gráficos de tendência, contadores e a origem dos dados;
- o número de testes automáticos passou de 4 para 12.

## Resultados (execução incluída na entrega)

| Indicador | Resultado |
|---|---|
| Scraping do manual | limites 3/3 e troubleshooting 3/3 sintomas (31 ações), modo `web_scraping` |
| Alarme falso do modelo em 2.000 leituras normais nunca vistas | 0,55% |
| Alarme falso do robô nas 120 leituras normais da série | 0% |
| Falhas injetadas detectadas | 3 de 3 |
| Antecedência do Alerta antes do Crítico (com ML × sem ML) | ventilação 250 × 90 min · rolamento 340 × 210 min · sobrecarga 230 × 150 min |
| Testes automáticos | 12 de 12 aprovados |

## Arquitetura

```text
src/rpa_digital_twin/
├── scraper.py          # download do PDF oficial (retry), limites + troubleshooting → JSON/CSV
├── fallback_source.py  # contexto técnico de contingência (sem rede)
├── ml_model.py         # Isolation Forest: treino, calibração do score, persistência (Sprint 4)
├── simulator.py        # 3 cenários + série temporal com degradações (Sprint 4)
├── rules.py            # motor de regras Normal / Alerta / Crítico-Manutenção
├── recommendations.py  # ações do manual escolhidas pela causa provável
├── evaluation.py       # métricas da série: alarme falso, detecção, antecedência (Sprint 4)
├── database.py         # SQLite
├── dashboard.py        # painel HTML com tendências
└── main.py             # orquestração (--modo serie | demo)
```

## Como executar

Requer Python 3.10 ou superior.

```bash
python -m pip install -r requirements.txt
# série temporal de 288 leituras (padrão)
PYTHONPATH=src python -m rpa_digital_twin.main --reset
# os 3 cenários da Sprint 3
PYTHONPATH=src python -m rpa_digital_twin.main --reset --modo demo
# testes
PYTHONPATH=src python -m unittest discover -s tests -v
```

No Windows (PowerShell): `$env:PYTHONPATH="src"` antes dos comandos.
Se o manual não puder ser baixado, o robô usa a base local e registra isso em `data/motor_context.json`.

**Google Colab:** abra `notebooks/Sprint4_RPA_Digital_Twin_Colab.ipynb` e execute as células em ordem.

## Arquivos gerados

- `data/motor_context.json` e `data/temperature_limits.csv`: contexto técnico extraído e evidências do scraping.
- `models/anomaly_model.joblib` e `models/anomaly_model.json`: modelo treinado e seus metadados.
- `data/events.db`: histórico das 288 ocorrências.
- `logs/events.log`: registro cronológico.
- `data/avaliacao_serie.json` e `data/comparativo_com_sem_ml.json`: métricas da série.
- `dashboard.html`: estado atual, tendências e histórico.

> Projeto acadêmico. Em uma planta real, os limites devem ser confirmados na placa e no manual
> do motor instalado, e o modelo precisa ser treinado com dados reais desse motor.

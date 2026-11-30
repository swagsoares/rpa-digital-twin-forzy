# Checklist dos entregáveis

Esta conferência relaciona cada item solicitado com sua implementação e sua
evidência dentro do projeto.

| Nº | Entregável solicitado | Situação | Implementação e evidência |
|---:|---|:---:|---|
| 1 | Web scraping real e robusto | Concluído | `scraper.py` baixa um PDF oficial da WEG, usa novas tentativas, valida o arquivo, extrai texto e gera `motor_context.json` e `temperature_limits.csv`. |
| 2 | Enriquecimento do contexto | Concluído | `fallback_source.py` e o JSON reúnem limites térmicos, condições operacionais, causas e ações corretivas. |
| 3 | Integração com saída de ML/DL | Concluído | `simulator.py` fornece score e rótulo de anomalia junto às leituras de sensores. |
| 4 | Motor de regras | Concluído | `rules.py` combina temperatura, vibração, corrente, score e limites do manual. |
| 5 | SQLite e arquivo de log | Concluído | `database.py`, `data/events.db` e `logs/events.log` registram as ocorrências automaticamente. |
| 6 | Atualização do status | Concluído | `dashboard.py` gera `dashboard.html` com estado atual e histórico. |
| 7 | Recomendações de manutenção | Concluído | `recommendations.py` cruza sensores, decisão e troubleshooting técnico. |
| 8 | Exceções e modularidade | Concluído | Há validações, `try/except`, fallback e oito módulos com responsabilidades separadas. |
| 9 | README completo | Concluído | `README.md` apresenta arquitetura, execução, Colab, evidências e critérios. |
| 10 | Notebook Colab executável | Concluído | `Sprint3_RPA_Digital_Twin_Colab.ipynb` instala dependências e demonstra o fluxo completo. |
| 11 | Mapa mental e fluxo | Concluído | `mapa_mental_fluxo.md` contém Mermaid, resumo e mapa textual. |
| 12 | Dados e três cenários | Concluído | `sensor_examples.csv` e `simulator.py` incluem Normal, Alerta e Crítico. |

## Validações realizadas

- Compilação de todos os módulos Python.
- Testes unitários do parser, das regras, do SQLite e do dashboard.
- Execução do pipeline com os três cenários.
- Validação estrutural e execução sequencial do notebook.
- Consulta ao SQLite para conferir um evento de cada status.
- Verificação dos arquivos JSON, CSV, HTML, Markdown e log gerados.

## Resultado

Os 12 itens foram implementados. A contingência do scraper é intencional e deixa
registrado no JSON quando a rede ou a fonte externa não está disponível.

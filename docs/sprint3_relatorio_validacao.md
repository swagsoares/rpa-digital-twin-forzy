# Relatório de validação

Esta validação foi realizada após a revisão do código, dos textos e dos
entregáveis da Sprint 3.

| Verificação | Resultado |
|---|---|
| Download do manual oficial da WEG | Concluído |
| Texto extraído do PDF | 174.039 caracteres |
| Limites técnicos extraídos | 3 de 3 |
| Modo registrado no JSON | `web_scraping` |
| Compilação dos módulos | Sem erros |
| Testes automáticos | 4 testes aprovados |
| Cenários no SQLite | Normal, Alerta e Crítico-Manutenção |
| Células de código do notebook | 7 de 7 executadas |
| Dashboard HTML | Gerado com o último status crítico |
| Revisão de português | Textos, comentários e artefatos revisados |

## Limites confirmados no scraping

| Componente | Aplicação | Alarme | Desligamento |
|---|---|---:|---:|
| Enrolamento | Refrigerado por aletas | 140 °C | 155 °C |
| Mancal | Rolamento | 110 °C | 120 °C |
| Mancal | Deslizamento | 100 °C | 110 °C |

## Observação sobre a contingência

O notebook também foi executado em um ambiente sem acesso externo. Nessa
situação, as sete células continuaram funcionando com o fallback local, como
previsto no tratamento de exceções.

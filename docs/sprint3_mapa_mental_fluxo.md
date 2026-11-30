# Mapa mental e fluxo da automação

O diagrama abaixo resume o caminho percorrido pelos dados, desde a consulta ao
manual até a atualização do Digital Twin.

```mermaid
flowchart TD
    A[Início da rotina RPA] --> B[Baixar o manual técnico oficial da WEG]
    B --> C{A coleta foi concluída?}
    C -->|Sim| D[Extrair limites e evidências do PDF]
    C -->|Não| E[Usar a base local de contingência]
    D --> F[Gerar JSON e CSV técnicos]
    E --> F
    F --> G[Receber as leituras dos sensores]
    G --> H[Receber a saída simulada do modelo ML/DL]
    H --> I[Aplicar o motor de regras]
    I --> J{Status do ativo}
    J -->|Normal| K[Manter o monitoramento]
    J -->|Alerta| L[Recomendar verificação preventiva]
    J -->|Crítico-Manutenção| M[Recomendar parada e inspeção]
    K --> N[Registrar a ocorrência no SQLite]
    L --> N
    M --> N
    N --> O[Gravar o evento no arquivo de log]
    O --> P[Atualizar o dashboard do Digital Twin]
```

## Leitura resumida

A automação tenta enriquecer o contexto do motor com uma fonte externa oficial.
Depois, cruza esse contexto com as leituras simuladas dos sensores e com a saída
de um modelo de IA. O motor de regras decide se o ativo está em operação normal,
em alerta ou em condição crítica. Todas as ocorrências são registradas no banco
SQLite e no log, e o estado mais recente aparece no dashboard.

## Mapa mental textual

- Coleta externa: download, validação, extração do PDF e contingência.
- Enriquecimento: limites térmicos, condições operacionais e troubleshooting.
- Inteligência: score e rótulo de anomalia simulados.
- Decisão: regras de temperatura, vibração, corrente e score de anomalia.
- Automação: classificação, recomendações, banco, log e dashboard.
- Evidências: JSON, CSV, SQLite, log, HTML e notebook.

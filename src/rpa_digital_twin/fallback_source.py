"""Contexto técnico local usado quando o manual não estiver acessível.

Como o site externo pode ficar indisponível durante uma apresentação, mantive
uma cópia estruturada dos principais valores do manual oficial da WEG. Essa
contingência não substitui o scraping: ela apenas permite que o restante da
automação continue funcionando e registra claramente a forma de coleta usada.
"""

# Fonte oficial consultada para organizar os limites e as ações de manutenção.
OFFICIAL_WEG_MANUAL_URL = (
    "https://static.weg.net/medias/downloadcenter/haa/h3e/"
    "WEG-w22xd-flameproof-motors-installation-operation-and-maintenance-"
    "manual-13564560-manual-english-web.pdf"
)


# O dicionário segue o mesmo formato produzido pelo scraper. Desse modo, os
# outros módulos não precisam saber se os dados vieram da internet ou do fallback.
FALLBACK_TECHNICAL_CONTEXT = {
    "source_name": (
        "WEG W22Xd - Manual de instalação, operação e manutenção de motores"
    ),
    "source_url": OFFICIAL_WEG_MANUAL_URL,
    "source_type": "manual_pdf_oficial",
    "collected_with": "fallback_local",
    "temperature_limits": [
        {
            "component": "winding",
            "application": "rib_cooled",
            "alarm_c": 140,
            "trip_c": 155,
            "note": (
                "Valores máximos de alarme e desligamento para enrolamentos "
                "de motores W22Xd refrigerados por aletas."
            ),
        },
        {
            "component": "bearing",
            "application": "rolling_bearing",
            "alarm_c": 110,
            "trip_c": 120,
            "note": "Valores máximos para mancais com rolamentos.",
        },
        {
            "component": "bearing",
            "application": "sleeve_bearing",
            "alarm_c": 100,
            "trip_c": 110,
            "note": "Valores máximos para mancais de deslizamento.",
        },
    ],
    "operating_conditions": {
        "max_ambient_c": 40,
        "min_ambient_c": -20,
        "max_altitude_m": 1000,
        "voltage_tolerance_percent": 10,
        "note": (
            "Condições de referência para a simulação. Em uma aplicação real, "
            "a placa do motor e o manual do modelo instalado têm prioridade."
        ),
    },
    "troubleshooting": [
        {
            "symptom": "motor_overheating",
            "possible_causes": [
                "insufficient_cooling",
                "overload",
                "too_many_starts_per_hour",
                "supply_voltage_too_high_or_low",
                "voltage_unbalance",
                "blocked_air_inlet",
            ],
            "corrective_actions": [
                "Limpar entradas, saídas de ar e aletas de refrigeração.",
                "Medir a corrente do motor e avaliar se existe sobrecarga mecânica.",
                "Verificar a tensão de alimentação e a queda de tensão nos cabos.",
                "Verificar o desbalanceamento de tensão e uma possível falta de fase.",
            ],
        },
        {
            "symptom": "bearing_overheating",
            "possible_causes": [
                "excess_grease_or_oil",
                "old_or_wrong_lubricant",
                "lack_of_lubrication",
                "excessive_belt_tension",
                "excessive_axial_or_radial_load",
            ],
            "corrective_actions": [
                "Revisar a lubrificação conforme a recomendação do fabricante.",
                "Reduzir a tensão da correia ou a carga aplicada ao eixo.",
                "Inspecionar os rolamentos e substituí-los se houver desgaste.",
            ],
        },
        {
            "symptom": "abnormal_noise_or_vibration",
            "possible_causes": [
                "misalignment",
                "unbalanced_components",
                "loose_bolts",
                "damaged_bearings",
                "foundation_resonance",
            ],
            "corrective_actions": [
                "Conferir o alinhamento e o nivelamento da base.",
                "Reapertar os parafusos e verificar o acoplamento.",
                "Medir a vibração e inspecionar os rolamentos.",
            ],
        },
    ],
}

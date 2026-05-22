import json, os
from tools import get_tyre_data, get_tyre_model, get_gap_to_rival, get_recent_pit_stops
from config import DRIVER, RIVALS, YEAR, RACE

def load_quali_context() -> dict:
    if os.path.exists('qualifying_context.json'):
        with open('qualifying_context.json') as f:
            return json.load(f)
    return {}

def rival_agent(rivals: list, lap: int) -> dict:
    """Scan rivals and predict pit windows using local heuristics.

    Threat levels:
      HIGH  — within 3 laps of compound cliff (pit imminent)
      MEDIUM — within 6 laps of cliff (building toward stop)
      LOW   — healthy tyres, no imminent threat
    Also flags rivals running behind VER within the pit-stop window (~22s)
    because they could gain track position if VER pits first.
    """
    quali_ctx = load_quali_context()
    grid = {d['driver']: d for d in quali_ctx.get('grid', [])}

    # Pre-fetch cliff laps for each compound once
    tyre_cliffs: dict = {}
    for compound in ['SOFT', 'MEDIUM', 'HARD']:
        model = get_tyre_model(compound)
        tyre_cliffs[compound] = model.get('cliff_lap', 99)

    # Drivers who pitted very recently are on fresh rubber — they're a threat, not harmless
    recent_pits = get_recent_pit_stops(lap, window=2).get('drivers_who_pitted', [])

    threats = []
    predicted_pit_laps: dict = {}
    scored: list = []  # (urgency, driver) for picking highest threat

    for driver in rivals:
        try:
            data = get_tyre_data(driver, lap)
            if 'error' in data:
                continue

            compound = data.get('compound', 'MEDIUM')
            age = data.get('tyre_age_laps', 0)
            cliff = tyre_cliffs.get(compound, 99)
            laps_to_cliff = max(0, cliff - age)

            gap_data = get_gap_to_rival(DRIVER, driver, lap)
            position_loss_risk = gap_data.get('position_loss_risk', False)
            rival_ahead = gap_data.get('rival_ahead', False)

            # A rival who just pitted is now on fresh tyres and will be faster
            just_pitted = driver in recent_pits

            if just_pitted and not rival_ahead:
                # Fresh-tyre rival behind VER — high threat, they will close fast
                urgency = 3
                threats.append(driver)
                predicted_pit_laps[driver] = lap  # already pitted
            elif laps_to_cliff <= 3:
                urgency = 3  # about to pit — imminent strategic move
                threats.append(driver)
                predicted_pit_laps[driver] = lap + max(1, laps_to_cliff)
            elif laps_to_cliff <= 6 or position_loss_risk:
                urgency = 2  # approaching window or dangerous gap
                threats.append(driver)
                predicted_pit_laps[driver] = lap + laps_to_cliff
            else:
                urgency = 1  # no immediate threat

            scored.append((urgency, driver))
        except Exception as e:
            print(f'[Rival Intel] Error scanning {driver}: {e}')

    scored.sort(key=lambda x: x[0], reverse=True)
    highest_threat = scored[0][1] if scored and scored[0][0] >= 2 else 'NONE'

    reason = (
        f'{len(threats)} rival(s) near pit window at lap {lap}: {threats}'
        if threats else f'No imminent pit threats at lap {lap}'
    )
    print(f'[Rival Intel] {reason}')
    return {
        'threats': threats,
        'highest_threat': highest_threat,
        'predicted_rival_pit_laps': predicted_pit_laps,
        'reason': reason
    }

def orchestrated_strategy(driver: str, rivals: list, lap: int,
                          laps_remaining: int = 0, analysis_trigger: str = 'scheduled') -> tuple:
    from agent import run_strategy_agent, human_gate
    from memory import save_decision

    print(f'\n[Orchestrator] Lap {lap} | Trigger: {analysis_trigger} | {laps_remaining} laps left')
    intel = rival_agent(rivals, lap)
    print(f'[Orchestrator] Intel: {intel}')

    decision = run_strategy_agent(
        driver, lap, rivals=rivals,
        extra_context=str(intel),
        laps_remaining=laps_remaining,
        analysis_trigger=analysis_trigger
    )
    gate = human_gate(decision)
    save_decision(lap, driver, decision[:100])
    return decision, gate

if __name__ == '__main__':
    decision, gate = orchestrated_strategy(DRIVER, RIVALS, 24, laps_remaining=33)
    print('\n=== ORCHESTRATED DECISION ===')
    print(decision)
    print(f'Gate: {gate}')

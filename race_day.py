from live_timing import F1LiveTiming
from rival_agent import orchestrated_strategy
from memory import save_decision, strategy_db
from tools import get_race_order, get_safety_car_status, get_recent_pit_stops
from config import YEAR, RACE, DRIVER, RIVALS, TOTAL_LAPS, REPLAY_MODE, ANALYSE_EVERY
import json, datetime, os

RACE_YEAR = YEAR
RACE_NAME = RACE

def check_prerace_files():
    print('\n=== PRE-RACE PIPELINE CHECK ===')
    files = {
        'tyre_model.json': 'Practice tyre degradation model',
        'qualifying_context.json': 'Qualifying grid positions',
    }
    all_ready = True
    for fname, desc in files.items():
        exists = os.path.exists(fname)
        print(f'  {desc}: {"✓ Ready" if exists else "✗ MISSING"}')
        if not exists:
            all_ready = False
    if not all_ready:
        print('\nWARNING: Run pre_race_pipeline.py and qualifying_pipeline.py first.')
    else:
        print('\nAll pre-race data ready.\n')
    return all_ready

def _get_trigger(lap: int, last_analysed: int, live_rivals: list):
    """Return the trigger reason if this lap warrants an analysis, else None."""
    # Always analyse on scheduled laps
    if lap % ANALYSE_EVERY == 0:
        return 'scheduled'
    # Don't fire event triggers on consecutive laps (1 lap minimum cooldown)
    if lap - last_analysed < 1:
        return None
    # Safety car / VSC - biggest free strategic window
    sc = get_safety_car_status(lap)
    if sc.get('active'):
        return f'{sc["status"]} deployed'
    # Any live rival just pitted - react immediately
    pits = get_recent_pit_stops(lap, window=1)
    just_pitted = [d for d in pits.get('drivers_who_pitted', []) if d in live_rivals]
    if just_pitted:
        return f'rival pitted: {just_pitted}'
    return None

def run_race_day():
    check_prerace_files()
    timing = F1LiveTiming(year=RACE_YEAR, race=RACE_NAME, replay=REPLAY_MODE)
    race_log = []
    last_analysed_lap = 0

    print(f'{"="*55}')
    print(f'RED BULL RACE STRATEGY AGENT')
    print(f'{RACE_NAME} {RACE_YEAR} - Driver: {DRIVER}')
    print(f'Config rivals (fallback): {RIVALS}')
    print(f'Mode: {"REPLAY" if REPLAY_MODE else "LIVE"}')
    print(f'{"="*55}')

    for lap in range(1, TOTAL_LAPS + 1):
        # Resolve actual race-order rivals - handles retirements and position changes
        live_rivals = get_race_order(DRIVER, lap, n=2)
        if not live_rivals:
            live_rivals = RIVALS

        trigger = _get_trigger(lap, last_analysed_lap, live_rivals)
        if trigger is None:
            continue

        last_analysed_lap = lap
        laps_remaining = TOTAL_LAPS - lap

        print(f'\n{"-"*45}')
        print(f'LAP {lap} | Trigger: {trigger} | {laps_remaining} laps remaining')
        print(f'Live rivals: {live_rivals}')

        decision, gate = orchestrated_strategy(
            DRIVER, live_rivals, lap,
            laps_remaining=laps_remaining,
            analysis_trigger=trigger
        )

        if REPLAY_MODE:
            rb_actual = 'STAY OUT'
        else:
            print('\nAgent recommendation:')
            print(decision[:300])
            rb_actual = input(f'\nWhat did Red Bull do at lap {lap}? (PIT/STAY/MONITOR): ').upper()

        agreed = 'YES' if rb_actual in decision.upper() else 'NO'
        race_log.append({
            'lap': lap, 'trigger': trigger, 'laps_remaining': laps_remaining,
            'rivals': live_rivals, 'decision': decision[:200],
            'gate': gate, 'rb_actual': rb_actual, 'agreed': agreed
        })
        save_decision(lap, DRIVER, decision[:100], actual_rb_decision=rb_actual)
        print(f'Red Bull: {rb_actual} | Agent agreed: {agreed}')

    print(f'\n{"="*55}')
    print('POST-RACE STRATEGY REPORT')
    print(f'{"="*55}')
    total = len(race_log)
    agreements = sum(1 for r in race_log if r['agreed'] == 'YES')
    event_triggers = sum(1 for r in race_log if r['trigger'] != 'scheduled')
    pct = int(agreements / total * 100) if total > 0 else 0
    print(f'Total analyses: {total} ({total - event_triggers} scheduled + {event_triggers} event-triggered)')
    print(f'Agreement rate: {agreements}/{total} ({pct}%)')
    disagreements = [r for r in race_log if r['agreed'] == 'NO']
    if disagreements:
        print('\nDisagreements:')
        for d in disagreements:
            print(f'  Lap {d["lap"]} [{d["trigger"]}]: Agent → {d["decision"][:60]}...')
            print(f'                        Red Bull → {d["rb_actual"]}')
    print(f'\nMemory bank: {strategy_db.count()} entries')
    report = f'race_report_{RACE_NAME}_{RACE_YEAR}_{datetime.date.today()}.json'
    with open(report, 'w') as f:
        json.dump(race_log, f, indent=2)
    print(f'Report saved: {report}')
    return race_log

if __name__ == '__main__':
    run_race_day()

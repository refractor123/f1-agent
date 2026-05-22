import fastf1
import pandas as pd
import json
from config import YEAR, RACE

fastf1.Cache.enable_cache('f1_cache')

def load_qualifying_context():
    print(f'Loading qualifying: {RACE} {YEAR}...')
    quali = fastf1.get_session(YEAR, RACE, 'Q')
    quali.load()

    results = quali.results[['Abbreviation','Position','Q1','Q2','Q3']].copy()
    results = results.sort_values('Position')

    q2_laps = quali.laps[['Driver','Compound']].drop_duplicates('Driver')

    grid = []
    for _, row in results.iterrows():
        driver = row['Abbreviation']
        q2_tyre = q2_laps[q2_laps['Driver'] == driver]['Compound'].values
        grid.append({
            'driver': driver,
            'grid_position': int(row['Position']),
            'race_start_compound': str(q2_tyre[0]) if len(q2_tyre) > 0 else 'UNKNOWN',
            'q3_time_sec': round(row['Q3'].total_seconds(), 3) if pd.notna(row['Q3']) else None
        })

    context = {'circuit': RACE, 'year': YEAR, 'grid': grid}

    ver = next((g for g in grid if g['driver'] == 'VER'), None)
    if ver:
        print(f'\nVER qualifying result:')
        print(f'  Grid position   : P{ver["grid_position"]}')
        print(f'  Race start tyre : {ver["race_start_compound"]}')
        strategy = 'DEFEND' if ver['grid_position'] == 1 else 'ATTACK' if ver['grid_position'] > 3 else 'BALANCED'
        context['ver_strategy_mode'] = strategy
        print(f'  Strategy mode   : {strategy}')

    with open('qualifying_context.json', 'w') as f:
        json.dump(context, f, indent=2)
    print('\nSaved to qualifying_context.json')

    print(f'\nTop 5 grid:')
    for d in grid[:5]:
        print(f'  P{d["grid_position"]}: {d["driver"]} on {d["race_start_compound"]}')

    return context

if __name__ == '__main__':
    load_qualifying_context()

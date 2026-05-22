import fastf1
import pandas as pd
import json, os
from config import YEAR, RACE, has_sprint

fastf1.Cache.enable_cache('f1_cache')

def load_sprint_data():
    if not has_sprint():
        print(f'{RACE} {YEAR} does not have a sprint race.')
        print('Skipping sprint integration — practice model will be used.')
        return None

    print(f'Loading sprint: {RACE} {YEAR}...')
    try:
        sprint = fastf1.get_session(YEAR, RACE, 'S')
        sprint.load()
    except Exception as e:
        print(f'Sprint data not available: {e}')
        return None

    laps = sprint.laps[['Driver','LapTime','Compound','TyreLife','IsAccurate']].copy()
    laps['LapTimeSec'] = laps['LapTime'].dt.total_seconds()
    laps = laps[(laps['IsAccurate'] == True) & (laps['LapTimeSec'] < 120) & (laps['LapTimeSec'] > 70)]

    sprint_model = {}
    for compound in ['SOFT','MEDIUM','HARD']:
        data = laps[laps['Compound'] == compound]
        if len(data) < 5:
            continue
        if data['TyreLife'].std() > 0:
            deg_rate = round(
                (data['LapTimeSec'].max() - data['LapTimeSec'].min()) / max(data['TyreLife'].max(), 1), 4
            )
            sprint_model[compound] = {
                'sprint_deg_per_lap': deg_rate,
                'sprint_samples': len(data),
            }
            print(f'Sprint {compound}: deg rate {deg_rate}s/lap ({len(data)} laps)')

    if os.path.exists('tyre_model.json'):
        with open('tyre_model.json') as f:
            model = json.load(f)
        for compound, sprint_data in sprint_model.items():
            if compound in model:
                model[compound].update(sprint_data)
                model[compound]['source'] = model[compound].get('source','') + '+Sprint'
        with open('tyre_model.json', 'w') as f:
            json.dump(model, f, indent=2)
        print('\nTyre model updated with sprint data.')
    else:
        print('No tyre model found — run pre_race_pipeline.py first')

    return sprint_model

if __name__ == '__main__':
    load_sprint_data()

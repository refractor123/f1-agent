import fastf1
import pandas as pd
import numpy as np
import json
from scipy.optimize import curve_fit
from config import YEAR, RACE, CIRCUIT_BASELINES

fastf1.Cache.enable_cache('f1_cache')
MIN_STINT_LAPS = 10

def load_session(session_type: str):
    print(f'Loading {RACE} {YEAR} {session_type}...')
    s = fastf1.get_session(YEAR, RACE, session_type)
    s.load()
    return s

def extract_long_runs(session, min_laps: int = MIN_STINT_LAPS) -> pd.DataFrame:
    laps = session.laps[['Driver','LapNumber','LapTime','Compound','TyreLife','IsAccurate']].copy()
    laps = laps[laps['IsAccurate'] == True].copy()
    laps['LapTimeSec'] = laps['LapTime'].dt.total_seconds()
    laps = laps[(laps['LapTimeSec'] > 90) & (laps['LapTimeSec'] < 110)]
    laps = laps.copy()
    laps['Stint'] = laps.groupby('Driver')['Compound'].transform(
        lambda x: (x != x.shift()).cumsum()
    )
    stint_lengths = laps.groupby(['Driver','Stint'])['LapNumber'].count()
    long_stints = stint_lengths[stint_lengths >= min_laps].reset_index()
    long_stints.columns = ['Driver','Stint','LapCount']
    merged = laps.merge(long_stints[['Driver','Stint']], on=['Driver','Stint'])
    return merged

def fit_degradation(stint_data: pd.DataFrame, compound: str) -> dict:
    def linear(x, base, deg):
        return base + deg * x
    try:
        popt, _ = curve_fit(linear, stint_data['TyreLife'], stint_data['LapTimeSec'])
        base_time, deg_rate = popt
        deg_rate = max(deg_rate, 0.01)
        thresholds = {'SOFT': 2.0, 'MEDIUM': 2.5, 'HARD': 3.0}
        threshold = thresholds.get(compound, 2.0)
        fp2_cliff = int(threshold / deg_rate) if deg_rate > 0 else 99
        fp2_cliff = max(fp2_cliff, 12)
        return {
            'base_time_sec': round(base_time, 2),
            'deg_per_lap_sec': round(deg_rate, 4),
            'cliff_lap_fp2_raw': fp2_cliff,
            'samples': len(stint_data)
        }
    except Exception as e:
        return {'error': str(e), 'samples': len(stint_data)}

def build_tyre_model():
    print(f'\n=== PRE-RACE TYRE MODEL BUILDER ===')
    print(f'Circuit: {RACE} {YEAR}\n')

    # Miami sprint weekend - only FP1 available, try FP2 first
    fp_session = None
    for session_type in ['FP2', 'FP1']:
        try:
            fp_session = load_session(session_type)
            print(f'Using {session_type} for tyre model')
            break
        except Exception as e:
            print(f'{session_type} not available: {e}')

    baseline = CIRCUIT_BASELINES.get(RACE, {'SOFT': 18, 'MEDIUM': 30, 'HARD': 42})
    model = {}

    if fp_session is None:
        print('No practice session available - using historical baselines only')
        for compound in ['SOFT','MEDIUM','HARD']:
            hist_cliff = baseline[compound]
            model[compound] = {
                'cliff_lap': hist_cliff,
                'deg_per_lap_sec': round(1.5 / hist_cliff, 4),
                'base_time_sec': None,
                'samples': 0,
                'source': 'historical_baseline_only',
                'compound': compound, 'circuit': RACE, 'year': YEAR
            }
    else:
        long_runs = extract_long_runs(fp_session)
        for compound in ['SOFT','MEDIUM','HARD']:
            data = long_runs[long_runs['Compound'] == compound]
            hist_cliff = baseline[compound]
            if len(data) < MIN_STINT_LAPS:
                print(f'{compound}: insufficient data ({len(data)} laps) - using historical baseline')
                model[compound] = {
                    'cliff_lap': hist_cliff,
                    'deg_per_lap_sec': round(1.5 / hist_cliff, 4),
                    'base_time_sec': None,
                    'samples': len(data),
                    'source': 'historical_baseline',
                    'compound': compound, 'circuit': RACE, 'year': YEAR
                }
                continue
            result = fit_degradation(data, compound)
            if 'error' in result:
                print(f'{compound}: curve fit failed - using historical baseline')
                model[compound] = {
                    'cliff_lap': hist_cliff,
                    'deg_per_lap_sec': round(1.5 / hist_cliff, 4),
                    'base_time_sec': None,
                    'samples': result['samples'],
                    'source': 'historical_baseline',
                    'compound': compound, 'circuit': RACE, 'year': YEAR
                }
                continue
            fp_cliff = result['cliff_lap_fp2_raw']
            blended_cliff = int(0.4 * fp_cliff + 0.6 * hist_cliff)
            model[compound] = {
                'cliff_lap': blended_cliff,
                'cliff_lap_fp2_raw': fp_cliff,
                'cliff_lap_historical': hist_cliff,
                'deg_per_lap_sec': result['deg_per_lap_sec'],
                'base_time_sec': result['base_time_sec'],
                'samples': result['samples'],
                'source': 'FP+historical_blend',
                'compound': compound, 'circuit': RACE, 'year': YEAR
            }
            print(f'{compound}: cliff lap ~{blended_cliff} '
                  f'(FP raw: {fp_cliff}, historical: {hist_cliff}), '
                  f'deg {result["deg_per_lap_sec"]}s/lap '
                  f'({result["samples"]} samples)')

    with open('tyre_model.json', 'w') as f:
        json.dump(model, f, indent=2)
    print('\nModel saved to tyre_model.json')
    return model

def analyse_fp_baseline(session_type: str = 'FP1'):
    try:
        fp = load_session(session_type)
        laps = fp.laps[['Driver','LapTime','Compound','TyreLife']].copy()
        laps['LapTimeSec'] = laps['LapTime'].dt.total_seconds()
        laps = laps[(laps['LapTimeSec'] > 90) & (laps['LapTimeSec'] < 110)]
        summary = laps.groupby('Compound')['LapTimeSec'].agg(['mean','min','count']).round(2)
        print(f'\n{session_type} Compound baseline:')
        print(summary)
        return summary.to_dict()
    except Exception as e:
        print(f'{session_type} baseline failed: {e}')
        return {}

if __name__ == '__main__':
    model = build_tyre_model()
    print('\nFull model:')
    print(json.dumps(model, indent=2))
    print('\n--- FP1 Baseline ---')
    analyse_fp_baseline('FP1')

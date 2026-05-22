import fastf1
import pandas as pd
import json, os
from config import YEAR, RACE

fastf1.Cache.enable_cache('f1_cache')

session = fastf1.get_session(YEAR, RACE, 'R')
session.load()

TYRE_MODEL_FILE = 'tyre_model.json'

def get_tyre_data(driver: str, lap: int) -> dict:
    """Get current tyre compound and age for a driver.
    Use this first before any strategy decision."""
    try:
        laps = session.laps.pick_drivers(driver)
        laps = laps[laps['LapNumber'] <= lap]
        if laps.empty:
            return {'error': f'No data for {driver} at lap {lap}'}
        latest = laps.iloc[-1]
        return {
            'driver': driver,
            'compound': str(latest['Compound']),
            'tyre_age_laps': int(latest['TyreLife']),
            'lap_time_sec': round(latest['LapTime'].total_seconds(), 2)
        }
    except Exception as e:
        return {'error': str(e)}

def get_gap_to_rival(driver: str, rival: str, lap: int) -> dict:
    """Get actual race gap in seconds between our driver and a rival.
    Use to check if pitting will cost a track position."""
    try:
        driver_laps = session.laps.pick_drivers(driver)
        rival_laps = session.laps.pick_drivers(rival)
        d_lap = driver_laps[driver_laps['LapNumber'] == lap]
        r_lap = rival_laps[rival_laps['LapNumber'] == lap]
        if d_lap.empty or r_lap.empty:
            return {'driver': driver, 'rival': rival, 'gap_seconds': 999, 'rival_ahead': False, 'position_loss_risk': False}
        d_pos = int(d_lap.iloc[-1].get('Position', 99))
        r_pos = int(r_lap.iloc[-1].get('Position', 99))
        # Use cumulative session time - not single lap time - for actual on-track gap
        d_time = d_lap.iloc[-1]['Time'].total_seconds()
        r_time = r_lap.iloc[-1]['Time'].total_seconds()
        gap_seconds = round(abs(d_time - r_time), 2)
        rival_ahead = r_time < d_time  # rival crossed this lap marker earlier = rival in front
        # Position loss risk: rival is behind us but within the pit stop window (~22s)
        position_loss_risk = not rival_ahead and gap_seconds < 22
        return {
            'driver': driver,
            'rival': rival,
            'gap_seconds': gap_seconds,
            'rival_ahead': rival_ahead,
            'position_loss_risk': position_loss_risk
        }
    except Exception as e:
        return {'driver': driver, 'rival': rival, 'gap_seconds': 999, 'rival_ahead': False, 'error': str(e)}

def get_weather(lap: int) -> dict:
    """Get track temperature and rain probability at the actual session time for this lap.
    Always call before recommending a tyre compound change."""
    try:
        weather = session.weather_data
        if weather is None or weather.empty:
            return {'track_temp_c': 35, 'air_temp_c': 28, 'rain_probability': 0.05}
        # Match weather to the session time of this lap via the Time column (timedelta from session start)
        lap_rows = session.laps[session.laps['LapNumber'] == lap]
        if not lap_rows.empty and 'Time' in lap_rows.columns and 'Time' in weather.columns:
            lap_time = lap_rows.iloc[0]['Time']
            diffs = (weather['Time'] - lap_time).abs()
            row = weather.iloc[diffs.argmin()]
        else:
            # Proportional fallback - avoids hard clamp to last row
            fraction = min(lap / max(session.laps['LapNumber'].max(), 1), 1.0)
            row = weather.iloc[int(fraction * (len(weather) - 1))]
        return {
            'track_temp_c': round(float(row.get('TrackTemp', 35)), 1),
            'air_temp_c': round(float(row.get('AirTemp', 28)), 1),
            'rain_probability': round(float(row.get('Rainfall', 0)), 2)
        }
    except Exception as e:
        return {'track_temp_c': 35, 'air_temp_c': 28, 'rain_probability': 0.05, 'error': str(e)}

def get_undercut_window(driver: str, rival: str, lap: int) -> dict:
    """Calculate if an undercut is possible against a rival.
    Call when a rival is within 3 seconds and on comparable or older tyres."""
    try:
        gap_data = get_gap_to_rival(driver, rival, lap)
        gap = gap_data.get('gap_seconds', 999)
        rival_data = get_tyre_data(rival, lap)
        rival_age = rival_data.get('tyre_age_laps', 0)
        rival_compound = rival_data.get('compound', 'MEDIUM')
        # Use compound-specific deg rate from the tyre model instead of a flat guess
        model = get_tyre_model(rival_compound)
        deg_rate = model.get('deg_per_lap_sec', 0.05)
        undercut_possible = gap < 25 and rival_age > 10
        estimated_gain = round(max(0, (rival_age - 10) * deg_rate), 2)
        laps_until_too_late = max(1, int((25 - gap) / 0.4)) if gap < 25 else 0
        return {
            'undercut_possible': undercut_possible,
            'estimated_gain_sec': estimated_gain,
            'laps_until_too_late': laps_until_too_late,
            'current_gap': gap,
            'rival_compound': rival_compound,
            'deg_rate_used': deg_rate
        }
    except Exception as e:
        return {'undercut_possible': False, 'error': str(e)}

def get_tyre_model(compound: str) -> dict:
    """Get the predicted degradation curve for a tyre compound.
    Built from practice data. Returns laps to cliff and time loss per lap.
    Call this to make data-backed compound recommendations."""
    if not os.path.exists(TYRE_MODEL_FILE):
        from config import CIRCUIT_BASELINES, RACE
        baseline = CIRCUIT_BASELINES.get(RACE, {'SOFT': 18, 'MEDIUM': 30, 'HARD': 42})
        cliff = baseline.get(compound, 25)
        return {
            'compound': compound,
            'cliff_lap': cliff,
            'status': 'historical baseline only - run pre_race_pipeline.py for FP2 model'
        }
    with open(TYRE_MODEL_FILE) as f:
        model = json.load(f)
    return model.get(compound, {'error': f'No model data for {compound}'})

def get_safety_car_status(lap: int) -> dict:
    """Return whether a Safety Car or VSC is active at the given lap.
    A SC/VSC period is a free pit window - always flag it."""
    try:
        rc = session.race_control_messages
        if rc is None or rc.empty:
            return {'status': 'CLEAR', 'active': False}
        lap_rows = session.laps[session.laps['LapNumber'] == lap]
        if lap_rows.empty:
            return {'status': 'CLEAR', 'active': False}
        lap_time = lap_rows.iloc[0]['Time']
        past = rc[rc.index <= lap_time]
        if past.empty:
            return {'status': 'CLEAR', 'active': False}
        # Walk backwards to find the most recent SC-related message
        for _, row in past.iloc[::-1].iterrows():
            msg = str(row.get('Message', '')).upper()
            if 'VIRTUAL SAFETY CAR DEPLOYED' in msg:
                return {'status': 'VSC', 'active': True, 'message': row.get('Message', '')}
            if 'SAFETY CAR DEPLOYED' in msg:
                return {'status': 'SC', 'active': True, 'message': row.get('Message', '')}
            if any(x in msg for x in ('SAFETY CAR IN THIS LAP', 'VIRTUAL SAFETY CAR ENDING', 'ALL CLEAR')):
                return {'status': 'CLEAR', 'active': False, 'message': row.get('Message', '')}
        return {'status': 'CLEAR', 'active': False}
    except Exception as e:
        return {'status': 'CLEAR', 'active': False, 'error': str(e)}

def get_recent_pit_stops(lap: int, window: int = 2) -> dict:
    """Return drivers who made a pit stop in the last `window` laps.
    Use to detect if a rival has already pitted and is now on fresh rubber."""
    try:
        recent = session.laps[
            (session.laps['LapNumber'] >= lap - window) &
            (session.laps['LapNumber'] <= lap) &
            (session.laps['PitInTime'].notna())
        ]
        pitted = recent['Driver'].unique().tolist()
        return {'drivers_who_pitted': pitted, 'window_laps': window, 'lap': lap}
    except Exception as e:
        return {'drivers_who_pitted': [], 'error': str(e)}

def get_driver_position(driver: str, lap: int) -> dict:
    """Return the current race position and gap to leader for a driver."""
    try:
        recent = session.laps[session.laps['LapNumber'] <= lap]
        latest = recent.sort_values('LapNumber').groupby('Driver').last().reset_index()
        latest = latest.dropna(subset=['Position']).sort_values('Position')
        row = latest[latest['Driver'] == driver]
        if row.empty:
            return {'driver': driver, 'position': None, 'error': 'no data'}
        pos = int(row.iloc[0]['Position'])
        leader_time = latest.iloc[0]['Time'].total_seconds() if 'Time' in latest.columns else None
        driver_time = row.iloc[0]['Time'].total_seconds() if 'Time' in latest.columns else None
        gap_to_leader = round(driver_time - leader_time, 2) if leader_time and driver_time else None
        return {
            'driver': driver,
            'position': pos,
            'gap_to_leader_sec': gap_to_leader,
            'total_drivers': len(latest)
        }
    except Exception as e:
        return {'driver': driver, 'position': None, 'error': str(e)}

def get_race_order(driver: str, lap: int, n: int = 3) -> list:
    """Return the n drivers immediately ahead of and behind driver in the live race order.
    Uses the latest completed lap data per driver so it stays accurate after pit stops,
    retirements, and safety-car shuffles."""
    try:
        recent = session.laps[session.laps['LapNumber'] <= lap].copy()
        if recent.empty:
            return []
        # One row per driver: their most recently completed lap
        latest = recent.sort_values('LapNumber').groupby('Driver').last().reset_index()
        latest = latest.dropna(subset=['Position'])
        latest = latest.sort_values('Position')
        order = latest['Driver'].tolist()
        if driver not in order:
            return []
        idx = order.index(driver)
        ahead = order[max(0, idx - n):idx]
        behind = order[idx + 1:idx + 1 + n]
        return ahead + behind
    except Exception:
        return []

if __name__ == '__main__':
    print(get_tyre_data('VER', 20))
    print(get_weather(20))
    print(get_tyre_model('SOFT'))
    print(get_race_order('VER', 20))

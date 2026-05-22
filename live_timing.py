import fastf1
import time
from config import YEAR, RACE, REPLAY_MODE

class F1LiveTiming:
    def __init__(self, year: int = None, race: str = None, replay: bool = None):
        self.year = year or YEAR
        self.race = race or RACE
        self.replay = replay if replay is not None else REPLAY_MODE
        self._session = None

        if self.replay:
            print(f'[LiveTiming] Replay mode: {self.year} {self.race} GP')
            fastf1.Cache.enable_cache('f1_cache')
            self._session = fastf1.get_session(self.year, self.race, 'R')
            self._session.load()
            print(f'[LiveTiming] Ready. {len(self._session.laps)} race laps loaded.')
        else:
            print('[LiveTiming] LIVE MODE — connecting to F1 timing stream...')

    def get_driver_state(self, driver: str, lap: int) -> dict:
        if self.replay and self._session:
            try:
                laps = self._session.laps.pick_drivers(driver)
                data = laps[laps['LapNumber'] <= lap]
                if data.empty:
                    return {'error': f'No data for {driver} lap {lap}'}
                row = data.iloc[-1]
                return {
                    'driver': driver,
                    'lap': int(row['LapNumber']),
                    'compound': str(row['Compound']),
                    'tyre_age': int(row['TyreLife']),
                    'lap_time_sec': round(row['LapTime'].total_seconds(), 2),
                    'source': 'replay'
                }
            except Exception as e:
                return {'error': str(e)}
        return {'error': 'Live mode not yet implemented'}

    def stream_race(self, drivers: list, start_lap: int = 1,
                    end_lap: int = 57, callback=None, delay: float = 0.5):
        print(f'[LiveTiming] Streaming laps {start_lap}–{end_lap}')
        for lap in range(start_lap, end_lap + 1):
            states = [self.get_driver_state(d, lap) for d in drivers]
            if callback:
                callback(lap, states)
            else:
                s = states[0]
                print(f'Lap {lap}: {s.get("compound","?")} age {s.get("tyre_age","?")}')
            time.sleep(delay)

if __name__ == '__main__':
    timing = F1LiveTiming()
    print(timing.get_driver_state('VER', 20))
    timing.stream_race(['VER', 'NOR'], start_lap=18, end_lap=22)

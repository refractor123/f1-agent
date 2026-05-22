# ============================================
# RED BULL RACE STRATEGY AGENT — CONFIG FILE
# Change ONLY this file when switching circuits
# ============================================

YEAR = 2026
RACE = 'Miami'
DRIVER = 'VER'
RIVALS = ['NOR', 'LEC', 'HAM', 'PIA', 'RUS']
TOTAL_LAPS = 57
REPLAY_MODE = True  # set False on actual race day
ANALYSE_EVERY = 3   # run agent every N laps

CIRCUIT_BASELINES = {
    'Bahrain':     {'SOFT': 16, 'MEDIUM': 28, 'HARD': 40},
    'Miami':       {'SOFT': 18, 'MEDIUM': 32, 'HARD': 45},
    'Monaco':      {'SOFT': 25, 'MEDIUM': 40, 'HARD': 55},
    'Monza':       {'SOFT': 20, 'MEDIUM': 35, 'HARD': 48},
    'Silverstone': {'SOFT': 18, 'MEDIUM': 32, 'HARD': 44},
    'Spa':         {'SOFT': 18, 'MEDIUM': 30, 'HARD': 42},
    'Suzuka':      {'SOFT': 16, 'MEDIUM': 28, 'HARD': 40},
    'Abu Dhabi':   {'SOFT': 18, 'MEDIUM': 30, 'HARD': 42},
    'Imola':       {'SOFT': 17, 'MEDIUM': 30, 'HARD': 43},
    'Barcelona':   {'SOFT': 16, 'MEDIUM': 28, 'HARD': 40},
    'Canada':      {'SOFT': 20, 'MEDIUM': 35, 'HARD': 48},
    'Zandvoort':   {'SOFT': 16, 'MEDIUM': 28, 'HARD': 40},
    'Singapore':   {'SOFT': 22, 'MEDIUM': 38, 'HARD': 52},
    'Austin':      {'SOFT': 18, 'MEDIUM': 30, 'HARD': 42},
    'Mexico City': {'SOFT': 22, 'MEDIUM': 36, 'HARD': 50},
    'Sao Paulo':   {'SOFT': 18, 'MEDIUM': 30, 'HARD': 42},
    'Las Vegas':   {'SOFT': 20, 'MEDIUM': 34, 'HARD': 46},
    'Lusail':      {'SOFT': 16, 'MEDIUM': 28, 'HARD': 40},
    'Jeddah':      {'SOFT': 18, 'MEDIUM': 30, 'HARD': 42},
}

SPRINT_CIRCUITS = {
    2024: ['China', 'Miami', 'Austria', 'United States', 'Brazil', 'Qatar'],
    2025: ['China', 'Bahrain', 'Miami', 'Belgium', 'United States', 'Brazil'],
    2026: ['Bahrain', 'Miami', 'Belgium', 'United States', 'Brazil', 'Qatar'],
}

def has_sprint() -> bool:
    circuits = SPRINT_CIRCUITS.get(YEAR, [])
    return any(RACE.lower() in c.lower() for c in circuits)

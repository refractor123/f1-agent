import chromadb
import json, os

chroma_client = chromadb.PersistentClient(path='./f1_memory')
strategy_db = chroma_client.get_or_create_collection(name='redbull_weekend')

historical = [
    '2023 Bahrain: VER Medium lap 18, NOR 2.8s behind Soft, pitted. Outcome: held P1.',
    '2022 Hungary: VER Soft lap 15, LEC 1.9s behind Medium, pitted. Outcome: undercut worked, P+2.',
    '2023 Monaco: VER Medium lap 22, HAM 8s behind, stayed out. Outcome: correct - track position wins.',
    '2022 Monza: VER Soft lap 16, rain 40%, pitted for Inters. Outcome: wrong call, lost 4 positions.',
    '2023 Silverstone: VER Hard lap 38, HAM 3.1s behind Medium, pitted fresh Hard. Outcome: won by 3.7s.',
    '2025 Miami: NOR on Medium lap 28, PIA behind on Soft, stayed out. Outcome: lost position to undercut.',
]
try:
    strategy_db.add(documents=historical, ids=[f'h{i}' for i in range(len(historical))])
except Exception:
    pass

def load_prerace_context():
    loaded = []
    if os.path.exists('tyre_model.json'):
        with open('tyre_model.json') as f:
            model = json.load(f)
        for compound, data in model.items():
            doc = (f"Tyre model: {compound} cliff lap {data.get('cliff_lap','?')}, "
                   f"deg {data.get('deg_per_lap_sec','?')}s/lap, "
                   f"source: {data.get('source','unknown')}")
            try:
                strategy_db.add(documents=[doc], ids=[f'model_{compound}'])
            except Exception:
                strategy_db.update(documents=[doc], ids=[f'model_{compound}'])
            loaded.append(compound)
        print(f'Tyre model loaded into memory: {loaded}')

    if os.path.exists('qualifying_context.json'):
        with open('qualifying_context.json') as f:
            ctx = json.load(f)
        ver = next((d for d in ctx.get('grid', []) if d['driver'] == 'VER'), None)
        if ver:
            doc = (f"Qualifying: VER starts P{ver['grid_position']} "
                   f"on {ver['race_start_compound']}, "
                   f"strategy mode {ctx.get('ver_strategy_mode','BALANCED')}")
            try:
                strategy_db.add(documents=[doc], ids=['qualifying_ver'])
            except Exception:
                strategy_db.update(documents=[doc], ids=['qualifying_ver'])
            print(f'Qualifying context loaded: {doc}')

load_prerace_context()
print(f'Memory bank ready: {strategy_db.count()} entries')

def get_relevant_history(situation: str) -> str:
    results = strategy_db.query(query_texts=[situation], n_results=3)
    docs = results['documents'][0]
    if not docs:
        return 'No relevant history found.'
    return 'Relevant weekend context and past decisions:\n' + '\n'.join([f'- {d}' for d in docs])

def save_decision(lap: int, driver: str, decision: str,
                  outcome: str = 'unknown', actual_rb_decision: str = 'unknown'):
    doc = f'Lap {lap}: {driver} - Agent: {decision[:80]} - RedBull: {actual_rb_decision}'
    try:
        strategy_db.add(documents=[doc], ids=[f'{driver}_lap{lap}'])
    except Exception:
        strategy_db.update(documents=[doc], ids=[f'{driver}_lap{lap}'])
    print(f'Saved: {doc}')

if __name__ == '__main__':
    print(get_relevant_history('VER Medium lap 24 rival behind on Soft'))

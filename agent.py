from dotenv import load_dotenv
import anthropic, re, json
from tools import (get_tyre_data, get_gap_to_rival, get_weather, get_undercut_window,
                   get_tyre_model, get_safety_car_status, get_recent_pit_stops, get_driver_position)
from schemas import tools as tool_schemas
from prompt import SYSTEM_PROMPT
from memory import get_relevant_history, save_decision
from config import DRIVER, RIVALS

load_dotenv()
client = anthropic.Anthropic()

# Build the tyre model once at startup and embed it in a second cached system block.
# This pays for the ~200 token tyre model on the very first API call, then every
# subsequent call in the race gets a cache hit - effectively free for the whole race.
_tyre_model_str = json.dumps({c: get_tyre_model(c) for c in ['SOFT', 'MEDIUM', 'HARD']},
                              separators=(',', ':'))
_SYSTEM_BLOCKS = [
    {'type': 'text', 'text': SYSTEM_PROMPT,           'cache_control': {'type': 'ephemeral'}},
    {'type': 'text', 'text': f'Tyre model for this race:\n{_tyre_model_str}',
                                                        'cache_control': {'type': 'ephemeral'}},
]

def call_tool(name: str, inputs: dict) -> dict:
    dispatch = {
        'get_tyre_data':         get_tyre_data,
        'get_gap_to_rival':      get_gap_to_rival,
        'get_weather':           get_weather,
        'get_undercut_window':   get_undercut_window,
        'get_tyre_model':        get_tyre_model,
        'get_safety_car_status': get_safety_car_status,
        'get_recent_pit_stops':  get_recent_pit_stops,
    }
    fn = dispatch.get(name)
    return fn(**inputs) if fn else {'error': f'Unknown tool: {name}'}

def run_strategy_agent(driver: str, lap: int, rivals: list = [],
                       extra_context: str = '', laps_remaining: int = 0,
                       analysis_trigger: str = 'scheduled') -> str:
    situation = f'{driver} lap {lap} {" ".join(rivals)}'
    history   = get_relevant_history(situation)

    # Only cheap, lap-specific context in the user message - tyre model is in the cached system block
    sc_status    = get_safety_car_status(lap)
    recent_pits  = get_recent_pit_stops(lap, window=2)
    ver_position = get_driver_position(driver, lap)

    msg  = f'LAP {lap} | {laps_remaining} laps remaining | Trigger: {analysis_trigger}\n'
    msg += f'VER: P{ver_position.get("position", "?")} of {ver_position.get("total_drivers", 20)}'
    gap_leader = ver_position.get('gap_to_leader_sec')
    if gap_leader is not None:
        msg += f' | {gap_leader}s off leader'
    msg += f'\nRivals near VER in race order: {rivals}\n'
    msg += f'SC/VSC: {sc_status.get("status", "CLEAR")} | '
    msg += f'Recent pits: {recent_pits.get("drivers_who_pitted", [])}\n\n'
    msg += f'Weekend context:\n{history}\n\n'
    if extra_context:
        msg += f'Rival intel: {extra_context}\n\n'
    msg += 'What is your strategy recommendation?'

    messages = [{'role': 'user', 'content': msg}]
    print(f'\n[Agent] Lap {lap} - analysing {driver}...')
    tool_call_count = 0

    for i in range(10):
        resp = client.messages.create(
            model='claude-sonnet-4-6',
            max_tokens=2000,
            system=_SYSTEM_BLOCKS,
            tools=tool_schemas,
            messages=messages
        )

        if resp.stop_reason == 'end_turn':
            text = next((b.text for b in resp.content if hasattr(b, 'text')), '')
            print(f'[Agent] Done - {tool_call_count} tool calls, {i+1} iterations')
            return text

        if resp.stop_reason == 'tool_use':
            results = []
            for block in resp.content:
                if block.type == 'tool_use':
                    tool_call_count += 1
                    print(f'  [Tool {tool_call_count}] {block.name}({block.input})')
                    result = call_tool(block.name, block.input)
                    print(f'  [Tool {tool_call_count}] → {result}')
                    results.append({
                        'type': 'tool_result',
                        'tool_use_id': block.id,
                        'content': str(result)
                    })
            messages.append({'role': 'assistant', 'content': resp.content})
            messages.append({'role': 'user', 'content': results})

            if tool_call_count >= 8:
                messages.append({
                    'role': 'user',
                    'content': 'You have used 8 tool calls. STOP calling tools now. Write your final Step 0-7 recommendation immediately.'
                })

    return 'Agent timeout - insufficient data for recommendation'

def human_gate(recommendation: str) -> str:
    # Accept "CONFIDENCE: 87%", "Confidence: 87", "confidence:87%" - all valid outputs
    match = re.search(r'CONFIDENCE[:\s]+(\d+)\s*%?', recommendation, re.IGNORECASE)
    if match:
        confidence = int(match.group(1))
    else:
        confidence = 50
        print('[Gate] WARNING: Could not parse confidence from recommendation - defaulting to 50%')
    print(f'\n[Gate] Confidence: {confidence}%')
    if confidence < 60:
        print('[Gate] LOW CONFIDENCE - human approval needed')
        return input('APPROVE or REJECT: ')
    print('[Gate] AUTO APPROVED')
    return 'AUTO_APPROVED'

if __name__ == '__main__':
    result = run_strategy_agent(DRIVER, 24, rivals=RIVALS)
    print('\n=== RECOMMENDATION ===')
    print(result)
    gate = human_gate(result)
    print(f'Gate result: {gate}')
    save_decision(24, DRIVER, result[:100], actual_rb_decision='STAY OUT')

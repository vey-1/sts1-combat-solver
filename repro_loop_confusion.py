"""Replay the F24 Snecko turn (Loop 2 + Confusion) and compare with the game.

Run from a built sts1-combat-solver checkout:
    python repro_loop_confusion.py loop-confusion-f24.json --repo <checkout>

Imports the game frame at turn-2 start, executes the seven recorded commands,
then compares the simulator with the game frame at turn-3 start. It also prints
the eight cardRandomRng rolls the turn consumed (game counter 15 -> 23) so the
order of the five Confusion cost rolls can be read directly.
"""
import argparse
import json
import sys
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('data')
parser.add_argument('--repo', default='.')
args = parser.parse_args()
repo = Path(args.repo).resolve()
sys.path.insert(0, str(repo / 'tools'))
import replay_defect_capture as rdc  # noqa: E402

data = json.loads(Path(args.data).read_text(encoding='utf-8'))
backend = rdc.load_backend(repo / 'candidates/sts-ironclad-agent/runtime')
comp = backend.Advisor().search.comparator
from sim_patch.parity.adapter import ActionMapper  # noqa: E402

start = backend.view_from_state(data['start_frame'])
end = backend.view_from_state(data['end_frame'])
battle = comp.import_battle(start, require_search_state=True)
print('start frame differences:', comp.compare_battle(start, battle)['differences'])
mapper = ActionMapper(comp, battle, start)
rng_before_end = None
for command in data['commands']:
    if command == 'end':
        rng_before_end = dict(comp.simulator_state(battle)['rng']['card_random'])
    mapper.action(command, start, battle).execute(battle)
    print(f"{command:9s} sim cardRandomRng counter {comp.simulator_state(battle)['rng']['card_random']['counter']}")
print('game cardRandomRng counter at turn-3 start:',
      end['game']['combat_state']['rngs']['card_random']['counter'])

mask = (1 << 64) - 1
s0, s1 = rng_before_end['seed0'], rng_before_end['seed1']


def next_long():
    global s0, s1
    a, b = s0, s1
    s0 = b
    a ^= (a << 23) & mask
    s1 = a ^ b ^ (a >> 17) ^ (b >> 26)
    return (s1 + b) & mask


def random3():
    # com.megacrit.cardcrawl.random.Random.random(3) -> RandomXS128.nextInt(4)
    while True:
        bits = next_long() >> 1
        value = bits % 4
        if bits - value + 3 < (1 << 63):
            return value


print('the 8 rolls after the last play, as random(3):', [random3() for _ in range(8)])
print('game hand costs:', [card['cost'] for card in end['game']['combat_state']['hand']])
print('sim  hand costs:', [card['cost'] for card in comp.simulator_state(battle)['piles']['hand']])
diffs = comp.compare_battle(end, battle)['differences']
print('turn-3 start differences:')
for diff in diffs:
    print('  ', diff)
sys.exit(1 if diffs else 0)

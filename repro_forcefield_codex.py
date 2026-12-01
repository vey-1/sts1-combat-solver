"""Replay the F35 Darkling turn 1 (Biased Cognition, then Nilry's Codex -> Force Field).

Run from a built sts1-combat-solver checkout:
    python repro_forcefield_codex.py forcefield-codex-f35.json --repo <checkout>

Imports the game frame at the turn-1 solve request, executes the seven recorded
commands (the last is the Codex choice), then compares the simulator with the
game frame at turn-2 start. Prints every Force Field in both states.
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
S = comp.sts
for command in data['commands']:
    if command.startswith('choose'):
        # The report has no frame of the Codex screen. The panel sent the simulator's
        # own selection index, so do the same; the Force Field lines below show which
        # card the simulator shuffled in (the game frame shows Force Field).
        print('sim input_state before choose:', battle.input_state)
        S.SearchAction(S.SearchActionType.SINGLE_CARD_SELECT, int(command.split()[1])).execute(battle)
    else:
        mapper.action(command, start, battle).execute(battle)
    print('executed', command)


def force_fields(piles):
    return [(name, i, card.get('cost'), card.get('base_cost'))
            for name, cards in piles.items() if isinstance(cards, list)
            for i, card in enumerate(cards) if card.get('id') in ('Force Field', 'FORCE_FIELD')]


game_cs = end['game']['combat_state']
game_piles = {name: game_cs.get(name) or [] for name in ('hand', 'draw_pile', 'discard_pile', 'exhaust_pile')}
print('game Force Field (pile, index, cost, base_cost):', force_fields(game_piles))
print('sim  Force Field (pile, index, cost, base_cost):', force_fields(comp.simulator_state(battle)['piles']))
diffs = comp.compare_battle(end, battle)['differences']
print('turn-2 start differences:')
for diff in diffs:
    print('  ', diff)
sys.exit(1 if diffs else 0)

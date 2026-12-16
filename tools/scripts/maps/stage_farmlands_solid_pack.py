"""Prepare both replacement Farmlands maps and their catalogue entries for review."""

import argparse
import copy
import json
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
CONTENT = ROOT / 'content'
MAPS = CONTENT / 'maps/ember'


def read(path):
    return json.loads(path.read_bytes())


def write_new(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)


def stage_maps(stage):
    report = read(stage / 'pack-audit.json')
    catalogue = read(CONTENT / 'data/editor-catalog.json')
    rulebook = read(CONTENT / 'data/battle-rules.json')
    editor = catalogue['editor']
    replacement = {}
    entries = {}
    for old, row in report.items():
        if row['state'] in ('existing opaque model', 'existing engine geometry'):
            continue
        if row['state'] != 'solid replacement':
            raise ValueError(f'{old} still needs a solid replacement')
        if not (stage / row['file']).is_file():
            raise FileNotFoundError(row['file'])
        new = f"ember-farmfields-{Path(row['file']).stem.removesuffix('-v01')}"
        if old == 'ember-polyhaven-tree-small-02':
            new = 'ember-farmfields-tree-broadleaf-solid'
        replacement[old] = new
        if new in entries:
            if old == 'ember-farmfields-scarecrow-grim':
                entries.pop(new)
            else:
                continue
        decoration = copy.deepcopy(catalogue['decorations'][old])
        if old in ('floor-connector', 'dungeon-exit'):
            decoration['name'] = 'Marco de passagem 3D' if old == 'floor-connector' else 'Marco de saída 3D'
        definition = copy.deepcopy(editor['decorationInfo'][old])
        definition['thumb'] = ''
        decoration['model3d'] = 'prop'
        decoration['model'] = {'model': new, 'file': '/game/ember/farmfields/' + row['file'],
                               'height': decoration['size']['h']}
        old_rule = rulebook['decorations'].get(old)
        blocks = old in rulebook['decorSets']['barricadeLike']
        entries[new] = {'decoration': decoration, 'editorInfo': definition, 'blocksInBattle': blocks,
                        'rule': copy.deepcopy(old_rule) if old_rule else None}
        if old == 'ember-farmfields-scarecrow':
            decoration['name'] = 'Espantalho soturno 3D'

    proposals = {}
    for base in ('farmlands-north002.json', 'farmlands006.json'):
        old = read(MAPS / base)
        draft = old['draft']
        for d in draft['decorations']:
            d['id'] = replacement.get(d['id'], d['id'])
        for d in draft['decorations']:
            if d['id'] not in entries and report[d['id']]['state'] not in (
                    'existing opaque model', 'existing engine geometry'):
                raise ValueError(f"Flat decoration in proposed draft: {d['id']}")
        serial = max(int(path.stem[-3:]) for path in MAPS.glob(draft['id'] + '[0-9][0-9][0-9].json')) + 1
        filename = f"{draft['id']}{serial:03}.json"
        proposals[filename] = {'serial': serial, 'savedAt': int(time.time() * 1000), 'draft': draft}

    destinations = [stage / filename for filename in (*proposals, 'solid-catalogue-proposal.json')]
    if any(path.exists() for path in destinations):
        raise FileExistsError('The stage already has a map or catalogue proposal')
    for filename, value in proposals.items():
        write_new(stage / filename, value)
        print(filename)
    write_new(stage / 'solid-catalogue-proposal.json', {
        'replaces': replacement,
        'entries': entries,
        'maps': list(proposals),
    })


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', type=Path)
    stage_maps(parser.parse_args().stage)

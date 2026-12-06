"""Map exported rendering code and UI declarations to text resampling routes.

Run inspect_text_sampling.ps1 with -ExportDirectory first, then:
  python research/tools/audit_text_resampling.py --audit research/.cache/resampling-audit/original.json \
    --sources research/.cache/resampling-audit/original --ui-dir GAME/ZS_vanilla/ui \
    --output research/.cache/resampling-audit/review
Uses the standard library. Does not launch a game, modify game data or infer
dynamic UI reachability from direct bytecode calls alone.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re

TOKEN = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\b[A-Za-z_]\w*\b|[{}]|[^\s]')
CONSTRUCTOR = re.compile(r'function\s+(\w+)\s*\([^)]*\)\s*(?::\s*(\w+)\s*\([^)]*\)\s*)?constructor\s*\{')


def tokens(source: str):
    return [m for m in TOKEN.finditer(source) if not m.group().startswith(('//', '/*'))]


def block_end(source: str, start: int) -> int:
    depth = 0
    for token in tokens(source[start:]):
        if token.group() == '{': depth += 1
        if token.group() == '}':
            depth -= 1
            if depth == 0: return start + token.end()
    raise ValueError('Unclosed constructor body')


def declarations(source: str):
    words = tokens(source)
    opens = {words[i + 2].start(): (words[i + 1].group(), words[i].start())
             for i in range(len(words) - 2)
             if words[i].group() == 'build' and re.fullmatch(r'\w+', words[i + 1].group())
             and words[i + 2].group() == '{'}
    stack, nodes = [], []
    for token in words:
        if token.group() == '{':
            node = None
            if token.start() in opens:
                kind, start = opens[token.start()]
                node = len(nodes)
                nodes.append({'type': kind, 'line': source.count('\n', 0, start) + 1,
                              'start': start, 'end': None, 'identifiers': [], 'attributes': {},
                              'ancestors': [i for i in stack if i is not None]})
            stack.append(node)
        elif token.group() == '}':
            if not stack: raise ValueError('Unexpected closing brace')
            node = stack.pop()
            if node is not None: nodes[node]['end'] = token.end()
    if stack: raise ValueError('Unclosed UI braces')
    for i in range(len(words) - 2):
        if words[i].group() in ('font', 'outlineThickness', 'dropShadow', 'hAlign', 'vAlign') and words[i + 1].group() == '=':
            owners = [node for node in nodes if node['start'] <= words[i].start() < node['end']]
            if owners:
                max(owners, key=lambda node: node['start'])['attributes'][words[i].group()] = words[i + 2].group()
        if words[i].group() == 'identifier' and words[i + 1].group() == '=' and words[i + 2].group().startswith('"'):
            owners = [node for node in nodes if node['start'] <= words[i].start() < node['end']]
            if owners:
                max(owners, key=lambda node: node['start'])['identifiers'].append(json.loads(words[i + 2].group()))
    return nodes


def run(audit: Path, sources: Path, ui_dir: Path, output: Path):
    raw = json.loads(audit.read_text(encoding='utf-8-sig'))
    if raw['decompile_failures']: raise ValueError('Rendering export has unresolved decompile failures')
    output.mkdir(parents=True, exist_ok=True)
    constructors, registrations = {}, defaultdict(set)
    graph_text = set(raw['direct_text_reachable_roots'])
    for path in sorted(sources.glob('*.gml')):
        source = path.read_text(encoding='utf-8-sig')
        for kind, constructor in re.findall(r'uiAddBoxType\s*\(\s*"([^"]+)"\s*,\s*(\w+)', source):
            registrations[kind].add(constructor)
        for match in CONSTRUCTOR.finditer(source):
            start = match.end() - 1
            body = source[start:block_end(source, start)]
            constructors[match[1]] = {'root': path.stem, 'base': match[2],
                'line': source.count('\n', 0, match.start()) + 1,
                'surface': 'surface_set_target(' in body,
                'text': bool(re.search(r'\b(?:draw_text(?:_\w+)?|scr_draw_text_outlined\w*)\s*\(', body)),
                'direct_text_reachable': path.stem in graph_text}

    def chain(name):
        result, seen = [], set()
        while name and name not in seen:
            seen.add(name)
            info = constructors.get(name)
            if info is None: break
            result.append((name, info))
            name = info['base']
        return result

    types = {}
    for kind, names in registrations.items():
        inherited = [(name, chain(name)) for name in sorted(names)]
        surface = sorted({name for _, links in inherited for name, info in links if info['surface']})
        text = any(info['text'] or info['direct_text_reachable'] for _, links in inherited for _, info in links)
        types[kind] = {'constructors': sorted(names), 'text_capable': text, 'surface_constructors': surface,
            'inheritance': {name: [base for base, _ in links] for name, links in inherited}}

    sites, surfaces, files, unknown = [], [], [], Counter()
    ui_nodes, ui_sources, identifiers, file_calls, scripted_draws = {}, {}, defaultdict(list), [], []
    for path in sorted(ui_dir.glob('*.ui')):
        source = path.read_text(encoding='utf-8-sig')
        files.append({'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        nodes = declarations(source)
        ui_nodes[path.name], ui_sources[path.name] = nodes, source
        for node in nodes:
            for name in node['identifiers']:
                chain_types = [nodes[i]['type'] for i in node['ancestors']] + [node['type']]
                identifiers[name].append({'file': path.name, 'line': node['line'],
                    'surface_chain': [kind for kind in chain_types if types.get(kind, {}).get('surface_constructors')]})
            info = types.get(node['type'])
            if info is None:
                unknown[node['type']] += 1
                continue
            if info['surface_constructors']:
                surfaces.append({'file': path.name, 'line': node['line'], 'type': node['type'],
                    'constructors': info['surface_constructors']})
            if not info['text_capable']: continue
            ancestors = [nodes[i] for i in node['ancestors']]
            route = [a for a in ancestors if types.get(a['type'], {}).get('surface_constructors')]
            sites.append({'file': path.name, 'line': node['line'], 'type': node['type'],
                'declared_surface_depth': len(route),
                'surface_chain': ' > '.join(a['type'] + ':' + str(a['line']) for a in route),
                'constructor': ','.join(info['constructors']),
                'declared_font': node['attributes'].get('font', ''),
                'declared_outline': node['attributes'].get('outlineThickness', ''),
                'declared_shadow': node['attributes'].get('dropShadow', '')})

    # Capture literal cross-file composition and the unresolved variable targets.
    api_names = {'UiReplace', 'FileExecute', 'Tooltip', 'OnionLayerAddTop', 'UiOpen'}
    for filename, source in ui_sources.items():
        words = tokens(source)
        for i in range(len(words) - 1):
            api = words[i].group()
            if words[i + 1].group() != '(': continue
            if re.fullmatch(r'(?:DrawText(?:Ext)?|draw_text(?:_\w+)?|DrawSurface\w*|draw_surface\w*)', api):
                scripted_draws.append({'file': filename, 'line': source.count('\n', 0, words[i].start()) + 1, 'api': api})
            if api not in api_names: continue
            depth, end = 0, i + 1
            for end in range(i + 1, len(words)):
                if words[end].group() == '(': depth += 1
                if words[end].group() == ')':
                    depth -= 1
                    if depth == 0: break
            literals = [json.loads(word.group()) for word in words[i + 2:end] if word.group().startswith('"')]
            paths = [value.split('/')[-1] for value in literals if value.startswith('ZS_vanilla/ui/') and value.endswith('.ui')]
            target = literals[0] if api == 'UiReplace' and literals else None
            owners = [node for node in ui_nodes[filename] if node['start'] <= words[i].start() < node['end']]
            scope = max(owners, key=lambda node: node['start']) if owners else None
            lexical_types = [] if scope is None else [ui_nodes[filename][n]['type'] for n in scope['ancestors']] + [scope['type']]
            file_calls.append({'file': filename, 'line': source.count('\n', 0, words[i].start()) + 1,
                'api': api, 'literal_files': paths, 'target_identifier': target,
                'candidate_target_declarations': identifiers.get(target, []) if target else [],
                'lexical_surface_chain': [kind for kind in lexical_types if types.get(kind, {}).get('surface_constructors')],
                'resolved_file': bool(paths), 'limits': 'literal target matches are candidates, not runtime object identity'})

    # Every native surface producer/consumer, including non-text exclusions.
    surface_roots = []
    for row in raw['render_routes']:
        calls = [call for call in row['calls'] if call.startswith(('draw_surface', 'surface_set_target',
            'surface_get_texture', 'application_surface_', 'sprite_create_from_surface', 'sprite_add_from_surface'))]
        if calls:
            surface_roots.append({'root': row['root'], 'calls': calls,
                'direct_text_reachable': row['root'] in graph_text,
                'dynamic_calls': row['dynamic_call_count']})

    summary = {'input_sha256': raw['input_sha256'], 'scanned_roots': raw['root_count'],
        'reviewed_render_roots': len(raw['render_routes']), 'decompile_failures': raw['decompile_failures'],
        'registered_types': len(types), 'duplicate_registrations': {k: sorted(v) for k, v in registrations.items() if len(v) > 1},
        'ui_files': len(files), 'text_capable_declarations': len(sites),
        'text_by_declared_surface_depth': dict(Counter(site['declared_surface_depth'] for site in sites)),
        'unknown_ui_types': dict(unknown), 'surface_declarations': surfaces,
        'file_calls_by_api': dict(Counter(call['api'] for call in file_calls)),
        'variable_file_calls': sum(not call['resolved_file'] for call in file_calls),
        'scripted_draw_calls_in_ui': scripted_draws,
        'surface_roots': surface_roots,
        'limits': ['Static native calls and lexical UI declarations, not runtime visibility or sampler-state measurements.',
            'Direct-call text reachability omits dynamic callbacks. UI ancestry is examined separately.',
            'Declarations inserted from separate UI files do not reveal their caller surface ancestry.',
            'Surface passes alone do not prove softening: filtering, coordinate phase and scale matter.']}
    for name, value in (('summary.json', summary), ('ui-types.json', types), ('ui-files.json', files), ('ui-file-calls.json', file_calls)):
        (output / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    with (output / 'ui-text-sites.tsv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(sites[0]), delimiter='\t', lineterminator='\n')
        writer.writeheader(); writer.writerows(sites)
    print(json.dumps({k: v for k, v in summary.items() if k not in ('surface_roots', 'surface_declarations')}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('audit', 'sources', 'ui-dir', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.audit, args.sources, args.ui_dir, args.output)

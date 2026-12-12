"""Graphe d'imports de TOUTES les classes d'une version, reconstruit depuis le dépôt Git au tag de la version.

Même convention que prepare_multi.py (qui lit les sources de l'archive PROMISE) : arête (i, j) si le fichier de la
classe i contient `import j;` explicite et non statique, et si i et j sont toutes deux des classes PROMISE de la
même version. Les imports avec joker (`import p.*;`) et les références dans le même paquet sans import ne sont pas
vus : c'est un graphe partiel, comme celui des fenêtres. Les sources lues sont celles du tag : aucune donnée future.

Usage : python classic_ml/import_graph.py --repo /chemin/ant.git --project ant  ->  data_csv/graph/<projet>.csv
        (colonnes : version, source, target)
"""
import argparse, re, subprocess
from pathlib import Path

import pandas as pd

from process_metrics import KIT, TAGS, git, key_of

IMP = re.compile(r'^\s*import\s+(?!static\b)([\w.]+)\s*;', re.M)


def blobs(repo, tag):
    """{clé de classe: texte source} pour les fichiers Java principaux au tag."""
    files = [l.split('\t') for l in git(repo, 'ls-tree', '-r', tag).splitlines()]
    want = [(meta.split()[2], path) for meta, path in files if key_of(path)]
    out = {}
    proc = subprocess.run(['git', '-C', str(repo), 'cat-file', '--batch'], input='\n'.join(s for s, _ in want).encode(),
                          capture_output=True, check=True).stdout
    i = 0
    for sha, path in want:
        hdr_end = proc.index(b'\n', i); size = int(proc[i:hdr_end].split()[2]); body = proc[hdr_end + 1: hdr_end + 1 + size]
        out[key_of(path)] = body.decode('utf-8', 'replace'); i = hdr_end + 1 + size + 1
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--repo', required=True); ap.add_argument('--project', default='ant')
    a = ap.parse_args(); rows = []
    for ver, tag in TAGS[a.project].items():
        names = set(pd.read_csv(KIT / 'data_csv' / a.project / f'{a.project}-{ver}.csv')['name'])
        src = blobs(a.repo, tag); n_e = 0
        for k, text in src.items():
            if k not in names:
                continue
            for t in set(IMP.findall(text)):
                if t in names and t != k:
                    rows.append((ver, k, t)); n_e += 1
        print(f'{ver} ({tag}) : {len(src)} fichiers, {len(names & set(src))}/{len(names)} classes avec source, {n_e} arêtes', flush=True)
    out = KIT / 'data_csv' / 'graph' / f'{a.project}.csv'; out.parent.mkdir(exist_ok=True)
    pd.DataFrame(rows, columns=['version', 'source', 'target']).to_csv(out, index=False); print('->', out)


if __name__ == '__main__':
    main()

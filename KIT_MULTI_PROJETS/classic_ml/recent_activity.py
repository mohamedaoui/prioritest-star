"""Tâche D (retour du 17/12/2026) : activité récente avant le tag, par classe et par version.

Mêmes règles que git_features_v2.py : commits atteignables depuis le tag de la version, coupure CUTOFF (Ant 1.7),
commits de masse (>= MASS fichiers Java) exclus, date de sortie = commit « normal » (1 à MAXF fichiers) le plus récent.
Pour chaque classe PROMISE de la version :
  commits_30d, churn_30d   commits qui la touchent et lignes ajoutées + supprimées dans les 30 jours avant la sortie ;
  commits_90d, churn_90d   idem sur 90 jours.
Le label de la version précédente n'est pas calculé ici : il vient directement des fichiers PROMISE (etape6.py).

Sortie : data_csv/recent/<projet>.csv (name, version, commits_30d, churn_30d, commits_90d, churn_90d)
Usage  : python classic_ml/recent_activity.py --repo /chemin/ant.git --project ant
"""
import argparse
from collections import defaultdict
from pathlib import Path

import pandas as pd

from process_metrics import KIT, TAGS, commits_of
from git_features_v2 import CUTOFF, MASS, MAXF

WINDOWS = (30, 90)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--repo', required=True); ap.add_argument('--project', default='ant')
    ap.add_argument('--data', default=str(KIT / 'data_csv')); a = ap.parse_args()
    rows = []
    for ver, tag in TAGS[a.project].items():
        commits = commits_of(a.repo, tag)
        if (a.project, ver) in CUTOFF:
            lim = pd.Timestamp(CUTOFF[(a.project, ver)]).timestamp()
            commits = {h: c for h, c in commits.items() if c['date'] < lim}
        commits = {h: c for h, c in commits.items() if len(c['files']) < MASS}
        tag_ts = max(c['date'] for c in commits.values() if 1 <= len(c['files']) <= MAXF)
        act = {w: defaultdict(lambda: [0, 0]) for w in WINDOWS}
        for c in commits.values():
            age = (tag_ts - c['date']) / 86400
            for w in WINDOWS:
                if 0 <= age <= w:
                    for k, (ad, de) in c['files'].items():
                        x = act[w][k]; x[0] += 1; x[1] += ad + de
        names = pd.read_csv(Path(a.data) / a.project / f'{a.project}-{ver}.csv')['name'].drop_duplicates()
        for n in names:
            r = {'name': n, 'version': ver}
            for w in WINDOWS:
                r[f'commits_{w}d'], r[f'churn_{w}d'] = act[w][n] if n in act[w] else (0, 0)
            rows.append(r)
        n30 = sum(n in act[30] for n in names); n90 = sum(n in act[90] for n in names)
        print(f'{a.project} {ver}: {n30}/{len(names)} classes touchées en 30 j, {n90} en 90 j', flush=True)
    out = Path(a.data) / 'recent' / f'{a.project}.csv'; out.parent.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(out, index=False); print('->', out)


if __name__ == '__main__':
    main()

"""Étape 3b de la fiche (§2) : variables Git par famille, pour chaque classe PROMISE et chaque version.

Convention fixée AVANT l'expérience : pour la version R (tag T_R), seuls les commits atteignables depuis T_R sont
utilisés. Ils sont tous antérieurs à la sortie de R ; le label PROMISE compte les défauts trouvés APRÈS R : aucune
correction postérieure n'entre dans les variables. Fenêtre = commits depuis la version précédente (T_{R-1}..T_R) ;
cumul = tout l'historique jusqu'à T_R. Correspondance classe <-> fichier : celle de process_metrics.py (paquet
org/apache/..., renommages suivis par `git log -M`, fichiers de test exclus). Un fichier = une classe de premier niveau
(les classes internes partagent les statistiques de leur fichier).

Familles :
  ACTIVITE      commits, added, deleted (fenêtre) ; commits_all, age_days, idle_days, change_rate (commits / an)
  DEVELOPPEURS  authors (fenêtre), authors_all, owner_share (part des commits de l'auteur principal), author_entropy
  DEFAUTS       fix_commits (fenêtre), fixes_all, days_since_fix, has_fix (0 si aucune correction connue : la durée
                est alors mise à l'âge du fichier, et l'indicateur distingue « pas de correction » d'un vrai délai)
  COMODIF       cc_partners (fichiers modifiés au moins une fois avec la classe), cc_shared (commits communs, total),
                cc_strong (partenaires avec >= 3 commits communs). Les commits qui touchent plus de MAXF fichiers Java
                (fusions, reformatages, changements de licence) sont ignorés ; seuil fixé a priori, documenté ici.
  matched       1 si la classe est retrouvée dans Git (historique disponible), 0 sinon : les variables valent alors 0.

Une correction (« fix ») est repérée par le message du commit (mêmes mots-clés que process_metrics.py).
Usage : python classic_ml/git_features.py --repo /chemin/ant.git --project ant  ->  data_csv/git/ant.csv
"""
import argparse, math
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import pandas as pd

from process_metrics import KIT, TAGS, commits_of, git

MAXF = 30
FAMILIES = {
    'activite': ['commits', 'added', 'deleted', 'commits_all', 'age_days', 'idle_days', 'change_rate'],
    'developpeurs': ['authors', 'authors_all', 'owner_share', 'author_entropy'],
    'defauts': ['fix_commits', 'fixes_all', 'days_since_fix', 'has_fix'],
    'comodif': ['cc_partners', 'cc_shared', 'cc_strong'],
}


def features(commits, window, tag_ts):
    per = defaultdict(lambda: {'commits': 0, 'added': 0, 'deleted': 0, 'fix_commits': 0, 'a_win': set(),
                               'by_author': Counter(), 'fixes_all': 0, 'first': None, 'last': None, 'last_fix': None})
    pairs = defaultdict(Counter)
    for h, c in commits.items():
        files = c['files']
        for k, (a, d) in files.items():
            m = per[k]; m['by_author'][c['author']] += 1
            m['first'] = c['date'] if m['first'] is None else min(m['first'], c['date'])
            m['last'] = c['date'] if m['last'] is None else max(m['last'], c['date'])
            if c['fix']:
                m['fixes_all'] += 1; m['last_fix'] = c['date'] if m['last_fix'] is None else max(m['last_fix'], c['date'])
            if h in window:
                m['commits'] += 1; m['added'] += a; m['deleted'] += d; m['fix_commits'] += c['fix']; m['a_win'].add(c['author'])
        if 2 <= len(files) <= MAXF:
            for u, v in combinations(sorted(files), 2):
                pairs[u][v] += 1; pairs[v][u] += 1
    rows = {}
    for k, m in per.items():
        n = sum(m['by_author'].values()); age = (tag_ts - m['first']) / 86400
        ps = [c / n for c in m['by_author'].values()]
        rows[k] = {'commits': m['commits'], 'added': m['added'], 'deleted': m['deleted'], 'commits_all': n,
                   'age_days': round(age, 1), 'idle_days': round((tag_ts - m['last']) / 86400, 1),
                   'change_rate': round(n / max(age / 365.25, 1 / 12), 3),
                   'authors': len(m['a_win']), 'authors_all': len(m['by_author']),
                   'owner_share': round(max(ps), 4), 'author_entropy': round(-sum(p * math.log2(p) for p in ps), 4),
                   'fix_commits': m['fix_commits'], 'fixes_all': m['fixes_all'],
                   'days_since_fix': round((tag_ts - m['last_fix']) / 86400, 1) if m['last_fix'] else round(age, 1),
                   'has_fix': int(m['last_fix'] is not None),
                   'cc_partners': len(pairs[k]), 'cc_shared': sum(pairs[k].values()),
                   'cc_strong': sum(1 for v in pairs[k].values() if v >= 3)}
    return rows


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--repo', required=True); ap.add_argument('--project', default='ant')
    ap.add_argument('--data', default=str(KIT / 'data_csv')); a = ap.parse_args()
    cols = [c for f in FAMILIES.values() for c in f]; out_rows = []; prev = None
    for ver, tag in TAGS[a.project].items():
        tag_ts = int(git(a.repo, 'log', '-1', '--format=%ct', tag).strip())
        commits = commits_of(a.repo, tag)
        window = set(commits) - (set(commits_of(a.repo, prev)) if prev else set())
        rows = features(commits, window, tag_ts)
        names = pd.read_csv(Path(a.data) / a.project / f'{a.project}-{ver}.csv')['name']
        hit = 0
        for n in names:
            r = rows.get(n); hit += r is not None
            out_rows.append({'name': n, 'version': ver, 'matched': int(r is not None), **(r or {c: 0 for c in cols})})
        print(f'{ver} ({tag}): {len(commits)} commits, {len(window)} dans la fenêtre, {hit}/{len(names)} classes retrouvées', flush=True)
        prev = tag
    out = Path(a.data) / 'git' / f'{a.project}.csv'; out.parent.mkdir(exist_ok=True)
    pd.DataFrame(out_rows).to_csv(out, index=False); print('->', out)


if __name__ == '__main__':
    main()

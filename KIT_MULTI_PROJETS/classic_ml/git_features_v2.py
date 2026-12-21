"""Retour de l'encadrante (11/12) : variables Git complémentaires et graphe de co-modification, par version.

Même convention que git_features.py : pour la version R (tag T_R), seuls les commits atteignables depuis T_R sont
utilisés, et les commits qui touchent plus de MAXF = 30 fichiers Java sont ignorés pour la co-modification.

Datation : dans plusieurs dépôts convertis depuis SVN (Camel, POI, Synapse), le commit pointé par le tag est un
déplacement de tout le dépôt, daté bien après la sortie. La date de sortie retenue est donc celle du commit « normal »
(1 à MAXF fichiers Java) le plus récent atteignable depuis le tag. Les commits de masse (>= MASS = 200 fichiers Java :
déplacements, en-têtes de licence) sont exclus des comptes d'activité (commits_w, added_w, deleted_w, fix_w).

Coupure : le tag ANT_170 contient 5 commits faits par erreur sur le tag en octobre 2007 (« sync », puis « revert
mistaken commit to release tag »), postérieurs à la sortie de 1.7.0 (13/12/2006) ; ils touchent XmlProperty et
TaskAdapter. Ils sont exclus ici (CUTOFF). Les autres tags ont été vérifiés : seuls des commits de déplacement ou de
création du tag (sans changement de classe) suivent la sortie.
Les familles de git_features.py (activité, développeurs, défauts, co-modification) sont recalculées ici avec ces
règles, pour que ce fichier soit la seule source des variables Git de cette étape.

Sorties
  data_csv/git2/<projet>.csv       une ligne par classe PROMISE et par version :
      release_date       date de sortie retenue (voir ci-dessus) ;
      window_days        jours entre la sortie précédente et celle-ci (première version : depuis le premier commit),
                         pour passer des comptes aux taux (commits / jour) ;
      commits_w, added_w, deleted_w, fix_w   activité de la fenêtre, commits de masse exclus ;
      first_commit_days  âge de la classe en jours (premier commit qui la touche -> T_R) ;
      commits_since_creation  commits qui ont touché la classe depuis sa création (= tout son historique) ;
      owner_prior_commits     commits de l'auteur principal de la classe dans TOUT le projet avant T_R ;
      owner_fix_share         part de ces commits qui sont des corrections ;
      owner_tenure_days       ancienneté de cet auteur dans le projet (premier commit -> T_R).
  data_csv/cochange/<projet>.csv   arêtes non orientées (version, source, target, weight) entre classes PROMISE de la
      version, weight = nombre de commits communs avant T_R.

Usage : python classic_ml/git_features_v2.py --repo /chemin/ant.git --project ant
"""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import pandas as pd

from process_metrics import KIT, TAGS, commits_of, git
from git_features import FAMILIES, features

MAXF = 30
MASS = 200
CUTOFF = {('ant', '1.7'): '2006-12-14'}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--repo', required=True); ap.add_argument('--project', default='ant')
    ap.add_argument('--data', default=str(KIT / 'data_csv')); a = ap.parse_args()
    rows, edges, prev_ts, prev_set = [], [], None, set()
    for ver, tag in TAGS[a.project].items():
        commits = commits_of(a.repo, tag)
        if (a.project, ver) in CUTOFF:
            lim = pd.Timestamp(CUTOFF[(a.project, ver)]).timestamp()
            commits = {h: c for h, c in commits.items() if c['date'] < lim}
        commits = {h: c for h, c in commits.items() if len(c['files']) < MASS}
        tag_ts = max(c['date'] for c in commits.values() if 1 <= len(c['files']) <= MAXF)
        first_repo = min(c['date'] for c in commits.values())
        window_days = (tag_ts - (prev_ts if prev_ts else first_repo)) / 86400
        win = {h for h in commits if h not in prev_set}
        fam = features(commits, win, tag_ts); gcols = [c for f in FAMILIES.values() for c in f]
        act = defaultdict(lambda: [0, 0, 0, 0])
        for h in win:
            for k, (ad, de) in commits[h]['files'].items():
                x = act[k]; x[0] += 1; x[1] += ad; x[2] += de; x[3] += commits[h]['fix']
        by_class = defaultdict(Counter); first = {}
        a_commits, a_fix, a_first = Counter(), Counter(), {}
        pairs = defaultdict(Counter)
        for c in commits.values():
            if len(c['files']) >= MASS:
                continue
            a_commits[c['author']] += 1; a_fix[c['author']] += c['fix']
            a_first[c['author']] = min(a_first.get(c['author'], c['date']), c['date'])
            for k in c['files']:
                by_class[k][c['author']] += 1; first[k] = min(first.get(k, c['date']), c['date'])
            if 2 <= len(c['files']) <= MAXF:
                for u, v in combinations(sorted(c['files']), 2):
                    pairs[u][v] += 1
        names = pd.read_csv(Path(a.data) / a.project / f'{a.project}-{ver}.csv')['name'].drop_duplicates()
        known = set(names)
        for n in names:
            r = {'name': n, 'version': ver, 'release_date': pd.Timestamp(tag_ts, unit='s').date().isoformat(),
                 'window_days': round(window_days, 1), **dict(zip(['commits_w', 'added_w', 'deleted_w', 'fix_w'], act[n])),
                 'matched': int(n in fam), **{c: fam.get(n, {}).get(c, 0) for c in gcols}}
            if n in by_class:
                owner = by_class[n].most_common(1)[0][0]
                r.update(first_commit_days=round((tag_ts - first[n]) / 86400, 1), commits_since_creation=sum(by_class[n].values()),
                         owner_prior_commits=a_commits[owner], owner_fix_share=round(a_fix[owner] / a_commits[owner], 4),
                         owner_tenure_days=round((tag_ts - a_first[owner]) / 86400, 1))
            else:
                r.update(first_commit_days=0, commits_since_creation=0, owner_prior_commits=0, owner_fix_share=0, owner_tenure_days=0)
            rows.append(r)
        ne = 0
        for u, cnt in pairs.items():
            if u in known:
                for v, w in cnt.items():
                    if v in known:
                        edges.append((ver, u, v, w)); ne += 1
        print(f'{a.project} {ver} ({tag}) : {len(commits)} commits, fenêtre {window_days:.0f} j, '
              f'{sum(n in by_class for n in names)}/{len(names)} classes avec historique, {ne} arêtes de co-modification', flush=True)
        prev_ts, prev_set = tag_ts, set(commits)
    for sub, df in [('git2', pd.DataFrame(rows)), ('cochange', pd.DataFrame(edges, columns=['version', 'source', 'target', 'weight']))]:
        out = Path(a.data) / sub / f'{a.project}.csv'; out.parent.mkdir(exist_ok=True); df.to_csv(out, index=False); print('->', out)


if __name__ == '__main__':
    main()

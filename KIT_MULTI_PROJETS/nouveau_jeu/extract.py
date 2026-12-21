"""Point 3 : extraction des variables du nouveau jeu (Yatish et al. 2019) avec les scripts existants. AUCUN modèle.

Règles : voir PROJETS.md (fixées et commitées avant ce script). Ce script ne fait qu'envelopper les scripts existants :
  1. labels : yatish_raw/<projet>-<v>.csv, label RealBug, clé de classe déduite du chemin (KEY_ROOTS) ;
  2. 20 métriques : CK au tag (dashboard/ck_bridge.run_ck sur `git archive <tag>`), raw_metrics + calibrate ;
     ic, cbm, mfa d'une classe qui a une classe parente : médiane de calibration (comme l'application) ;
  3. variables Git et co-modification : classic_ml/git_features_v2.main() avec TAGS et key_of remplacés ;
  4. graphe d'imports : classic_ml/import_graph.blobs() au tag, mêmes règles qu'import_graph.main().

Usage : python nouveau_jeu/extract.py --project activemq --repo /tmp/repos/activemq.git
Sorties : nouveau_jeu/data_csv/{<projet>/<projet>-<v>.csv, git2/, cochange/, graph/}, nouveau_jeu/extraction/<projet>.json
"""
import argparse, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent; KIT = HERE.parent
sys.path.insert(0, str(KIT / 'classic_ml')); sys.path.insert(0, str(KIT / 'dashboard'))
import process_metrics as PM  # noqa: E402
import git_features_v2 as GF  # noqa: E402
import import_graph as IG  # noqa: E402
import ck_bridge as CK  # noqa: E402

DATA = HERE / 'data_csv'
TAGS = {
    'activemq': {'5.0.0': 'activemq-5.0.0', '5.1.0': 'activemq-5.1.0', '5.2.0': 'activemq-5.2.0', '5.3.0': 'activemq-5.3.0',
                 '5.8.0': 'activemq-5.8.0'},
    'groovy': {'1_6_BETA_1': 'GROOVY_1_6_BETA_1', '1_5_7': 'GROOVY_1_5_7', '1_6_BETA_2': 'GROOVY_1_6_BETA_2'},   # ordre des dates de sortie (DECISIONS.md, 1)
    'hbase': {'0.94.0': 'rel/0.94.0', '0.95.0': 'rel/0.95.0', '0.95.2': 'rel/0.95.2'},
    'hive': {'0.9.0': 'release-0.9.0', '0.10.0': 'release-0.10.0', '0.12.0': 'release-0.12.0'},
    'jruby': {'1.1': '1.1', '1.4.0': '1.4.0', '1.5.0': '1.5.0', '1.7.0.preview1': '1.7.0.preview1'},
    'lucene': {'2.3.0': 'releases/lucene/2.3.0', '2.9.0': 'releases/lucene/2.9.0', '3.0.0': 'releases/lucene/3.0.0',
               '3.1': 'releases/lucene-solr/3.1'},
    'wicket': {'1.3.0-incubating-beta-1': 'wicket-1.3.0-incubating-beta-1', '1.3.0-beta2': 'wicket-1.3.0-beta2',
               '1.5.3': 'wicket-1.5.3'},
}
KEY_ROOTS = ('org', 'com', 'net', 'groovy', 'gls', 'javax', 'jline')


ALIAS = {}   # projet -> (ancien préfixe, nouveau préfixe), DECISIONS.md, 2
ALIAS_ON = {'wicket': ('wicket.', 'org.apache.wicket.')}


def key_of(path):
    """Chemin -> nom qualifié (à partir du premier dossier racine de paquet) ; None si pas un fichier Java.
    Pour Wicket, l'ancien paquet wicket.* est réécrit en org.apache.wicket.* (DECISIONS.md, 2)."""
    k = _key_of(path)
    if k is None and ALIAS and path.endswith('.java'):      # ancien chemin Wicket : .../src/[main|test]/[java]/wicket/...
        parts = path[:-5].split('/')
        if 'src' in parts:
            j = len(parts) - 1 - parts[::-1].index('src') + 1
            while j < len(parts) - 1 and parts[j] in ('main', 'test', 'java'):
                j += 1
            if parts[j] == ALIAS['cur'][0].rstrip('.'):
                k = '.'.join(parts[j:])
    if k is not None and ALIAS:
        old, new = ALIAS['cur']
        if k.startswith(old):
            k = new + k[len(old):]
    return k


def _key_of(path):
    if not path.endswith('.java'):
        return None
    parts = path[:-5].split('/')
    for i, p in enumerate(parts[:-1]):
        if p in KEY_ROOTS:
            return '.'.join(parts[i:])
    return None


def labels(project, ver):
    y = pd.read_csv(HERE / 'yatish_raw' / f'{project}-{ver}.csv')
    y = y[y.File.str.endswith('.java')].copy()
    y['name'] = y.File.map(key_of); y['bug'] = y.RealBugCount.astype(int)
    y['test'] = y.File.str.contains(r'(?:^|/)(?:test|tests|testcases)/', regex=True).astype(int)
    return y


def ck_metrics(repo, tag, files, calib):
    """{chemin Yatish: 20 métriques} par CK lancé sur TOUTES les sources du tag (ca, noc à l'échelle du projet)."""
    tmp = Path(tempfile.mkdtemp(prefix='ckjeu_'))
    try:
        src = tmp / 'src'; src.mkdir(); (tmp / 'out').mkdir()
        arch = subprocess.run(['git', '-C', str(repo), 'archive', tag], capture_output=True, check=True).stdout
        subprocess.run(['tar', '-x', '-C', str(src)], input=arch, check=True)
        r = subprocess.run(['java', '-jar', str(CK.CK_JAR), str(src), 'false', '0', 'false', str(tmp / 'out') + '/'],
                           capture_output=True, text=True, timeout=7200)
        cls, meth = pd.read_csv(tmp / 'out' / 'class.csv'), pd.read_csv(tmp / 'out' / 'method.csv')
        cls['rel'] = cls['file'].str.replace(str(src) + '/', '', regex=False)
        meth_by = dict(tuple(meth.groupby('class')))
        out, miss = {}, []
        for f in files:
            stem = Path(f).stem; c = cls[(cls.rel == f) & (cls['class'].str.split('.').str[-1] == stem)]
            if c.empty:
                miss.append(f); continue
            c = c.iloc[0]
            try:
                info = CK.parse_source((src / f).read_text(encoding='utf-8', errors='replace')).get(c['class'], {})
            except Exception:
                info = {}
            raw = CK.raw_metrics(c, meth_by.get(c['class'], meth.iloc[:0]), info or None)
            val = CK.calibrate(raw, calib)
            for k in ('ic', 'cbm', 'mfa'):
                if val[k] is None or (isinstance(val[k], float) and np.isnan(val[k])):
                    val[k] = calib['medians']['with_parent'][k]
            out[f] = {k: float(val[k]) for k in CK.FEATURES}
        return out, miss, len(cls)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--project', required=True); ap.add_argument('--repo', required=True)
    a = ap.parse_args(); p = a.project
    if p in ALIAS_ON:
        ALIAS['cur'] = ALIAS_ON[p]
    calib = CK.load_calibration(); rep = {'project': p, 'versions': {}}
    (DATA / p).mkdir(parents=True, exist_ok=True)
    for ver, tag in TAGS[p].items():
        y = labels(p, ver); r = {'tag': tag, 'yatish_java_files': int(len(y)), 'test_share': round(float(y.test.mean()), 3)}
        r['no_key'] = int(y.name.isna().sum()); y = y[y.name.notna()]
        dup = y.name.duplicated(keep=False); r['dup_key_dropped'] = int(dup.sum()); y = y[~dup]
        m, miss, n_ck = ck_metrics(a.repo, tag, list(y.File), calib)
        r['ck_classes_at_tag'] = n_ck; r['no_ck_toplevel_class'] = len(miss); r['no_ck_examples'] = miss[:5]
        y = y[y.File.isin(m)]
        M = pd.DataFrame([m[f] for f in y.File], index=y.index)
        d = pd.concat([y[['name', 'File', 'test']].rename(columns={'File': 'path'}), M, y[['bug']]], axis=1)
        d.to_csv(DATA / p / f'{p}-{ver}.csv', index=False)
        r['rows_kept'] = int(len(d)); r['bug_rate'] = round(float((d.bug > 0).mean()), 4)
        rep['versions'][ver] = r; print(p, ver, r, flush=True)
    # variables Git et co-modification : script existant, table des tags et clé remplacées
    PM.TAGS[p] = TAGS[p]; PM.key_of = key_of; IG.key_of = key_of
    sys.argv = ['git_features_v2.py', '--repo', a.repo, '--project', p, '--data', str(DATA)]; GF.main()
    g = pd.read_csv(DATA / 'git2' / f'{p}.csv', dtype={'version': str})
    for ver in TAGS[p]:
        rep['versions'][ver]['git_matched_share'] = round(float(g[g.version == ver].matched.mean()), 3)
    # graphe d'imports : mêmes règles qu'import_graph.main()
    rows = []
    for ver, tag in TAGS[p].items():
        names = set(pd.read_csv(DATA / p / f'{p}-{ver}.csv')['name']); src = IG.blobs(a.repo, tag); n_e = 0
        for k, text in src.items():
            if k in names:
                for t in set(IG.IMP.findall(text)):
                    if t in names and t != k:
                        rows.append((ver, k, t)); n_e += 1
        rep['versions'][ver]['import_edges'] = n_e
        rep['versions'][ver]['import_isolated_share'] = None
    gr = pd.DataFrame(rows, columns=['version', 'source', 'target']); (DATA / 'graph').mkdir(exist_ok=True)
    gr.to_csv(DATA / 'graph' / f'{p}.csv', index=False)
    for ver in TAGS[p]:
        names = set(pd.read_csv(DATA / p / f'{p}-{ver}.csv')['name']); e = gr[gr.version == ver]
        rep['versions'][ver]['import_isolated_share'] = round(1 - len(names & (set(e.source) | set(e.target))) / max(len(names), 1), 3)
    (HERE / 'extraction').mkdir(exist_ok=True)
    json.dump(rep, open(HERE / 'extraction' / f'{p}.json', 'w'), indent=1); print(json.dumps(rep, indent=1))


if __name__ == '__main__':
    main()

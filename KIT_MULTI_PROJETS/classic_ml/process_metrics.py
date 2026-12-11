"""Process (change-history) metrics for each PROMISE class and release, mined from the project's git history.

For release R (git tag T_R) and class C, only commits reachable from T_R are used. Those commits all happened
BEFORE release R, and the PROMISE label counts bugs found AFTER release R, so the label never leaks.

Window metrics, over the commits since the previous release (T_{R-1}..T_R; whole history for the first one):
    commits, added, deleted, authors, fix_commits
Cumulative metrics, over all history up to T_R:
    commits_all, fixes_all, authors_all, age_days (first commit -> T_R), idle_days (last change -> T_R)

A class org.a.b.C is matched to the file .../org/a/b/C.java under the main source tree (tests and proposal/ code
excluded), keyed on the package path so that moves of the source root are followed.

Usage: python classic_ml/process_metrics.py --repo D:/dev/data/ant-git --project ant
       -> data_csv/process/ant.csv
"""
import argparse, re, subprocess
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

KIT = Path(__file__).resolve().parent.parent
TAGS = {'ant': {'1.3': 'ANT_13', '1.4': 'ANT_14', '1.5': 'ANT_15_FINAL', '1.6': 'ANT_160', '1.7': 'ANT_170'},
        'camel': {'1.0': 'camel-1.0.0', '1.2': 'camel-1.2.0', '1.4': 'camel-1.4.0', '1.6': 'camel-1.6.0'},
        # projets réservés pour la confirmation finale (étape 5) : jamais consultés avant
        'xalan': {'2.4': 'xalan-j_2_4_0', '2.5': 'xalan-j_2_5_0', '2.6': 'xalan-j_2_6_0', '2.7': 'xalan-j_2_7_0'},
        'xerces': {'1.1': 'Xerces-J_1_1_0', '1.2': 'Xerces-J_1_2_0', '1.3': 'Xerces-J_1_3_0', '1.4.4': 'Xerces-J_1_4_4'},
        'synapse': {'1.0': '1.0', '1.1': '1.1', '1.2': '1.2'},
        'velocity': {'1.4': 'VEL_1_4', '1.5': 'Velocity_1.5', '1.6': '1.6'},
        'log4j': {'1.0': 'v_1_0', '1.1': 'v_1_1', '1.2': 'v1_2final'},
        'poi': {'1.5': 'REL_1_5_0', '2.0': 'REL_2_0_RC1', '2.5': 'REL_2_5_1', '3.0': 'REL_3_0'}}
FIX = re.compile(r'\b(fix(e[sd]|ing)?|bugs?|pr\s*[:#]?\s*\d{3,}|bugzilla|defect|patch(ed)? for)\b', re.I)
PROCESS = ['commits', 'added', 'deleted', 'authors', 'fix_commits',
           'commits_all', 'fixes_all', 'authors_all', 'age_days', 'idle_days']
SEP = '\x1e'


def key_of(path):
    """'src/main/org/apache/tools/ant/Project.java' -> 'org.apache.tools.ant.Project' (None for tests etc.)."""
    if not path.endswith('.java') or path.startswith('proposal/') or re.search(r'(^|/)(test|testcases|tests)/', path):
        return None
    i = path.find('org/apache/')
    return path[i:-5].replace('/', '.') if i >= 0 else None


def new_path(p):
    """Resolve git's rename notation 'a/{x => y}/b' or 'x => y' to the new path."""
    if '=>' not in p:
        return p
    if '{' in p:
        pre, rest = p.split('{', 1); mid, post = rest.split('}', 1)
        return (pre + mid.split('=>')[1].strip() + post).replace('//', '/')
    return p.split('=>')[1].strip()


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, encoding='utf-8',
                          errors='replace', check=True).stdout


def commits_of(repo, rev):
    """{hash: dict(date, author, fix, files={key: (added, deleted)})} for every commit reachable from rev."""
    out = git(repo, 'log', rev, '-M', '--numstat', f'--format={SEP}%H%x00%ct%x00%ae%x00%s')
    res = {}
    for block in out.split(SEP)[1:]:
        head, _, body = block.partition('\n')
        h, ts, author, subject = head.split('\x00', 3)
        files = defaultdict(lambda: [0, 0])
        for line in body.splitlines():
            parts = line.split('\t')
            if len(parts) != 3:
                continue
            k = key_of(new_path(parts[2]))
            if k:
                a, d = (int(x) if x.isdigit() else 0 for x in parts[:2])
                files[k][0] += a; files[k][1] += d
        res[h] = {'date': int(ts), 'author': author.lower(), 'fix': bool(FIX.search(subject)), 'files': dict(files)}
    return res


def metrics(commits, window, tag_ts):
    per = defaultdict(lambda: {m: 0 for m in PROCESS} | {'_a': set(), '_aa': set(), '_first': None, '_last': None})
    for h, c in commits.items():
        for k, (a, d) in c['files'].items():
            m = per[k]
            m['commits_all'] += 1; m['fixes_all'] += c['fix']; m['_aa'].add(c['author'])
            m['_first'] = c['date'] if m['_first'] is None else min(m['_first'], c['date'])
            m['_last'] = c['date'] if m['_last'] is None else max(m['_last'], c['date'])
            if h in window:
                m['commits'] += 1; m['added'] += a; m['deleted'] += d; m['fix_commits'] += c['fix']; m['_a'].add(c['author'])
    rows = {}
    for k, m in per.items():
        m['authors'], m['authors_all'] = len(m['_a']), len(m['_aa'])
        m['age_days'] = round((tag_ts - m['_first']) / 86400, 1); m['idle_days'] = round((tag_ts - m['_last']) / 86400, 1)
        rows[k] = {p: m[p] for p in PROCESS}
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True); ap.add_argument('--project', default='ant')
    ap.add_argument('--data', default=str(KIT / 'data_csv'))
    a = ap.parse_args()
    tags = TAGS[a.project]; out_rows = []; prev = None
    for ver, tag in tags.items():
        tag_ts = int(git(a.repo, 'log', '-1', '--format=%ct', tag).strip())
        commits = commits_of(a.repo, tag)
        window = set(commits) - (set(commits_of(a.repo, prev)) if prev else set())
        rows = metrics(commits, window, tag_ts)
        names = pd.read_csv(Path(a.data) / a.project / f'{a.project}-{ver}.csv')['name']
        hit = 0
        for n in names:
            r = rows.get(n)
            hit += r is not None
            out_rows.append({'name': n, 'version': ver, 'matched': int(r is not None),
                             **(r or {p: 0 for p in PROCESS})})
        print(f'{ver} ({tag}, {datetime.fromtimestamp(tag_ts, timezone.utc):%Y-%m-%d}): {len(commits)} commits, '
              f'{len(window)} in window, {hit}/{len(names)} classes matched', flush=True)
        prev = tag
    out = Path(a.data) / 'process' / f'{a.project}.csv'; out.parent.mkdir(exist_ok=True)
    pd.DataFrame(out_rows).to_csv(out, index=False)
    print('->', out)


if __name__ == '__main__':
    main()

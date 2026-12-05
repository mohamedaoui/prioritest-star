"""Classic ML defect classifier on raw PROMISE CSVs (bug > 0 -> 1), aiming at the highest honest test accuracy.

Protocol (the test set is locked until the very end):
  1. Data    : every release of one project, y = bug > 0, exact duplicates of (20 metrics + label) removed, log(x+1)
               on the metrics inside the pipeline (stateless: nothing is fitted). Name/version columns are dropped
               from the model inputs (the class name is only used to look up the same class in the previous release).
     Feature sets:
       base    : the 20 code metrics of the brief.
       history : base + the same class's metrics in the previous release (as log-changes) + its previous bug label +
                 a "new class" flag. Only PAST information: in release v, release v-1 and its bugs are known.
  2. Split   : stratified 80 / 20 (random_state 42), identical rows for both feature sets. Realistic test: train on
               the older releases, test on the newest one.
  3. Search  : 6 models (LR, RF, XGBoost, LightGBM, SVM, PyTorch MLP trained on the GPU) x 3 imbalance strategies (none,
               SMOTE, class weights) x 2 feature sets = 36 Optuna studies run in parallel. Each trial = stratified
               10-fold CV on the TRAIN part; scaling and SMOTE live in an imblearn Pipeline (fitted on training folds
               only); the decision threshold is chosen on the out-of-fold scores (max accuracy). Then a stacking
               ensemble of the best pipeline of each model family (logistic-regression meta-learner) is evaluated with
               the same 10-fold CV. Stops at the time limit, at --trials per study, or when a trial's CV accuracy and
               its 95 % lower bound both reach --target ("stable").
  4. Test    : for each feature set, the candidate with the best CV accuracy is refit on the whole train part, its CV
               threshold kept, and evaluated ONCE on the test part. Temporal test: same model family and strategy
               re-tuned on the older releases only, evaluated ONCE on the newest release. Top-5 features by SHAP
               (trees) / |coef| (LR) / permutation importance (others).
  5. Saved   : results/classic_ml/<project>/ : model_<set>.joblib, model_temporal_<set>.joblib, trials.csv,
               best_per_study.csv, final_metrics.json.

Usage: python classic_ml/train_classic.py --project ant --time-limit-min 120
"""
import argparse, json, os, sys, time, warnings
from pathlib import Path

import joblib
import numpy as np
import optuna
import pandas as pd
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline
from joblib import Parallel, delayed
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier, StackingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, precision_score, recall_score,
                             roc_auc_score)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from components import prepare, TorchMLP  # noqa: E402

KIT = HERE.parent
FEATURES = ['wmc', 'dit', 'noc', 'cbo', 'rfc', 'lcom', 'ca', 'ce', 'npm', 'lcom3', 'loc', 'dam', 'moa', 'mfa', 'cam',
            'ic', 'cbm', 'amc', 'max_cc', 'avg_cc']
HISTORY = [f'prev_{f}' for f in FEATURES] + ['prev_bug', 'is_new']
# git change history before each release tag (classic_ml/process_metrics.py -> data_csv/process/<project>.csv)
PROCESS = ['commits', 'added', 'deleted', 'authors', 'fix_commits',
           'commits_all', 'fixes_all', 'authors_all', 'age_days', 'idle_days']
OUT_NAMES = {'base': FEATURES,   # names of the columns AFTER prepare()
             'history': FEATURES + [f'd_{f}' for f in FEATURES] + ['prev_bug', 'is_new'],
             'process': FEATURES + [f'd_{f}' for f in FEATURES] + ['prev_bug', 'is_new'] + PROCESS}
MODELS = ['LR', 'RF', 'XGB', 'LGBM', 'SVM', 'MLP']
STRATEGIES = ['none', 'smote', 'weights']
SEED = 42
# Measured on Ant (1.5k rows): XGBoost 10-fold CV 7.4 s on CPU vs 14.3 s on CUDA -> CPU by default (--xgb-device cuda
# to force the GPU); the MLP runs on the GPU (0.8 s per fit at batch 512, same order as CPU).
GPU = {'xgb': 'cpu', 'mlp': 'cuda'}     # overwritten from the command line


# ----------------------------------------------------------------------------------------------------------- data
def version_key(v):
    return tuple(int(x) for x in v.split('.') if x.isdigit())


def load_project(data_dir, project):
    frames = []
    for f in (Path(data_dir) / project).glob(f'{project}-*.csv'):
        df = pd.read_csv(f); df['version'] = f.stem.split('-', 1)[1]; frames.append(df)
    if not frames:
        raise SystemExit(f'no CSV for {project} in {data_dir}')
    d = pd.concat(frames, ignore_index=True)
    d['y'] = (d['bug'] > 0).astype(int)
    versions = sorted(d['version'].unique(), key=version_key)
    d['vidx'] = d['version'].map({v: i for i, v in enumerate(versions)})
    return d.sort_values(['vidx']).reset_index(drop=True), versions


def add_history(d):
    """Previous-release metrics and bug label of the same class (matched by fully-qualified name). Past data only."""
    prev = d.drop_duplicates(['name', 'vidx'])[['name', 'vidx', 'y'] + FEATURES].copy()
    prev['vidx'] += 1
    prev = prev.rename(columns={'y': 'prev_bug', **{f: f'prev_{f}' for f in FEATURES}})
    out = d.merge(prev, on=['name', 'vidx'], how='left')
    out['is_new'] = out['prev_bug'].isna().astype(int)
    for f in FEATURES:                                # new class: previous metrics = current ones (change = 0)
        out[f'prev_{f}'] = out[f'prev_{f}'].fillna(out[f])
    out['prev_bug'] = out['prev_bug'].fillna(0).astype(int)
    return out


def add_process(d, data_dir, project):
    """Merge the git process metrics (mined up to each release tag, so they only describe the past)."""
    f = Path(data_dir) / 'process' / f'{project}.csv'
    if not f.exists():
        raise SystemExit(f'{f} missing: run classic_ml/process_metrics.py --repo <git clone> --project {project}')
    p = pd.read_csv(f, dtype={'version': str}).drop_duplicates(['name', 'version'])[['name', 'version'] + PROCESS]
    out = d.merge(p, on=['name', 'version'], how='left')
    out[PROCESS] = out[PROCESS].fillna(0).clip(lower=0)
    # Release windows differ a lot (1.6 -> 1.7 spans 4 years, the others about 1), so raw counts are not comparable
    # across releases: express each metric as its percentile rank within the release (uses no label).
    out[PROCESS] = out.groupby('version')[PROCESS].rank(pct=True)
    return out


def dedup(d):
    """Drop exact duplicates of (20 metrics + label); same metrics with different labels are kept."""
    return d.drop_duplicates(FEATURES + ['y']).reset_index(drop=True)


def cols(fs):
    return FEATURES + {'base': [], 'history': HISTORY, 'process': HISTORY + PROCESS}[fs]


def describe(name, y):
    n, pos = len(y), int(np.sum(y))
    return {'set': name, 'n': n, 'bug': pos, 'clean': n - pos, 'baseline_always_clean': round(1 - pos / n, 4)}


# ------------------------------------------------------------------------------------------------------- pipelines
def build(model, strategy, p, y_train):
    spw = float((y_train == 0).sum() / max(1, (y_train == 1).sum()))
    cw = 'balanced' if strategy == 'weights' else None
    if model == 'LR':
        clf = LogisticRegression(C=p['C'], penalty=p['penalty'], solver='liblinear', class_weight=cw, max_iter=5000)
    elif model == 'RF':
        clf = RandomForestClassifier(n_estimators=p['n_estimators'], max_depth=p['max_depth'],
                                     min_samples_leaf=p['min_samples_leaf'], max_features=p['max_features'],
                                     class_weight='balanced_subsample' if cw else None, random_state=SEED, n_jobs=1)
    elif model == 'XGB':
        clf = XGBClassifier(n_estimators=p['n_estimators'], max_depth=p['max_depth'], learning_rate=p['learning_rate'],
                            subsample=p['subsample'], colsample_bytree=p['colsample_bytree'],
                            min_child_weight=p['min_child_weight'], reg_lambda=p['reg_lambda'], gamma=p['gamma'],
                            scale_pos_weight=spw if cw else 1.0, tree_method='hist', device=GPU['xgb'], n_jobs=1,
                            random_state=SEED, verbosity=0)
    elif model == 'LGBM':
        clf = LGBMClassifier(n_estimators=p['n_estimators'], num_leaves=p['num_leaves'], learning_rate=p['learning_rate'],
                             min_child_samples=p['min_child_samples'], subsample=p['subsample'], subsample_freq=1,
                             colsample_bytree=p['colsample_bytree'], reg_lambda=p['reg_lambda'], class_weight=cw,
                             random_state=SEED, n_jobs=1, verbose=-1)
    elif model == 'SVM':
        clf = SVC(C=p['C'], gamma=p['gamma'], kernel='rbf', class_weight=cw)
    else:
        clf = TorchMLP(hidden=p['hidden'], layers=p['layers'], dropout=p['dropout'], lr=p['lr'],
                       weight_decay=p['weight_decay'], epochs=p['epochs'], batch_size=p['batch_size'],
                       pos_weight=spw if cw else 1.0, device=GPU['mlp'], random_state=SEED)
    steps = [('prepare', FunctionTransformer(prepare)), ('scale', StandardScaler())]
    if strategy == 'smote':
        steps.append(('smote', SMOTE(k_neighbors=p['k_neighbors'], random_state=SEED)))
    return Pipeline(steps + [('clf', clf)])


def build_stack(members, y_train):
    """Stacking of the best pipeline of each model family; LR meta-learner on 5-fold inner predictions."""
    est = [(f'{m}_{s}', build(m, s, p, y_train)) for m, s, p in members]
    return StackingClassifier(est, final_estimator=LogisticRegression(max_iter=5000), cv=5, n_jobs=1)


def suggest(trial, model, strategy):
    f, i, c = trial.suggest_float, trial.suggest_int, trial.suggest_categorical
    if model == 'LR':
        p = {'C': f('C', 1e-3, 1e2, log=True), 'penalty': c('penalty', ['l1', 'l2'])}
    elif model == 'RF':
        p = {'n_estimators': i('n_estimators', 100, 600, step=50), 'max_depth': c('max_depth', [None, 4, 6, 8, 12, 16]),
             'min_samples_leaf': i('min_samples_leaf', 1, 10), 'max_features': c('max_features', ['sqrt', 'log2', 0.5, 0.8])}
    elif model == 'XGB':
        p = {'n_estimators': i('n_estimators', 100, 800, step=50), 'max_depth': i('max_depth', 2, 8),
             'learning_rate': f('learning_rate', 0.01, 0.3, log=True), 'subsample': f('subsample', 0.5, 1.0),
             'colsample_bytree': f('colsample_bytree', 0.5, 1.0), 'min_child_weight': f('min_child_weight', 1, 10, log=True),
             'reg_lambda': f('reg_lambda', 1e-3, 10, log=True), 'gamma': f('gamma', 0, 5)}
    elif model == 'LGBM':
        p = {'n_estimators': i('n_estimators', 100, 800, step=50), 'num_leaves': i('num_leaves', 4, 64, log=True),
             'learning_rate': f('learning_rate', 0.01, 0.3, log=True), 'min_child_samples': i('min_child_samples', 5, 50),
             'subsample': f('subsample', 0.5, 1.0), 'colsample_bytree': f('colsample_bytree', 0.5, 1.0),
             'reg_lambda': f('reg_lambda', 1e-3, 10, log=True)}
    elif model == 'SVM':
        p = {'C': f('C', 1e-2, 1e3, log=True), 'gamma': f('gamma', 1e-4, 1.0, log=True)}
    else:
        p = {'hidden': c('hidden', [16, 32, 64, 128]), 'layers': i('layers', 1, 3), 'dropout': f('dropout', 0.0, 0.5),
             'lr': f('lr', 1e-4, 1e-2, log=True), 'weight_decay': f('weight_decay', 1e-5, 1e-1, log=True),
             'epochs': i('epochs', 20, 300, step=20), 'batch_size': c('batch_size', [256, 512, 1024])}
    if strategy == 'smote':
        p['k_neighbors'] = i('k_neighbors', 3, 9)
    return p


def score(est, X):
    try:
        return est.predict_proba(X)[:, 1]
    except AttributeError:
        return est.decision_function(X)


# -------------------------------------------------------------------------------------------- threshold and metrics
def best_threshold(s, y):
    """Threshold maximising accuracy on validation scores (midpoint between consecutive sorted scores)."""
    o = np.argsort(-s, kind='stable'); ss, yy = s[o], y[o]; n, P = len(y), y.sum()
    tp = np.concatenate([[0], np.cumsum(yy)]); k = np.arange(n + 1)
    acc = (tp + (n - k) - (P - tp)) / n
    k = int(np.argmax(acc))
    if k == 0:
        return float(ss[0] + 1e-9)
    if k == n:
        return float(ss[-1] - 1e-9)
    return float((ss[k - 1] + ss[k]) / 2)


def metrics(y, s, thr):
    pred = (s >= thr).astype(int)
    return {'accuracy': accuracy_score(y, pred), 'precision_bug': precision_score(y, pred, zero_division=0),
            'recall_bug': recall_score(y, pred, zero_division=0), 'f1_bug': f1_score(y, pred, zero_division=0),
            'auc': roc_auc_score(y, s), 'threshold': thr}


def cv_eval(make, X, y, folds=10, seed=SEED):
    """Stratified k-fold CV of make(y_train) -> estimator; threshold chosen on the out-of-fold scores."""
    cv = StratifiedKFold(folds, shuffle=True, random_state=seed)
    oof = np.zeros(len(y)); fold_of = np.zeros(len(y), int)
    for k, (a, b) in enumerate(cv.split(X, y)):
        oof[b] = score(make(y[a]).fit(X[a], y[a]), X[b]); fold_of[b] = k
    thr = best_threshold(oof, y)
    m = metrics(y, oof, thr)
    fold_acc = [accuracy_score(y[fold_of == k], (oof[fold_of == k] >= thr).astype(int)) for k in range(folds)]
    m['acc_fold_std'] = float(np.std(fold_acc, ddof=1))
    m['acc_lower95'] = float(np.mean(fold_acc) - 1.96 * m['acc_fold_std'] / np.sqrt(folds))
    return m


def trial_row(tag, fs, model, strategy, number, m, seconds, params):
    return {'study': tag, 'features': fs, 'model': model, 'strategy': strategy, 'trial': number,
            'cv_accuracy': round(m['accuracy'], 4), 'cv_acc_lower95': round(m['acc_lower95'], 4),
            'cv_f1_bug': round(m['f1_bug'], 4), 'cv_precision_bug': round(m['precision_bug'], 4),
            'cv_recall_bug': round(m['recall_bug'], 4), 'cv_auc': round(m['auc'], 4),
            'threshold': round(m['threshold'], 6), 'seconds': round(seconds, 2), 'params': json.dumps(params)}


# ------------------------------------------------------------------------------------------------------ one study
def run_study(fs, model, strategy, X, y, n_trials, deadline, target, stop_file, log_dir, tag, gpu):
    warnings.filterwarnings('ignore'); optuna.logging.set_verbosity(optuna.logging.WARNING)
    GPU.update(gpu)
    rows = []; log = Path(log_dir) / f'{tag}_{fs}_{model}_{strategy}.csv'

    def objective(trial):
        t0 = time.time(); p = suggest(trial, model, strategy)
        m = cv_eval(lambda yt: build(model, strategy, p, yt), X, y)
        rows.append(trial_row(tag, fs, model, strategy, trial.number, m, time.time() - t0, p))
        pd.DataFrame(rows).to_csv(log, index=False)
        if m['accuracy'] >= target and m['acc_lower95'] >= target:
            Path(stop_file).write_text(f'{fs} {model} {strategy} trial {trial.number}: {m["accuracy"]:.4f}')
        return m['accuracy']

    def stop(study, _):
        if Path(stop_file).exists() or time.time() > deadline:
            study.stop()

    study = optuna.create_study(direction='maximize', sampler=optuna.samplers.TPESampler(seed=SEED))
    study.optimize(objective, n_trials=n_trials, callbacks=[stop])
    return pd.DataFrame(rows)


def search(jobs_list, n_trials, seconds, target, out, tag, n_jobs):
    """jobs_list: [(feature_set, model, strategy, X, y)]"""
    stop_file = out / f'{tag}_STOP'; stop_file.unlink(missing_ok=True)
    (out / 'trials').mkdir(exist_ok=True)
    deadline = time.time() + seconds
    # GPU studies first, so they are never left waiting at the end of the budget
    jobs_list = sorted(jobs_list, key=lambda j: j[1] not in ('XGB', 'MLP'))
    dfs = Parallel(n_jobs=min(n_jobs, len(jobs_list)))(
        delayed(run_study)(fs, m, s, X, y, n_trials, deadline, target, stop_file, out / 'trials', tag, dict(GPU))
        for fs, m, s, X, y in jobs_list)
    stopped = stop_file.read_text() if stop_file.exists() else None
    return pd.concat(dfs, ignore_index=True), stopped


# ------------------------------------------------------------------------------------------- final fit and report
def best_of(trials):
    b = trials.sort_values(['cv_accuracy', 'cv_f1_bug'], ascending=False).iloc[0]
    return b, json.loads(b['params'])


def top5(est, fs, Xte, yte):
    names = OUT_NAMES[fs]
    if isinstance(est, Pipeline):
        clf = est.named_steps['clf']
        Z = est.named_steps['scale'].transform(est.named_steps['prepare'].transform(Xte))
        if isinstance(clf, (RandomForestClassifier, XGBClassifier, LGBMClassifier)):
            import shap
            sv = shap.TreeExplainer(clf).shap_values(Z)
            sv = sv[1] if isinstance(sv, list) else sv
            sv = sv[..., 1] if sv.ndim == 3 else sv
            imp, how = np.abs(sv).mean(0), 'mean |SHAP| on the test set'
            o = np.argsort(-imp)[:5]
            return {'method': how, 'top5': [{'feature': names[k], 'importance': round(float(imp[k]), 4)} for k in o]}
        if isinstance(clf, LogisticRegression):
            imp = np.abs(clf.coef_[0]); o = np.argsort(-imp)[:5]
            return {'method': '|coefficient| (standardised prepared features)',
                    'top5': [{'feature': names[k], 'importance': round(float(imp[k]), 4)} for k in o]}
    # SVM, MLP, stacking: permutation importance on the RAW input columns
    raw = cols(fs)
    r = permutation_importance(est, Xte, yte, scoring='roc_auc', n_repeats=20, random_state=SEED)
    o = np.argsort(-r.importances_mean)[:5]
    return {'method': 'permutation importance (AUC drop) on the test set, raw input columns',
            'top5': [{'feature': raw[k], 'importance': round(float(r.importances_mean[k]), 4)} for k in o]}


def test_once(est, thr, Xte, yte, name):
    s = score(est, Xte)
    m = {k: round(float(v), 4) for k, v in metrics(yte, s, thr).items()}
    tn, fp, fn, tp = confusion_matrix(yte, (s >= thr).astype(int), labels=[0, 1]).ravel()
    m['confusion_matrix'] = {'TN': int(tn), 'FP': int(fp), 'FN': int(fn), 'TP': int(tp)}
    m['baseline_always_clean'] = round(float(1 - yte.mean()), 4)
    m['gain_over_baseline'] = round(m['accuracy'] - m['baseline_always_clean'], 4)
    n = len(yte); m['accuracy_CI95'] = [round(m['accuracy'] - 1.96 * np.sqrt(m['accuracy'] * (1 - m['accuracy']) / n), 4),
                                        round(m['accuracy'] + 1.96 * np.sqrt(m['accuracy'] * (1 - m['accuracy']) / n), 4)]
    m['test_set'] = name
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--project', default='ant')
    ap.add_argument('--data', default=str(KIT / 'data_csv'))
    ap.add_argument('--out', default=str(KIT / 'results' / 'classic_ml'))
    ap.add_argument('--time-limit-min', type=float, default=120)
    ap.add_argument('--trials', type=int, default=100, help='max Optuna trials per study')
    ap.add_argument('--temporal-trials', type=int, default=50)
    ap.add_argument('--target', type=float, default=0.89)
    ap.add_argument('--feature-sets', nargs='+', default=['base', 'history'], choices=['base', 'history', 'process'])
    ap.add_argument('--models', nargs='+', default=MODELS, choices=MODELS)
    ap.add_argument('--xgb-device', default='cpu'); ap.add_argument('--mlp-device', default='cuda')
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()
    import torch
    cuda = torch.cuda.is_available()
    GPU.update({'xgb': a.xgb_device if cuda else 'cpu', 'mlp': a.mlp_device if cuda else 'cpu'})
    t_start = time.time(); limit = a.time_limit_min * 60
    out = Path(a.out) / a.project; out.mkdir(parents=True, exist_ok=True)

    # ---- 1. data
    raw, versions = load_project(a.data, a.project)
    raw = add_history(raw)
    if 'process' in a.feature_sets:
        raw = add_process(raw, a.data, a.project)
    d = dedup(raw)
    report = {'project': a.project, 'versions': versions,
              'feature_sets': {fs: cols(fs) for fs in a.feature_sets},
              'counts': [describe(f'{a.project} all releases (raw)', raw['y'].values),
                         describe(f'{a.project} all releases (deduplicated)', d['y'].values)],
              'duplicates_removed': int(len(raw) - len(d)),
              'rows_with_conflicting_labels': int(d.duplicated(FEATURES, keep=False).sum())}
    base = report['counts'][1]['baseline_always_clean']
    report['baseline_warning'] = f'baseline {base:.3f} > 0.85: 89 % would NOT be an achievement' if base > .85 else None
    print(json.dumps(report['counts'], indent=1), '\nbaseline warning:', report['baseline_warning'], flush=True)

    # ---- 2. split: same rows for every feature set; the test part is not touched until step 4
    idx_tr, idx_te = train_test_split(np.arange(len(d)), test_size=.2, stratify=d['y'], random_state=SEED)
    ytr, yte = d['y'].values[idx_tr], d['y'].values[idx_te]
    Xtr = {fs: d.loc[idx_tr, cols(fs)].values.astype(float) for fs in a.feature_sets}
    report['split'] = {'train': describe('train 80 %', ytr), 'test': describe('test 20 %', yte)}

    # ---- 3a. single-model search
    budget = limit * 0.62 - (time.time() - t_start)
    jobs = [(fs, m, s, Xtr[fs], ytr) for fs in a.feature_sets for m in a.models for s in STRATEGIES]
    print(f'search: {len(jobs)} studies x <= {a.trials} trials, {budget / 60:.1f} min, {a.jobs} workers, GPU={GPU}', flush=True)
    t0 = time.time()
    trials, stopped = search(jobs, a.trials, budget, a.target, out, 'random', a.jobs)
    report['search'] = {'seconds': round(time.time() - t0, 1), 'n_trials': len(trials), 'stopped_early_by_target': stopped,
                        'gpu': dict(GPU),
                        'trials_per_study': {f'{fs}/{m}/{s}': int(n) for (fs, m, s), n in
                                             trials.groupby(['features', 'model', 'strategy']).size().items()}}

    # ---- 3b. stacking of the best pipeline of each model family, per feature set (same 10-fold CV)
    stack_rows, stack_members = [], {}
    for fs in a.feature_sets:
        t = trials[trials.features == fs]
        mem = []
        for m in a.models:
            b, p = best_of(t[t.model == m]); mem.append((m, b['strategy'], p))
        stack_members[fs] = mem
        t1 = time.time()
        sm = cv_eval(lambda yt: build_stack(mem, yt), Xtr[fs], ytr)
        stack_rows.append(trial_row('random', fs, 'STACK', '+'.join(f'{m}:{s}' for m, s, _ in mem), 0, sm,
                                    time.time() - t1, {'members': [[m, s, p] for m, s, p in mem]}))
        print(f'[stack {fs}] CV acc={sm["accuracy"]:.4f} F1={sm["f1_bug"]:.4f} AUC={sm["auc"]:.4f} '
              f'({time.time() - t1:.0f}s)', flush=True)
    trials = pd.concat([trials, pd.DataFrame(stack_rows)], ignore_index=True)
    summary = (trials.sort_values('cv_accuracy', ascending=False).groupby(['features', 'model', 'strategy']).head(1)
               .sort_values('cv_accuracy', ascending=False))
    summary.to_csv(out / 'best_per_study.csv', index=False)
    print(summary[['features', 'model', 'strategy', 'cv_accuracy', 'cv_acc_lower95', 'cv_f1_bug', 'cv_auc']]
          .head(20).to_string(index=False), flush=True)

    # ---- 4a. ONE test evaluation per feature set (best CV candidate, refit on the whole train part)
    report['best'], report['test_random_split'] = {}, {}
    for fs in a.feature_sets:
        b, p = best_of(trials[trials.features == fs])
        if b['model'] == 'STACK':
            est = build_stack(stack_members[fs], ytr)
        else:
            est = build(b['model'], b['strategy'], p, ytr)
        est.fit(Xtr[fs], ytr)
        Xte = d.loc[idx_te, cols(fs)].values.astype(float)        # test rows read here, after every choice
        res = test_once(est, float(b['threshold']), Xte, yte, f'stratified 20 % hold-out, {fs} features')
        res.update(top5(est, fs, Xte, yte))
        report['best'][fs] = {'model': b['model'], 'strategy': b['strategy'], 'params': p,
                              'cv': {k: float(b[k]) for k in ['cv_accuracy', 'cv_acc_lower95', 'cv_f1_bug',
                                                             'cv_precision_bug', 'cv_recall_bug', 'cv_auc', 'threshold']}}
        report['test_random_split'][fs] = res
        joblib.dump({'estimator': est, 'threshold': float(b['threshold']), 'input_columns': cols(fs), 'feature_set': fs,
                     'label': 'bug > 0', 'model': b['model'], 'strategy': b['strategy'], 'params': p},
                    out / f'model_{fs}.joblib')
        print(f'TEST random [{fs}] {b["model"]}/{b["strategy"]}:', json.dumps(res), flush=True)

    # ---- 4b. temporal test: older releases -> newest; best single family re-tuned on the older releases only
    old, new = versions[:-1], versions[-1]
    dold, dnew = dedup(raw[raw.version.isin(old)]), dedup(raw[raw.version == new])
    yo, yn = dold['y'].values, dnew['y'].values
    report['temporal'] = {'train_releases': old, 'test_release': new, 'train': describe('older releases', yo),
                          'test': describe(f'release {new}', yn), 'results': {}}
    remaining = max(240., limit - (time.time() - t_start) - 120)
    tjobs = []
    for fs in a.feature_sets:
        t = trials[(trials.features == fs) & (trials.model != 'STACK')]
        b, _ = best_of(t)
        tjobs.append((fs, b['model'], b['strategy'], dold[cols(fs)].values.astype(float), yo))
    t0 = time.time()
    ttrials, _ = search(tjobs, a.temporal_trials, remaining, 2.0, out, 'temporal', len(tjobs))
    for fs in a.feature_sets:
        b, p = best_of(ttrials[ttrials.features == fs])
        est = build(b['model'], b['strategy'], p, yo).fit(dold[cols(fs)].values.astype(float), yo)
        Xn = dnew[cols(fs)].values.astype(float)
        res = test_once(est, float(b['threshold']), Xn, yn, f'release {new} (trained on {", ".join(old)}), {fs} features')
        res.update(top5(est, fs, Xn, yn))
        report['temporal']['results'][fs] = {'model': b['model'], 'strategy': b['strategy'], 'params': p,
                                             'cv_accuracy': float(b['cv_accuracy']), 'test': res}
        joblib.dump({'estimator': est, 'threshold': float(b['threshold']), 'input_columns': cols(fs), 'feature_set': fs,
                     'model': b['model'], 'strategy': b['strategy'], 'params': p, 'trained_on': old},
                    out / f'model_temporal_{fs}.joblib')
        print(f'TEST temporal [{fs}] {b["model"]}/{b["strategy"]}:', json.dumps(res), flush=True)
    report['temporal']['seconds'] = round(time.time() - t0, 1)

    # ---- 5. outputs
    pd.concat([trials, ttrials], ignore_index=True).to_csv(out / 'trials.csv', index=False)
    report['total_seconds'] = round(time.time() - t_start, 1)
    report['environment'] = {'python': sys.version.split()[0], 'torch': torch.__version__,
                             'gpu_name': torch.cuda.get_device_name(0) if cuda else None, 'cpu_workers': a.jobs,
                             'gpu_used_for': {k: v for k, v in GPU.items()}}
    (out / 'final_metrics.json').write_text(json.dumps(report, indent=2, default=str), encoding='utf-8')
    print(f'done in {report["total_seconds"] / 60:.1f} min -> {out}', flush=True)


if __name__ == '__main__':
    main()

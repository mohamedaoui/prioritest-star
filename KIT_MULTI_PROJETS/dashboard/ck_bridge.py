"""Java source -> the 20 PROMISE metrics, using the open-source CK tool (github.com/mauricioaniche/ck).

PROMISE metrics were produced by ckjm on compiled BYTECODE, CK works on SOURCE code, so several metrics differ in
scale (loc counts bytecode instructions in PROMISE, wmc is the number of methods, lcom3 is in [0, 2], ...). The
conversion has two steps:
  1. raw_metrics(): CK output -> one raw value per PROMISE column, following the ckjm definitions;
  2. calibrate(): per-metric mapping log1p(promise) = a + b * log1p(raw), fitted by calibrate_ck.py on Apache Ant 1.7
     (CK run on the Ant 1.7 sources vs the PROMISE values of the same classes; no bug label is used).

Some metrics need the rest of the project (who uses this class, its parent's methods). For a single class they are
ESTIMATED and flagged: ca, noc (afferent / children), ic, cbm, mfa (need the parent class), and the afferent part of cbo.
"""
import json, re, shutil, subprocess, tempfile
from pathlib import Path
import javalang
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CK_JAR = HERE.parent / 'tools' / 'ck' / 'ck.jar'
CALIB = HERE / 'assets' / 'ck_calibration.json'
FEATURES = ['wmc', 'dit', 'noc', 'cbo', 'rfc', 'lcom', 'ca', 'ce', 'npm', 'lcom3', 'loc', 'dam', 'moa', 'mfa', 'cam',
            'ic', 'cbm', 'amc', 'max_cc', 'avg_cc']
# how each column is obtained for ONE class without its project
ORIGIN = {
    'wmc': 'CK : nombre de méthodes', 'dit': "CK : profondeur d'héritage", 'noc': 'estimée (dépend du projet)',
    'cbo': 'CK : couplage sortant + part entrante estimée', 'rfc': 'CK : méthodes + méthodes appelées',
    'lcom': 'CK : LCOM', 'ca': 'estimée (dépend du projet)', 'ce': 'CK : couplage sortant (fan-out)',
    'npm': 'CK : méthodes publiques', 'lcom3': 'CK : LCOM* (Henderson-Sellers)', 'loc': 'CK : lignes de code',
    'dam': 'CK : attributs privés ou protégés / attributs', 'moa': 'code : attributs de type « classe du projet »',
    'mfa': 'estimée (dépend de la classe parente)', 'cam': 'CK : types des paramètres des méthodes',
    'ic': 'estimée (dépend de la classe parente)', 'cbm': 'estimée (dépend de la classe parente)',
    'amc': 'CK : taille moyenne des méthodes', 'max_cc': 'CK : complexité cyclomatique max',
    'avg_cc': 'CK : complexité cyclomatique moyenne'}
PROJECT_DEPENDENT = ['noc', 'ca', 'ic', 'cbm', 'mfa']
PRIMITIVE = {'int', 'long', 'short', 'byte', 'char', 'boolean', 'float', 'double', 'String', 'Object', 'Integer',
             'Long', 'Boolean', 'Double', 'Float', 'Character', 'Short', 'Byte'}


# ------------------------------------------------------------------------------------------------ CK and parsing
def run_ck(src_dir, out_dir):
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(['java', '-jar', str(CK_JAR), str(src_dir), 'false', '0', 'false', str(out_dir) + '/'],
                       capture_output=True, text=True, timeout=300)
    if not (out_dir / 'class.csv').exists():
        raise RuntimeError(f'CK a échoué : {r.stderr[-500:]}')
    return pd.read_csv(out_dir / 'class.csv'), pd.read_csv(out_dir / 'method.csv')


TYPE_RE = re.compile(r'\b(class|interface|enum|record)\s+([A-Za-z_]\w*)(?:\s*<[^{]*?>)?(?:\s*\([^)]*\))?'
                     r'(?:\s+extends\s+([\w.]+))?')
FIELD_RE = re.compile(r'^\s*(?:(?:public|protected|private|static|final|transient|volatile)\s+)*'
                      r'([A-Z][\w.]*(?:<[^;=()]*>)?(?:\[\])*)\s+[a-zA-Z_]\w*\s*(?:=[^;]*)?;', re.M)


def strip_comments(code):
    code = re.sub(r'/\*.*?\*/', ' ', code, flags=re.S)
    code = re.sub(r'"""[\s\S]*?"""', '""', code)                  # text blocks
    code = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', code)
    return re.sub(r'//[^\n]*', '', code)


def parse_source_fallback(code):
    """Same output as parse_source, with regular expressions: for Java 14+ syntax (records, switch expressions, text
    blocks…) that javalang, limited to Java 8, cannot parse. CK itself reads modern Java."""
    clean = strip_comments(code)
    pkg = re.search(r'^\s*package\s+([\w.]+)\s*;', clean, re.M)
    pkg = pkg.group(1) + '.' if pkg else ''
    imports = {p.split('.')[-1]: p for p in re.findall(r'^\s*import\s+(?!static)([\w.]+)\s*;', clean, re.M)
               if not p.endswith('*')}
    m = TYPE_RE.search(clean)
    if not m:
        return {}
    # fields: declarations at depth 1 of the first type's body
    start = clean.find('{', m.end()); depth, body = 0, []
    for ch in clean[start:]:
        depth += ch == '{'; depth -= ch == '}'
        if depth == 1 and ch not in '{}':
            body.append(ch)
        elif depth == 1 and ch == '}':
            body.append('\n')
        if depth == 0:
            break
    fields = [t.split('<')[0].split('.')[-1] for t in FIELD_RE.findall(''.join(body))]
    ext = m.group(3).split('.')[-1] if m.group(3) else None
    return {pkg + m.group(2): {'extends': ext, 'field_types': fields, 'imports': imports, 'package': pkg.rstrip('.')}}


def records_to_classes(code):
    """CK 0.7 ignores Java records: rewrite `record P(int x, T y) {` as the equivalent final class (private final
    fields + one accessor per component), which has the same metrics."""
    def repl(m):
        comps = [c.strip() for c in re.split(r',(?![^<]*>)', m.group(3)) if c.strip()]
        decl = ''.join(f' private final {c};' for c in comps)
        acc = ''.join(f' public {c.rsplit(None, 1)[0]} {c.rsplit(None, 1)[1]}() {{ return {c.rsplit(None, 1)[1]}; }}'
                      for c in comps)
        return f'{m.group(1)}final class {m.group(2)} {m.group(4) or ""}{{{decl}{acc}'
    return re.sub(r'(\b(?:public\s+|protected\s+|private\s+|static\s+)*)record\s+(\w+)\s*\(([^)]*)\)\s*'
                  r'(implements\s+[^{]+)?\{', repl, code)


def parse_source(code):
    """{fully-qualified top-level type name: {'extends': str|None, 'field_types': [...]}} via javalang."""
    try:
        tree = javalang.parse.parse(code)
    except Exception:                                            # Java 14+ syntax: lighter parser
        return parse_source_fallback(code)
    pkg = tree.package.name + '.' if tree.package else ''
    imports = {i.path.split('.')[-1]: i.path for i in tree.imports if not i.wildcard}
    info = {}
    for t in tree.types:
        ext = getattr(t, 'extends', None)
        if isinstance(ext, list):                         # interfaces extend a list
            ext = ext[0] if ext else None
        fields = [f.type.name for f in getattr(t, 'fields', [])]
        info[pkg + t.name] = {'extends': ext.name if ext is not None else None, 'field_types': fields,
                              'imports': imports, 'package': pkg.rstrip('.')}
    return info


def param_types(sig):
    """'name/2[demo.Helper,int]' -> ['demo.Helper', 'int']"""
    m = re.search(r'\[(.*)\]$', str(sig))
    return [p.strip() for p in m.group(1).split(',')] if m and m.group(1).strip() else []


def is_project_type(name, info):
    """User-defined type (moa): not a primitive / wrapper / java.* or javax.* type."""
    base = name.split('<')[0].split('.')[-1]
    if base in PRIMITIVE:
        return False
    full = info['imports'].get(base, '')
    return not full.startswith(('java.', 'javax.'))


def raw_metrics(c, methods, info):
    """CK class row + its method rows + parsed source -> raw value of each PROMISE metric (ckjm definitions)."""
    n_m = int(c['totalMethodsQty'])
    cc = methods['wmc'].astype(float).values if len(methods) else np.array([0.])
    mloc = methods['loc'].astype(float).values if len(methods) else np.array([0.])
    ptypes = [set(param_types(s)) for s in methods['method']] if len(methods) else []
    allp = set().union(*ptypes) if ptypes else set()
    cam = sum(len(p) for p in ptypes) / (len(ptypes) * len(allp)) if ptypes and allp else 0.0
    nf = int(c['totalFieldsQty'])
    has_parent = bool(info and info.get('extends'))
    return {
        'wmc': n_m, 'dit': float(c['dit']), 'noc': float(c['noc']), 'cbo': float(c['cbo']),
        'rfc': n_m + float(c['rfc']), 'lcom': float(c['lcom']), 'ca': float(c['fanin']), 'ce': float(c['fanout']),
        'npm': float(c['publicMethodsQty']), 'lcom3': float(c['lcom*']) if pd.notna(c['lcom*']) else 0.0,
        'loc': float(c['loc']),
        'dam': (float(c['privateFieldsQty']) + float(c['protectedFieldsQty'])) / nf if nf else 0.0,
        'moa': float(sum(is_project_type(t, info) for t in info['field_types'])) if info else 0.0,
        'mfa': np.nan if has_parent else 0.0, 'cam': cam,
        'ic': np.nan if has_parent else 0.0, 'cbm': np.nan if has_parent else 0.0,
        'amc': float(np.mean(mloc)), 'max_cc': float(np.max(cc)), 'avg_cc': float(np.mean(cc)),
    }


# --------------------------------------------------------------------------------------------- calibration
def calibrate(raw, calib):
    """Apply the per-metric mapping fitted on Ant 1.7: promise ~ expm1(a + b * log1p(raw)) (or linear for ratios)."""
    out = {}
    for f in FEATURES:
        v = raw.get(f, np.nan); p = calib['map'].get(f)
        if v is None or (isinstance(v, float) and np.isnan(v)) or p is None:
            out[f] = v; continue
        if p['kind'] == 'log':
            out[f] = float(np.expm1(p['a'] + p['b'] * np.log1p(max(v, 0.0))))
        else:
            out[f] = float(p['a'] + p['b'] * v)
        lo, hi = p['range']
        out[f] = float(np.clip(out[f], lo, hi))
    return out


# ------------------------------------------------------------------------------------------ one class, end to end
def analyse_java(code, calib, medians):
    """Java source text -> (table of the 20 PROMISE metrics, class name). Raises ValueError on unparsable code."""
    code = code.lstrip('﻿').replace('\r\n', '\n')          # BOM (Windows editors) and CRLF
    if re.search(r'\brecord\s+\w+\s*\(', strip_comments(code)):
        code = records_to_classes(code)
    try:
        info_all = parse_source(code)
    except Exception as e:                                       # javalang syntax errors
        raise ValueError(f"Le code Java n'a pas pu être analysé : {type(e).__name__} {e}") from e
    if not info_all:
        raise ValueError('Aucune classe trouvée dans le code.')
    tmp = Path(tempfile.mkdtemp(prefix='ck_'))
    try:
        name = next(iter(info_all)); short = name.split('.')[-1]
        (tmp / 'src').mkdir(); (tmp / 'src' / f'{short}.java').write_text(code, encoding='utf-8')
        cls, meth = run_ck(tmp / 'src', tmp / 'out')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    cls = cls[cls['class'] == name] if (cls['class'] == name).any() else cls.head(1)
    if cls.empty:
        raise ValueError("CK n'a trouvé aucune classe dans ce code.")
    c = cls.iloc[0]; info = info_all.get(c['class'], next(iter(info_all.values())))
    raw = raw_metrics(c, meth[meth['class'] == c['class']], info)
    val = calibrate(raw, calib)
    has_parent = bool(info.get('extends'))
    rows = []
    for f in FEATURES:
        status = 'calculée'
        if f in ('ca', 'noc'):
            val[f] = medians['all'][f]; status = 'estimée'
        elif f in ('ic', 'cbm', 'mfa') and has_parent:
            val[f] = medians['with_parent'][f]; status = 'estimée'
        elif f == 'cbo':
            # CK only sees the outgoing coupling of a lone class; the calibration adds the typical incoming part
            status = 'partielle'
        elif f == 'dit' and has_parent:
            status = 'partielle'
        rows.append({'métrique': f, 'valeur': round(float(val[f]), 3), 'brut CK': raw[f], 'statut': status,
                     'origine': ORIGIN[f] if status != 'estimée' else
                     ('médiane des classes d\'Ant ayant une classe parente' if f in ('ic', 'cbm', 'mfa')
                      else "médiane des classes d'Ant")})
    return pd.DataFrame(rows), c['class'], info


def load_calibration():
    return json.loads(CALIB.read_text(encoding='utf-8'))

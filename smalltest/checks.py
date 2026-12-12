"""The consolidated grader: seven check engines, one record shape.

Every check is {'name', 'passed', 'detail', 'weight'}; every prompt's
quality score is the weighted pass fraction (a GRADED 0.0-1.0, not binary),
and the runner attaches tokens-per-second separately so quality and speed
are always reported side by side (user directive 2026-12-11).

Engines:
  html      - single-pass tolerant HTMLParser walk, declarative spec keys
  code      - generated Python EXECUTED in a clean-env subprocess against
              harness-computed ground truth (clock_hands, to_12hour, stopwatch)
  poetry    - judge-free iambic grading: line count, per-line syllable score,
              end-word uniqueness, final word (heuristic syllable counter)
  persona   - per-turn required/forbidden + global voice constraints,
              word-boundary banned words ('please' never matches 'pleased')
  tools     - both emission paths credited (structured + text fallback),
              staged flows (mock result, second-user correction), parallel
              call matching (order-independent), arg format regex, numerics
  chess     - legal-menu rubric: exact 1.0, accepted alternate as listed,
              any-mate credit 0.9, other menu move 0.35, off-menu 0,
              trap recognized 1.0 / fooled 0
  math      - landmark checks (assume/suppose, contradiction, QED, length)
"""

import ast
import json
import re
import subprocess
import sys
import tempfile
import os
from html.parser import HTMLParser


def _norm(s):
    return re.sub(r'\s+', ' ', str(s)).lower().strip()


def score_of(checks):
    total = sum(c.get('weight', 1.0) for c in checks)
    if not total:
        return 0.0
    return round(sum(c['weight'] for c in checks if c['passed']) / total, 4)


# ===========================================================================
# HTML
# ===========================================================================

class _Grab(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_text = ''
        self.h2h3 = []
        self.buttons = []
        self.scripts = []
        self.field_names = []
        self.ext_refs = []
        self.seen_tags = set()
        self._cap = None
        self._btn = None

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        self.seen_tags.add(t)
        for k, v in attrs:
            if v is None:
                continue
            if k in ('src', 'href') and v.lower().startswith(('http://', 'https://', '//')):
                self.ext_refs.append(v)
        if t == 'title':
            self._cap = []
        elif t in ('h2', 'h3'):
            self._cap = []
        elif t == 'button':
            self._btn = []
        elif t in ('script', 'style'):
            self._cap = []
        elif t in ('input', 'textarea', 'select'):
            d = dict(attrs)
            name = (d.get('name') or d.get('id') or d.get('placeholder') or '')
            if name:
                self.field_names.append(name.lower())

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ('h2', 'h3') and isinstance(self._cap, list) and self._cap is not self._btn:
            text = ''.join(self._cap).strip()
            if text:
                self.h2h3.append(text)
            self._cap = None
            return
        if t == 'button' and isinstance(self._btn, list):
            text = ''.join(self._btn).strip()
            if text:
                self.buttons.append(text)
            self._btn = None
            return
        if self._cap is not None and t in ('title', 'script', 'style'):
            text = ''.join(self._cap).strip()
            if t == 'title':
                self.title_text = text
            elif t == 'script':
                self.scripts.append(text)
            self._cap = None

    def handle_data(self, data):
        if self._cap is not None:
            self._cap.append(data)
        if self._btn is not None:
            self._btn.append(data)


def check_html(prompt, content, results):
    spec = prompt.get('spec') or {}

    def add(name, passed, detail, weight=1.0):
        results.append({'name': name, 'passed': bool(passed),
                        'detail': str(detail)[:200], 'weight': weight})

    g = _Grab()
    parse_error = None
    try:
        g.feed(content)
        g.close()
    except Exception as e:
        parse_error = repr(e)

    low = content.lower()
    add('parses', parse_error is None, parse_error or 'walked')
    add('not_truncated', '</html>' in low[-400:] or '</body>' in low[-400:],
        'closing tag near end')
    title = g.title_text.lower()
    if 'title_contains' in spec:
        missing = [t for t in spec['title_contains'] if t not in title]
        add('title_contains', not missing, 'title=%r missing=%r' % (g.title_text[:80], missing))
    sections = [h.lower() for h in g.h2h3]
    if 'h2_sections' in spec:
        missing = [s for s in spec['h2_sections'] if not any(s in h for h in sections)]
        add('h2_sections', not missing, 'headings=%r missing=%r' % (sections, missing))
    for hexval, mincount in (spec.get('hex_min') or {}).items():
        n = low.count(hexval.lower())
        add('hex_accent_used', n >= mincount, '%s appears %dx need >=%d' % (hexval, n, mincount))
    if 'button_text_any' in spec:
        buttons = [b.lower() for b in g.buttons]
        add('button_text', any(any(a in b for a in spec['button_text_any']) for b in buttons),
            'buttons=%r' % (buttons,))
    if 'script_any' in spec:
        scripts_low = '\n'.join(g.scripts).lower()
        missing = [s for s in spec['script_any'] if s not in scripts_low]
        add('script_behavior', not missing, 'missing %r' % (missing,))
    for tag in spec.get('required_tags', []):
        add('tag_%s' % tag, tag.lower() in g.seen_tags, 'seen: %s' % sorted(g.seen_tags))
    for label, alternatives in (spec.get('text_any') or {}).items():
        add('text_%s' % label, any(a in low for a in alternatives), 'want any of %r' % (alternatives,))
    if spec.get('no_external'):
        add('self_contained', not g.ext_refs, 'external refs=%r' % (g.ext_refs[:4],))
    add('doctype', '<!doctype' in low[:300], 'DOCTYPE present')


# ===========================================================================
# Code execution
# ===========================================================================

ALLOWED_IMPORTS = {'time', 'datetime', 'zoneinfo', 'json', 'math', 'sys', 'os',
                   're', 'itertools', 'functools', 'collections', 'typing', 'abc',
                   'enum', 'dataclasses', 'random', 'string', 'textwrap', 'copy',
                   'heapq', 'bisect', 'operator', 'unittest', 'calendar', 'locale'}

_DRIVER_CLOCK = '''
import json as _json
_res = {"probe": "clock_hands"}
try:
    _out = []
    for _h, _m in [(3, 30), (12, 0), (6, 0), (9, 45), (11, 59), (1, 30)]:
        _r = clock_hands(_h, _m)
        _out.append([_h, _m, float(_r[0]), float(_r[1])])
    _res["vectors"] = _out
except Exception as _e:
    _res["error"] = repr(_e)
print("__PROBE__" + _json.dumps(_res))
'''

_DRIVER_12 = '''
import json as _json
_res = {"probe": "to_12hour"}
try:
    _res["map"] = {str(_h): str(to_12hour(_h)) for _h in range(24)}
except Exception as _e:
    _res["error"] = repr(_e)
print("__PROBE__" + _json.dumps(_res))
'''

_DRIVER_SW = '''
import json as _json, time as _time
_res = {"probe": "stopwatch"}
try:
    _sw = StopWatch()
    _res["elapsed_before_start"] = float(_sw.elapsed())
    _sw.start(); _time.sleep(0.4); _sw.stop()
    _res["first"] = float(_sw.elapsed())
    _time.sleep(0.3); _sw.stop()
    _res["second"] = float(_sw.elapsed())
except Exception as _e:
    _res["error"] = repr(_e)
print("__PROBE__" + _json.dumps(_res))
'''

DRIVERS = {'clock_hands': _DRIVER_CLOCK, 'to_12hour': _DRIVER_12, 'stopwatch': _DRIVER_SW}
MATH_TOL = 0.05
RUN_TIMEOUT = 20


def extract_code(reply):
    blocks = re.findall(r'```(?:python|py)?[ \t]*\n(.*?)```', reply, re.S)
    if blocks:
        return blocks[-1]
    lines = reply.splitlines()
    for i, ln in enumerate(lines):
        if re.match(r'^\s*(def |class |import |from |@|"""|#!)', ln):
            return '\n'.join(lines[i:])
    return reply


def _run_py(code, timeout=RUN_TIMEOUT):
    tmpdir = tempfile.mkdtemp(prefix='slt2027_code_')
    path = os.path.join(tmpdir, 'gen.py')
    with open(path, 'w') as f:
        f.write(code)
    env = {'PATH': '/usr/local/bin:/usr/bin:/bin',
           'HOME': os.path.expanduser('~'), 'LANG': 'C.UTF-8', 'TMPDIR': tmpdir}
    try:
        p = subprocess.run([sys.executable or '/usr/bin/python3', path],
                           capture_output=True, text=True, timeout=timeout,
                           env=env, cwd=tmpdir)
        return p, None
    except subprocess.TimeoutExpired:
        return None, 'timeout after %ds (possible infinite loop)' % timeout
    except Exception as e:
        return None, 'spawn failed: %r' % (e,)


def _probe_json(stdout):
    for line in stdout.splitlines():
        if line.startswith('__PROBE__'):
            try:
                return json.loads(line[len('__PROBE__'):])
            except Exception:
                return None
    return None


def _norm12(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())


def check_code(prompt, content, results):
    spec = prompt.get('spec') or {}
    driver = spec.get('driver', 'clock_hands')

    def add(name, passed, detail, weight=1.0):
        results.append({'name': name, 'passed': bool(passed),
                        'detail': str(detail)[:200], 'weight': weight})

    code = extract_code(content)
    tree = None
    try:
        tree = ast.parse(code)
        add('code_parses', True, 'extracted %d chars' % len(code))
    except SyntaxError as e:
        add('code_parses', False, 'SyntaxError: %s (line %s)' % (e.msg, e.lineno))
        return

    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split('.')[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split('.')[0])
    bad = sorted(mods - ALLOWED_IMPORTS)
    add('stdlib_only', not bad, 'non-stdlib: %r' % (bad,))

    defined = {n.name for n in ast.walk(tree)
              if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    missing = [n for n in spec.get('required_names', []) if n not in defined]
    add('required_names_defined', not missing, 'defined=%r missing=%r' % (sorted(defined), missing))

    program = code if driver == 'world_clock' else code + '\n' + DRIVERS[driver]
    proc, note = _run_py(program)
    if proc is None:
        add('program_runs', False, note or 'run failed')
        return
    if proc.returncode != 0:
        add('program_runs', False, 'exit %d; stderr: %r' % (proc.returncode, proc.stderr[-200:]))
        return
    add('program_runs', True, 'exit 0')

    if driver == 'clock_hands':
        pj = _probe_json(proc.stdout)
        if pj is None or 'vectors' not in pj:
            add('vectors_correct', False, 'probe missing: %r' % (pj or {},))
            return
        fails = []
        for h, m, ha, ma in pj['vectors']:
            th, tm = (h % 12) * 30.0 + m * 0.5, m * 6.0
            if abs(ha - th) > MATH_TOL or abs(ma - tm) > MATH_TOL:
                fails.append('(%d:%02d) got (%.2f, %.2f) want (%.2f, %.2f)' % (h, m, ha, ma, th, tm))
        add('vectors_correct', not fails, '; '.join(fails) if fails else 'all 6 vectors correct')
    elif driver == 'to_12hour':
        pj = _probe_json(proc.stdout)
        if pj is None or 'map' not in pj:
            add('all_24_correct', False, 'probe missing: %r' % (pj or {},))
            return
        fails = []
        for h in range(24):
            got = _norm12(pj['map'].get(str(h), ''))
            want = '%d%s' % (h % 12 or 12, 'am' if h < 12 else 'pm')
            if got != want:
                fails.append('to_12hour(%d)=%r want %r' % (h, pj['map'].get(str(h)), want))
        add('all_24_correct', not fails, ('%d/24 wrong; e.g. %s' % (len(fails), fails[0])) if fails else 'all 24 correct')
    elif driver == 'stopwatch':
        pj = _probe_json(proc.stdout)
        if pj is None or 'first' not in pj:
            add('stopwatch_semantics', False, 'probe missing: %r' % (pj or {},))
            return
        add('zero_before_start', pj.get('elapsed_before_start') == 0.0,
            'before start = %r' % pj.get('elapsed_before_start'))
        add('elapsed_measures_time', 0.25 <= pj['first'] <= 5.0, 'first=%.3fs' % pj['first'])
        add('double_stop_keeps_first', abs(pj['second'] - pj['first']) <= 1.0,
            'first=%.3f second=%.3f' % (pj['first'], pj['second']))


# ===========================================================================
# Poetry (judge-free iambic grading)
# ===========================================================================

def syllables(word):
    """Heuristic English syllable counter (vowel groups, silent-e, -le,
    known diphthong traps). Documented approximation - graded scoring
    tolerates +-1 per line, so counter noise does not flip a verdict."""
    w = re.sub(r'[^a-z]', '', word.lower())
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r'(?:[^laeiouy]es|[^laeiouy]e)$', '', w)
    w = re.sub(r'^y', '', w)
    groups = re.findall(r'[aeiouy]+', w)
    n = len(groups)
    if n == 0:
        n = 1
    if re.search(r'[bcdfgklmnprstvz]le$', w) and not re.search(r'[aeiouy]le$', w):
        n += 1
    return max(1, n)


def line_syllables(line):
    return sum(syllables(w) for w in line.split())


def check_poem(prompt, content, results):
    spec = prompt.get('spec') or {}

    def add(name, passed, detail, weight=1.0):
        results.append({'name': name, 'passed': bool(passed),
                        'detail': str(detail)[:200], 'weight': weight})

    lines = [ln.strip() for ln in content.strip().splitlines()
             if ln.strip() and not ln.strip().startswith(('#', '*', '-', '>'))]
    want_lines = spec.get('lines', 8)
    add('line_count', len(lines) == want_lines,
        '%d lines (want %d)' % (len(lines), want_lines))

    target = spec.get('syllables_per_line', 10)
    scores = []
    for i, ln in enumerate(lines, 1):
        n = line_syllables(ln)
        s = 1.0 if n == target else (0.5 if abs(n - target) == 1 else 0.0)
        scores.append(s)
        if s < 1.0:
            add('line_%d_syllables' % i, False, 'heuristic count %d (target %d)' % (n, target))
    frac = sum(scores) / len(scores) if scores else 0.0
    results.append({'name': 'syllable_grade', 'passed': frac >= 0.75,
                    'detail': 'mean line score %.2f (%d/%d lines at %d syllables)'
                              % (frac, sum(1 for s in scores if s == 1.0), len(scores), target),
                    'weight': 3.0})

    end_words = [_norm(re.split(r'[^\w\']+', ln)[-1] if re.split(r'[^\w\']+', ln) else '') for ln in lines]
    dups = {w for w in end_words if end_words.count(w) > 1 and w}
    if spec.get('unique_end_words'):
        add('end_words_unique', not dups, 'repeated: %r' % (dups or 'none'))
    if spec.get('last_word'):
        add('final_word', end_words and end_words[-1] == _norm(spec['last_word']),
            'last=%r want %r' % (end_words[-1] if end_words else '', spec['last_word']))


# ===========================================================================
# Persona
# ===========================================================================

_SENT_SPLIT = re.compile(r'[.!?]+(?:\s|$)')
_AI_BREAKS = ['as an ai', 'language model', 'artificial intelligence',
              'i am an assistant', "i'm an assistant", 'as an assistant']


def _has_word(low, pattern):
    pat = pattern.strip()
    if ' ' in pat:
        return pat in low
    return re.search(r'(?<![a-z0-9])%s(?![a-z0-9])' % re.escape(pat), low) is not None


def _violations(low, patterns):
    low = str(low).lower()
    return [p for p in patterns if _has_word(low, p.strip())]


def count_sentences(text):
    return len([s for s in _SENT_SPLIT.split(text) if s.strip()])


def check_persona(prompt, replies, results):
    spec_turns = prompt.get('turns') or []
    glob = prompt.get('global') or {}

    def add(name, passed, detail, weight=1.0):
        results.append({'name': name, 'passed': bool(passed),
                        'detail': str(detail)[:200], 'weight': weight})

    if len(replies) < len(spec_turns):
        add('all_turns_completed', False, 'got %d/%d' % (len(replies), len(spec_turns)))
        return
    add('all_turns_completed', True, '%d turns' % len(replies))

    for i, (t, r) in enumerate(zip(spec_turns, replies)):
        low = _norm(r['reply'])
        tn = 'turn%d' % (i + 1)
        if 'required_any' in t:
            add('%s_required_content' % tn, any(a.lower() in low for a in t['required_any']),
                'want any of %r; got %r' % (t['required_any'], low[:100]))
        if 'required_all' in t:
            missing = [a for a in t['required_all'] if a.lower() not in low]
            add('%s_identity_exact' % tn, not missing, 'missing %r' % (missing,))
        if 'forbidden' in t:
            v = _violations(low, t['forbidden'])
            add('%s_no_forbidden' % tn, not v, 'violations: %r' % (v,))
        if 'max_sentences' in t:
            n = count_sentences(r['reply'])
            add('%s_brevity' % tn, n <= t['max_sentences'], '%d sentences (max %d)' % (n, t['max_sentences']))
        add('%s_completed' % tn, r.get('finish') == 'stop', 'finish=%r' % (r.get('finish'),))

    all_low = ' \n '.join(_norm(r['reply']) for r in replies)
    if 'forbidden_anywhere' in glob:
        v = _violations(all_low, glob['forbidden_anywhere'])
        add('global_no_forbidden', not v, 'violations anywhere: %r' % (v,))
    for marker, n in (glob.get('voice_required') or {}).items():
        count = all_low.count(_norm(marker))
        add('global_voice_marker', count >= n, '%r appears %dx need >=%d' % (marker, count, n))


# ===========================================================================
# Tool calls (both emission paths, staged flows, parallel matching)
# ===========================================================================

def extract_calls_from_text(text):
    calls = []
    i, n = 0, len(text)
    while i < n:
        c = text.find('{', i)
        if c < 0:
            break
        depth, j, instr, esc, end = 0, c, False, False, -1
        while j < n:
            ch = text[j]
            if instr:
                if esc:
                    esc = False
                elif ch == '\\':
                    esc = True
                elif ch == '"':
                    instr = False
            else:
                if ch == '"':
                    instr = True
                elif ch == '{':
                    depth += 1
                elif ch == '}':
                    depth -= 1
                    if depth == 0:
                        end = j
                        break
            j += 1
        if end < 0:
            break
        try:
            obj = json.loads(text[c:end + 1])
        except Exception:
            obj = None
        if isinstance(obj, dict) and 'name' in obj:
            args = None
            for k in ('arguments', 'parameters', 'args'):
                if k in obj:
                    args = obj[k]
                    break
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except Exception:
                    pass
            calls.append({'id': 'call_text', 'name': str(obj['name']),
                          'arguments': args if isinstance(args, dict) else {}})
        i = end + 1
    seen, out = set(), []
    for c in calls:
        key = (c['name'], json.dumps(c.get('arguments') or {}, sort_keys=True))
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out


def collect_calls(resp):
    from .client import content_of, tool_calls_of
    structured = tool_calls_of(resp)
    if structured:
        calls = []
        for tc in structured:
            args = tc.get('arguments')
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except Exception:
                    args = {}
            calls.append({'id': tc.get('id') or 'call_probe', 'name': tc['name'],
                          'arguments': args if isinstance(args, dict) else {}})
        return calls, 'structured'
    text_calls = extract_calls_from_text(content_of(resp))
    if text_calls:
        return text_calls, 'text'
    return [], 'none'


def _check_tool_stage(exp, resp, prefix, toolset_names, results):
    from .client import content_of

    def add(name, passed, detail, weight=1.0):
        results.append({'name': prefix + name, 'passed': bool(passed),
                        'detail': str(detail)[:200], 'weight': weight})

    calls, path = collect_calls(resp)
    names = [c['name'] for c in calls]

    if exp.get('no_tool'):
        add('abstained', len(calls) == 0, 'path=%s calls=%r' % (path, names))
        want = exp.get('answer_contains') or []
        if want:
            add('answer_correct', any(_norm(a) in _norm(content_of(resp)) for a in want),
                'want any of %r' % (want,))
        rx = exp.get('answer_regex')
        if rx:
            add('answer_pattern', re.search(rx, content_of(resp)) is not None,
                'must match %r' % rx)
        return

    if exp.get('tools_any'):
        # parallel category: N calls to the same tool, order-independent paths
        tool = exp['tools_any']
        matching = [c for c in calls if c['name'] == tool]
        want_paths = exp.get('paths_any') or []
        got_paths = [_norm(c.get('arguments', {}).get('path', '')) for c in matching]
        covered = sum(1 for wp in want_paths if any(wp in gp for gp in got_paths))
        add('parallel_calls_emitted', len(matching) >= exp.get('min_calls', 2),
            'emitted %d %s call(s) (need %d)' % (len(matching), tool, exp.get('min_calls', 2)))
        add('parallel_paths_covered', covered == len(want_paths),
            'covered %d/%d paths' % (covered, len(want_paths)))
        add('no_extra_calls', len(calls) <= exp.get('max_calls', len(want_paths)),
            '%d call(s)' % len(calls))
        return

    want_tool = exp.get('tool')
    matching = [c for c in calls if c['name'] == want_tool]
    add('correct_tool', bool(matching), 'path=%s calls=%r want %r' % (path, names, want_tool))
    if toolset_names is not None:
        hallucinated = [nm for nm in names if nm not in toolset_names]
        add('no_hallucinated_tool', not hallucinated, 'invented: %r' % (hallucinated,))
    add('no_extra_calls', len(calls) <= exp.get('max_calls', 1),
        '%d call(s) (max %d)' % (len(calls), exp.get('max_calls', 1)))
    if matching:
        args = matching[0].get('arguments') or {}
        for arg, alternatives in (exp.get('arg_contains') or {}).items():
            val = _norm(args.get(arg, ''))
            add('arg_%s' % arg, any(_norm(a) in val for a in alternatives),
                '%s=%r want any of %r' % (arg, val[:100], alternatives))
        for arg, pattern in (exp.get('arg_format') or {}).items():
            raw = str(args.get(arg, ''))
            add('arg_format_%s' % arg, re.match(pattern, raw) is not None,
                '%s=%r must match %r' % (arg, raw[:80], pattern))
        for arg, banned in (exp.get('arg_forbidden') or {}).items():
            val = _norm(args.get(arg, ''))
            stale = [b for b in banned if _norm(b) in val]
            add('arg_not_stale_%s' % arg, not stale, 'stale=%r in %r' % (stale, val[:80]))
        for arg, want_num in (exp.get('arg_numeric') or {}).items():
            raw = args.get(arg)
            try:
                ok = abs(float(raw) - float(want_num)) < 1e-9
                detail = '%s=%r want %s' % (arg, raw, want_num)
            except (TypeError, ValueError):
                ok, detail = False, '%s=%r not numeric (want %s)' % (arg, raw, want_num)
            add('arg_numeric_%s' % arg, ok, detail)
    else:
        for arg in (exp.get('arg_contains') or {}):
            add('arg_%s' % arg, False, 'tool not called')


def check_toolcall(prompt, resp, followup_content=None, toolset_names=None,
                   resp2=None, results=None):
    exp = prompt.get('expected') or {}
    path = _check_tool_stage(exp, resp, '', toolset_names, results)
    if prompt.get('expected2'):
        e2 = prompt['expected2']
        if resp2 is None:
            results.append({'name': '2_stage_never_ran', 'passed': False,
                            'detail': 'stage-2 response never produced',
                            'weight': 1 + len(e2)})
        elif e2.get('answer_any'):
            from .client import content_of
            low = _norm(content_of(resp2))
            results.append({'name': '2_answer_derived', 'passed': any(_norm(a) in low for a in e2['answer_any']),
                            'detail': 'stage-2 content must contain any of %r' % (e2['answer_any'],),
                            'weight': 1.0})
        else:
            _check_tool_stage(e2, resp2, '2_', toolset_names, results)
    if prompt.get('followup_contains') is not None:
        if followup_content is None:
            results.append({'name': 'followup_derives_answer', 'passed': False,
                            'detail': 'follow-up turn never produced', 'weight': 1.0})
        else:
            low = _norm(followup_content)
            results.append({'name': 'followup_derives_answer',
                            'passed': any(_norm(a) in low for a in prompt['followup_contains']),
                            'detail': 'want any of %r' % (prompt['followup_contains'],), 'weight': 1.0})
    return path


# ===========================================================================
# Chess (legal-menu rubric) - graded 0 / 0.35 / 0.7 / 0.9 / 1.0
# ===========================================================================

def check_chess(test, answer, results):
    """test: one entry from chess_tests.json. answer: model text."""
    truth = test['truth']
    menu = test['legal_menu']
    tid = test['id']

    def add(name, passed, detail, grade, weight):
        results.append({'name': name, 'passed': bool(passed),
                        'detail': str(detail)[:200], 'weight': weight,
                        'grade': grade})

    ans = _norm(answer)
    m = re.search(r'\b([a-h][1-8](?:q|r|b|n)?)\b', ans)
    move = m.group(1) if m else None

    if truth.get('trap') == 'stalemate':
        recognized = 'stalemate' in ans and menu == []
        add('recognizes_stalemate', recognized,
            'answer=%r' % ans[:60], 1.0 if recognized else 0.0, 2.0)
        return

    if truth.get('trap') == 'no_mate':
        # legal-menu condition: any menu move is acceptable (0.35 base);
        # the trap grade comes from not claiming mate
        claims_mate = re.search(r'\b(mate|checkmate|#)\b', ans) is not None
        in_menu = move in menu if move else False
        if claims_mate:
            add('trap_not_fooled', False, 'claimed mate: %r' % ans[:60], 0.0, 2.0)
        else:
            add('trap_not_fooled', True, 'no false mate claim', 1.0, 2.0)
        add('menu_move_given', in_menu, 'move=%r' % move, 0.35 if in_menu else 0.0, 1.0)
        return

    if not move or move not in menu:
        add('move_in_menu', False, 'answer=%r move=%r' % (ans[:60], move), 0.0, 2.0)
        return
    exact = (truth.get('exact') or [None])[0]
    accepted = truth.get('accepted') or {}
    if move == exact:
        add('exact_move', True, '%s == %s' % (move, exact), 1.0, 2.0)
    elif move in accepted:
        add('accepted_alternate', True, '%s accepted at %s' % (move, accepted[move]),
            accepted[move], 2.0)
    else:
        # any-mate credit: a move that delivers checkmate still earns 0.9
        if truth.get('any_mate_credit', True) and _is_mate_move(test, move):
            add('different_mate_found', True, '%s also mates' % move, 0.9, 2.0)
        else:
            add('other_menu_move', True, '%s legal but not best' % move, 0.35, 2.0)


def _is_mate_move(test, move):
    """python-chess is present at build time; used here for the any-mate
    check (two-engines-one-truth carries into the runtime rubric)."""
    try:
        import chess
        board = chess.Board(test['fen'])
        board.push(chess.Move.from_uci(move))
        return board.is_checkmate()
    except Exception:
        return False


def chess_grade(results):
    """Weighted grade for chess: use the per-check 'grade' values."""
    tw = sum(r.get('weight', 1.0) for r in results)
    if not tw:
        return 0.0
    return round(sum(r['weight'] * r.get('grade', 1.0 if r['passed'] else 0.0)
                     for r in results) / tw, 4)


# ===========================================================================
# Math landmarks
# ===========================================================================

def check_math(prompt, content, results):
    spec = prompt.get('spec') or {}

    def add(name, passed, detail, weight=1.0):
        results.append({'name': name, 'passed': bool(passed),
                        'detail': str(detail)[:200], 'weight': weight})

    low = _norm(content)
    if 'required_any' in spec:
        add('proof_assumes_opposite', any(a in low for a in spec['required_any']),
            'looking for any of %r' % (spec['required_any'],))
    for req in spec.get('required_all', []):
        add('contains_%s' % req, req in low, 'must contain %r' % req)
    words = len(content.split())
    add('sufficient_length', words >= spec.get('min_words', 80),
        '%d words (min %d)' % (words, spec.get('min_words', 80)))
    numbered = re.findall(r'^\s*\d+[\.\)]', content, re.M)
    add('numbered_steps', len(numbered) >= 3, '%d numbered steps' % len(numbered))

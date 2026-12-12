"""llama-server lifecycle - the validated launch pattern (systemd-run
scope wrap with D-Bus env, /props readiness, MTP flags, GPU release wait,
nextn probe). Ported from practical-llm-probe."""

import os
import re
import signal
import subprocess
import time

SERVER = os.path.expanduser('~/llama.cpp/build/bin/llama-server')


def build_tag():
    try:
        out = subprocess.run([SERVER, '--version'], capture_output=True,
                             text=True, timeout=20,
                             env={'PATH': '/usr/local/bin:/usr/bin:/bin',
                                  'HOME': os.path.expanduser('~')})
        m = re.search(r'version: .*\(build (\d+), commit ([0-9a-f]+)\)',
                      out.stdout + out.stderr)
        if m:
            return 'llama.cpp build %s commit %s' % (m.group(1), m.group(2))
    except Exception:
        pass
    return 'llama.cpp <unknown build>'


def memavail_mb():
    for line in open('/proc/meminfo'):
        if line.startswith('MemAvailable'):
            return int(line.split()[1]) // 1024
    return 0


def build_argv(entry, port):
    argv = [SERVER,
            '-m', os.path.expanduser(entry['file']),
            '--alias', entry['name'],
            '--host', '127.0.0.1', '--port', str(port),
            '-ngl', '99', '--fit', 'off',
            '-c', str(entry.get('ctx', 16384)),
            '-fa', 'on', '-t', '6', '-np', '1', '--jinja']
    kv = entry.get('kv', 'q8_0')
    if kv != 'f16':
        argv += ['-ctk', kv, '-ctv', kv]
    mtp = entry.get('mtp')
    if mtp:
        argv += ['--spec-type', 'draft-mtp', '--spec-draft-n-max', '3']
        if isinstance(mtp, dict) and mtp.get('type') == 'draft':
            argv += ['--model-draft', os.path.expanduser(mtp['draft_file'])]
    argv += [str(a) for a in entry.get('extra_args', [])]
    return argv


_LOGF = {}          # pid -> open log file (fd hygiene without dynamic attrs)


def launch(entry, port):
    uid = os.getuid()
    env = {'PATH': '/usr/local/bin:/usr/bin:/bin',
           'HOME': os.path.expanduser('~'),
           'XDG_RUNTIME_DIR': '/run/user/%d' % uid,
           'DBUS_SESSION_BUS_ADDRESS': 'unix:path=/run/user/%d/bus' % uid,
           'GGML_CUDA_ENABLE_UNIFIED_MEMORY': '1',
           'GGML_CUDA_NO_PINNED': '1'}
    os.makedirs('/tmp/slt2027_logs', exist_ok=True)
    log_path = '/tmp/slt2027_logs/%s.log' % entry['name']
    logf = open(log_path, 'w')
    unit = 'slt2027-' + ''.join(c if c.isalnum() else '-'
                                for c in entry['name'])
    argv = (['systemd-run', '--user', '--scope', '--unit=%s' % unit]
            + build_argv(entry, port))
    proc = subprocess.Popen(argv, env=env, stdout=logf,
                            stderr=subprocess.STDOUT, start_new_session=True)
    _LOGF[proc.pid] = logf
    return proc, log_path


def wait_ready(client, proc, log_path, timeout=600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            return {'ready': False, 'error': 'server exited during load',
                    'log_tail': open(log_path, errors='replace').read()[-1500:]}
        try:
            props = client.get('/props', timeout=10)
            n_ctx = (props.get('default_generation_settings') or {}).get('n_ctx')
            log = open(log_path, errors='replace').read()
            return {'ready': True, 'n_ctx': n_ctx,
                    'alloc_failures': log.count('failed to allocate')}
        except Exception:
            time.sleep(3)
    return {'ready': False, 'error': 'load timeout after %ds' % timeout,
            'log_tail': open(log_path, errors='replace').read()[-1500:]}


def kill_server(proc):
    f = _LOGF.pop(proc.pid, None)
    if f:
        try:
            f.close()
        except Exception:
            pass
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except Exception:
        pass
    try:
        proc.wait(timeout=25)
    except Exception:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except Exception:
            pass


def wait_gpu_release(min_s=15, max_s=120):
    time.sleep(min_s)
    last = memavail_mb()
    stable = 0
    t0 = time.time()
    while time.time() - t0 < (max_s - min_s):
        time.sleep(5)
        now = memavail_mb()
        if now <= last + 8:
            stable += 1
            if stable >= 2:
                return
        else:
            stable = 0
        last = now

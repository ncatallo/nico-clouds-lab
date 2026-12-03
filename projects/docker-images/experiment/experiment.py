#!/usr/bin/env python3
"""Local Docker evidence. No external API, no push, no global cleanup."""
import argparse
import concurrent.futures
import hashlib
import io
import json
import platform
import re
import shutil
import statistics
import subprocess
import tarfile
import time
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CODE = ROOT.parent
TOKEN = b'FAKE_DEMO_TOKEN_NOT_A_REAL_SECRET'


def summarize(values):
    return {'n': len(values), 'median': statistics.median(values),
            'minimum': min(values), 'maximum': max(values)}


def module_step_cached(log):
    return bool(re.search(r'#(\d+) \[.*?\] RUN go mod download\n#\1 CACHED', log))


def token_layers(archive):
    found = []
    with tarfile.open(archive) as outer:
        manifest = json.load(outer.extractfile('manifest.json'))
        for layer in manifest[0]['Layers']:
            with tarfile.open(fileobj=io.BytesIO(outer.extractfile(layer).read()), mode='r:*') as inner:
                for member in inner:
                    if member.isfile() and member.size < 1024 * 1024:
                        if TOKEN in inner.extractfile(member).read():
                            found.append({'layer': layer, 'path': member.name})
    return found


class Lab:
    def __init__(self, repeat):
        self.repeat = repeat
        self.run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        self.out = ROOT / 'results' / self.run_id
        self.work = Path(tempfile.mkdtemp(prefix='nico-imglab-' + self.run_id + '-'))
        self.out.mkdir(parents=True)
        self.number = 0
        self.containers = set()
        self.report = {'created_at_utc': datetime.now(timezone.utc).isoformat(),
                       'run_id': self.run_id, 'repeat': repeat,
                       'host': {'system': platform.system(), 'machine': platform.machine()},
                       'errors': [], 'bases': {}, 'sizes': {}, 'cache': [], 'shutdown': []}

    def run(self, args, timeout=30, check=True):
        self.number += 1
        start = time.perf_counter()
        p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, timeout=timeout)
        duration = time.perf_counter() - start
        filename = f'{self.number:03d}-{args[0].split("/")[-1]}.log'
        self.out.joinpath(filename).write_text(p.stdout)
        record = {'argv': [str(a).replace(str(CODE), '<code>').replace(str(self.work), '<work>') for a in args],
                  'duration_s': duration, 'exit_code': p.returncode, 'log': filename}
        with self.out.joinpath('commands.jsonl').open('a') as f:
            f.write(json.dumps(record) + '\n')
        if check and p.returncode:
            raise RuntimeError(f'Command failed ({filename}): {p.stdout[-1600:]}')
        return p.stdout, duration, filename

    def docker(self, *args, **kw):
        return self.run(['docker', *map(str, args)], **kw)

    def tag(self, name):
        return f'nico-imglab:{self.run_id.lower()}-{name}'

    def build(self, context, dockerfile, name, extra=()):
        tag = self.tag(name)
        # Docker cannot read AppleDouble xattrs from some external Mac volumes.
        local_df = self.work / ('build-' + name + '.Dockerfile')
        local_df.write_text(Path(dockerfile).read_text())
        text, duration, logfile = self.docker('build', '--progress=plain', '--provenance=false',
                         *extra, '-f', local_df, '-t', tag, context, timeout=300)
        return tag, {'duration_s': duration, 'log': logfile,
                     'modules_cached': module_step_cached(text)}

    def context(self, name, ignore=True):
        path = self.work / name
        shutil.copytree(CODE / 'app', path, ignore=shutil.ignore_patterns('._*', '.dockerignore'))
        (path / '.env').write_bytes(TOKEN + b'\n')
        (path / 'debug.log').write_text('Synthetic debug log; no user data.\n' * 2000)
        if ignore:
            shutil.copy(CODE / 'app' / '.dockerignore', path / '.dockerignore')
        return path

    def start(self, image):
        cid = self.docker('run', '-d', '-p', '127.0.0.1::8080', image)[0].strip()
        self.containers.add(cid)
        port = self.docker('port', cid, '8080/tcp')[0].strip().rsplit(':', 1)[1]
        url = f'http://127.0.0.1:{port}'
        for _ in range(100):
            try:
                with urllib.request.urlopen(url, timeout=.5) as r:
                    body = r.read().decode()
                return cid, url, body
            except (OSError, TimeoutError):
                time.sleep(.05)
        raise RuntimeError(f'Container not ready: {cid}')

    def remove(self, cid):
        self.docker('rm', '-f', cid, check=False)
        self.containers.discard(cid)

    def prove_image(self, name, image, build):
        inspect = json.loads(self.docker('image', 'inspect', image, '--format', '{{json .}}')[0])
        cid, url, body = self.start(image)
        try:
            identity = json.load(urllib.request.urlopen(url + '/identity', timeout=2))
            binary = self.out / f'{name}-server'
            self.docker('cp', f'{cid}:/server', binary)
            digest = hashlib.sha256(binary.read_bytes()).hexdigest()
            binary_size = binary.stat().st_size
            binary.unlink()  # hash and size are enough; rebuilt from source
        finally:
            self.remove(cid)
        assert body == 'Nico Clouds : meme serveur, autre image.\n', body
        env_check = None
        if name in {'naive', 'ignored', 'ordered'}:
            check = 'test -f /app/.env' if name == 'naive' else 'test ! -f /app/.env'
            self.docker('run', '--rm', '--entrypoint', '/bin/sh', image, '-c', check)
            env_check = {'file_present': name == 'naive', 'exit_code': 0}
        self.report['sizes'][name] = {'image': image, 'bytes': inspect['Size'],
              'image_id': inspect['Id'], 'platform': inspect['Os'] + '/' + inspect['Architecture'],
              'binary_sha256': digest, 'binary_bytes': binary_size,
              'http_body': body, 'identity': identity, 'environment_file_check': env_check, 'build': build}
        self.docker('history', '--no-trunc', image)

    def archive_proof(self, image, name):
        archive = self.work / f'{name}.tar'
        self.docker('save', '-o', archive, image, timeout=90)
        found = token_layers(archive)
        archive.unlink()
        return found

    def execute(self):
        print('Environment and pinned bases', flush=True)
        self.report['docker'] = json.loads(self.docker('version', '--format', '{{json .}}')[0])
        for name, image in [('go', 'golang:1.26-bookworm'),
                            ('debian', 'debian:bookworm-slim'), ('alpine', 'alpine:3.24')]:
            p = self.docker('image', 'inspect', image, '--format', '{{json .RepoDigests}}', check=False)
            if not p[0].startswith('['):
                self.docker('pull', image, timeout=300)
                p = self.docker('image', 'inspect', image, '--format', '{{json .RepoDigests}}')
            self.report['bases'][name] = json.loads(p[0])[0]
        go = self.report['bases']['go']
        self.report['go_version'] = self.docker('run', '--rm', go, 'go', 'version')[0].strip()
        self.docker('run', '--rm', '-v', f'{CODE / "app"}:/src', '-w', '/src',
                    go, 'go', 'mod', 'tidy', timeout=120)
        self.report['source_hashes'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                      for p in (CODE / 'app').iterdir() if p.is_file() and not p.name.startswith('._')}
        arg = ('--build-arg', f'GO_BASE={go}')
        print('Real images: full base, ignore, ordered, Debian, Alpine, scratch', flush=True)
        contexts = {'naive': self.context('naive', False), 'ordered': self.context('ordered')}
        naive, b = self.build(contexts['naive'], CODE / 'Dockerfile.naive', 'naive', arg)
        self.prove_image('naive', naive, b)
        ignored = self.context('ignored')
        image, b = self.build(ignored, CODE / 'Dockerfile.naive', 'ignored', arg)
        self.prove_image('ignored', image, b)
        image, b = self.build(contexts['ordered'], CODE / 'Dockerfile.ordered', 'ordered', arg)
        self.prove_image('ordered', image, b)
        build_text = (CODE / 'Dockerfile').read_text()
        variants = {'debian': self.report['bases']['debian'],
                    'alpine': self.report['bases']['alpine'], 'scratch': 'scratch'}
        images = {}
        for name, base in variants.items():
            path = self.work / f'Dockerfile.{name}'
            path.write_text(build_text.replace('FROM scratch', f'FROM {base}'))
            image, b = self.build(contexts['ordered'], path, name, arg)
            images[name] = image
            self.prove_image(name, image, b)
        hashes = {x['binary_sha256'] for x in self.report['sizes'].values()}
        assert len(hashes) == 1, 'Not the same binary across variants'
        assert self.report['sizes']['scratch']['identity']['uid'] == 65532
        assert not self.report['sizes']['scratch']['identity']['root_write_allowed']
        assert self.report['sizes']['naive']['identity']['uid'] == 0

        print('Layer deletion and BuildKit secret mounts (fake token)', flush=True)
        layers = self.work / 'layers'
        layers.mkdir()
        (layers / 'fake-token.txt').write_bytes(TOKEN)
        for name, instructions in [
            ('deleted', 'COPY fake-token.txt /fake-token.txt\nRUN rm /fake-token.txt\n'),
            ('secret', 'RUN --mount=type=secret,id=demo,required=true test -s /run/secrets/demo\n')]:
            df = self.work / f'Dockerfile.{name}'
            df.write_text(f'FROM {self.report["bases"]["alpine"]}\n' + instructions)
            extra = ('--secret', f'id=demo,src={layers / "fake-token.txt"}') if name == 'secret' else ()
            image, b = self.build(layers, df, name, extra)
            self.docker('run', '--rm', image, 'sh', '-c',
                        'test ! -f /fake-token.txt && test ! -f /run/secrets/demo')
            self.report[name] = {'build': b, 'visible_file_absent': True,
                                'token_layers': self.archive_proof(image, name)}
        assert self.report['deleted']['token_layers'], 'Expected token in old layer'
        assert not self.report['secret']['token_layers'], 'Secret leaked into image'

        print('APT: real install, cleanup later versus same RUN', flush=True)
        aptctx = self.work / 'apt'
        aptctx.mkdir()
        for name, cmds in [('apt-later', 'RUN apt-get update\nRUN apt-get install -y --no-install-recommends ca-certificates\nRUN rm -rf /var/lib/apt/lists/*\n'),
                           ('apt-same', 'RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*\n')]:
            df = self.work / f'Dockerfile.{name}'
            df.write_text('FROM ' + self.report['bases']['debian'] + '\n' + cmds)
            image, b = self.build(aptctx, df, name)
            size = int(self.docker('image', 'inspect', image, '--format', '{{.Size}}')[0])
            self.report[name] = {'bytes': size, 'build': b}

        print(f'Warm source-change builds: {self.repeat} per candidate, alternating order', flush=True)
        # Both candidates receive the same ignore file for this comparison.
        for ctx in contexts.values():
            shutil.copy(CODE / 'app' / '.dockerignore', ctx / '.dockerignore')
        for name in contexts:
            self.build(contexts[name], CODE / f'Dockerfile.{name if name == "ordered" else "naive"}', 'warm-' + name, arg)
        for index in range(self.repeat):
            for ctx in contexts.values():
                (ctx / 'main.go').write_text((CODE / 'app' / 'main.go').read_text() + f'\n// revision {index}\n')
            for name in (['naive', 'ordered'] if index % 2 == 0 else ['ordered', 'naive']):
                _, b = self.build(contexts[name], CODE / f'Dockerfile.{name}', 'cache-' + name, arg)
                self.report['cache'].append({'index': index + 1, 'variant': name, **b})
                print(f'  {name} {index+1}: {b["duration_s"]:.2f}s, module cache={b["modules_cached"]}', flush=True)
        assert all(r['modules_cached'] == (r['variant'] == 'ordered') for r in self.report['cache'])

        print('Stop: shell wrapper versus direct exec, same server with SIGTERM handler', flush=True)
        # Both use Debian + the identical binary; only CMD changes.
        shutdown_base = f'FROM {images["debian"]}\nUSER 65532:65532\n'
        for name, command in [('shell', 'CMD ["/bin/sh", "-c", "/server & wait"]\n'),
                              ('exec', 'CMD ["/server"]\n')]:
            df = self.work / f'Dockerfile.stop-{name}'
            df.write_text(shutdown_base + command)
            image, _ = self.build(aptctx, df, 'stop-' + name)
            images['stop-' + name] = image
        for index in range(self.repeat):
            for name in (['shell', 'exec'] if index % 2 == 0 else ['exec', 'shell']):
                cid, url, _ = self.start(images['stop-' + name])
                try:
                    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                        def slow_request():
                            with urllib.request.urlopen(url + '/slow', timeout=8) as r:
                                return r.read().decode()
                        response = pool.submit(slow_request)
                        for _ in range(80):
                            if 'SLOW_STARTED' in self.docker('logs', cid)[0]:
                                break
                            time.sleep(.025)
                        else:
                            raise RuntimeError('No proof of in-flight request')
                        _, duration, log = self.docker('stop', '--time', '3', cid, timeout=10)
                        body = response.result(timeout=8)
                    logs = self.docker('logs', cid)[0]
                    exit_code = int(self.docker('inspect', cid, '--format', '{{.State.ExitCode}}')[0])
                    row = {'index': index + 1, 'variant': name, 'duration_s': duration,
                           'exit_code': exit_code, 'signal_received': 'SIGNAL_RECEIVED' in logs,
                           'shutdown_finished': 'SHUTDOWN_FINISHED' in logs,
                           'inflight_response': body, 'stop_log': log}
                    self.report['shutdown'].append(row)
                    assert body == 'requete terminee\n'
                    assert row['signal_received'] == (name == 'exec')
                    assert exit_code == (0 if name == 'exec' else 137)
                    print(f'  {name} {index+1}: {duration:.2f}s, exit={exit_code}', flush=True)
                finally:
                    self.remove(cid)
        self.report['summary'] = {
            key: {name: summarize([r['duration_s'] for r in self.report[key] if r['variant'] == name])
                  for name in sorted({r['variant'] for r in self.report[key]})}
            for key in ['cache', 'shutdown']}

    def main(self):
        try:
            self.execute()
        except Exception as e:
            self.report['errors'].append({'type': type(e).__name__, 'message': str(e)})
            raise
        finally:
            for cid in list(self.containers):
                self.remove(cid)
            self.out.joinpath('result.json').write_text(json.dumps(self.report, indent=2) + '\n')
            print('Evidence:', self.out, flush=True)
        print(json.dumps(self.report['summary'], indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--repeat', type=int, default=3)
    args = parser.parse_args()
    if not 1 <= args.repeat <= 10:
        parser.error('--repeat must be between 1 and 10')
    Lab(args.repeat).main()

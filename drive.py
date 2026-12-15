"""Local dashcam index and time-lapse engine."""
from collections import defaultdict
from datetime import datetime, timedelta, time
from pathlib import Path
import re, subprocess as sp, tempfile, uuid

try:
    from imageio_ffmpeg import get_ffmpeg_exe
    FF = get_ffmpeg_exe()
except ImportError:
    FF = 'ffmpeg'
BASE = [FF, '-nostdin', '-hide_banner']
OPTS = dict(creationflags=getattr(sp, 'CREATE_NO_WINDOW', 0), stdin=sp.DEVNULL)
STAMP = re.compile(r'(20\d\d)[_-]?(\d\d)[_-]?(\d\d)[T _-]?(\d\d)[_:-]?(\d\d)[_:-]?(\d\d)')


def stamp(path):
    match = STAMP.search(path.stem)
    if not match:
        raise ValueError('Chýba dátum a čas v názve')
    return datetime(*map(int, match.groups()))


def probe(path):
    info = sp.run(BASE + ['-protocol_whitelist','file','-i',str(path)],
                  **OPTS, capture_output=True, timeout=30).stderr.decode(errors='replace')
    m = re.search(r'Duration: (\d+):(\d+):([\d.]+)', info)
    if not m or 'Video:' not in info:
        raise ValueError('Nečitateľné video')
    h, minute, s = map(float, m.groups())
    duration = h*3600 + minute*60 + s
    if not 0 < duration <= 86400:
        raise ValueError('Neplatné trvanie')
    return duration


def split(path, start, duration):
    end = start + timedelta(seconds=duration)
    at = start
    while at < end:
        stop = min(end, datetime.combine(at.date()+timedelta(days=1), time()))
        yield at.date(), (at, path, (at-start).total_seconds(), (stop-at).total_seconds())
        at = stop


def scan(root, report, events=False):
    folders = {p.name.lower():p for p in root.iterdir() if p.is_dir()}
    card = bool(folders.keys() & {'normal','event','parking','lapse','photo'})
    allowed = ['normal'] + (['event','parking'] if events else [])
    sources = [folders[k] for k in allowed if k in folders] if card else [root]
    sources = [next((d for d in src.iterdir() if d.is_dir() and d.name.lower() == 'front'), src) for src in sources]
    files = sorted(p for folder in sources for p in folder.rglob('*')
                   if p.suffix.lower() in {'.mp4','.mov','.ts'} and p.is_file()
                   and not any(x.lower() in {".s_front", ".s_rear", "rear"} for x in p.parts)
                   and not p.stem.lower().startswith('daydrive_'))
    days, skipped = defaultdict(list), []
    for i, p in enumerate(files, 1):
        report(f'Čítam {i} / {len(files)}   ·   {p.name}')
        try:
            for day, piece in split(p, stamp(p), probe(p)):
                days[day].append(piece)
        except (ValueError, OSError, sp.TimeoutExpired) as exc:
            skipped.append(f'{p.name}  —  {exc}')
    for pieces in days.values():
        pieces.sort()
    return days, skipped


def export(parts, target, seconds, report, width=1920, height=1080):
    total = sum(p[3] for p in parts)
    frames = max(1, round(30 * min(total, seconds)))
    step = total / frames
    tmp = target.with_name(uuid.uuid4().hex + '.mp4')
    if target.exists():
        raise FileExistsError(target)
    with tempfile.TemporaryFile() as log:
        enc = sp.Popen(BASE + ['-v','error','-f','rawvideo','-pix_fmt','yuv420p',
                       '-s',f'{width}x{height}','-r','30','-i','pipe:0','-an',
                       '-c:v','libx264','-preset','veryfast','-crf','20','-movflags','+faststart',str(tmp)],
                       stdin=sp.PIPE, stderr=log, stdout=sp.DEVNULL, creationflags=OPTS['creationflags'])
        try:
            elapsed = 0.0
            emitted = 0
            for i, (_, path, offset, duration) in enumerate(parts, 1):
                report(f'Vytváram {target.stem}   ·   {i} / {len(parts)}')
                end = elapsed + duration
                count = round(end / step) - emitted
                if count > 0:
                    # Only feed frames inside this half-open calendar interval.
                    vf = (f'trim=start={offset:.6f}:end={offset+duration:.6f},setpts=PTS-STARTPTS,'
                          f'fps=fps={1/step:.10f}:start_time=0:round=near:eof_action=pass,'
                          f'scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,'
                          f'pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p')
                    cmd = BASE + ['-v','error','-xerror','-protocol_whitelist','file','-i',str(path),
                                  '-map','0:v:0','-an','-vf',vf,'-frames:v',str(count),
                                  '-f','rawvideo','pipe:1']
                    dec = sp.Popen(cmd, stdout=sp.PIPE, stderr=log, **OPTS)
                    try:
                        size = width*height*3//2
                        done = 0
                        last = None
                        while True:
                            buf = dec.stdout.read(size)
                            if not buf:
                                break
                            if len(buf) != size:
                                raise ValueError('Neúplný obraz')
                            report(None)
                            enc.stdin.write(buf)
                            last = buf
                            done += 1
                        if dec.wait() or last is None:
                            raise ValueError(f'Chyba dekódovania {path.name}')
                        for _ in range(count-done):
                            enc.stdin.write(last)
                        emitted += count
                    finally:
                        if dec.poll() is None:
                            dec.kill()
                        dec.wait()
                        dec.stdout.close()
                elapsed = end
            enc.stdin.close()
            if enc.wait() or emitted != frames:
                raise ValueError('Nepodarilo sa uložiť video')
            if target.exists():
                raise FileExistsError(target)
            tmp.rename(target)
        finally:
            if enc.poll() is None:
                enc.kill()
            enc.wait()
            tmp.unlink(missing_ok=True)


"""Deletion is limited to the exact, unchanged files indexed for one day."""
from datetime import timedelta
from drive import stamp


def identity(path, root):
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
        raise ValueError('Súbor mimo zdrojového priečinka')
    st = path.stat()
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def snapshot(days, root):
    records = {}
    for parts in days.values():
        for _, p, _, _ in parts:
            try:
                records[p] = identity(p, root)
            except (OSError, ValueError):
                pass
    return records


def plan(days, key, records):
    other = {p for day, parts in days.items() if day != key for _, p, _, _ in parts}
    files, held = {}, set()
    for start, path, offset, duration in days[key]:
        if (path in other or path not in records or offset != 0
                or str(start.date()) != key or stamp(path) != start
                or (start + timedelta(seconds=duration, microseconds=-1)).date() != start.date()):
            held.add(path)
        else:
            files[path] = records[path]
    for path in held:
        files.pop(path, None)
    return files, held


def remove(files, root, report):
    removed, failed = [], []
    for i, (path, expected) in enumerate(files.items(), 1):
        try:
            report(f'Mažem {i} / {len(files)}')
            if identity(path, root) != expected:
                raise ValueError('Zmenený súbor')
            path.unlink()
            removed.append(path)
        except InterruptedError:
            break
        except (ValueError, OSError) as exc:
            failed.append(f'{path.name} — {exc}')
    return removed, failed

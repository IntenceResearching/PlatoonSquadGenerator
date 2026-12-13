"""Check release retention/layout without deleting files (also used by CI)."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
KEEP_RELEASES = 10
PATTERN = re.compile(r'PlatoonSquadGenerator-([0-9]+)\.zip$')


def releases(directory):
    return sorted(
        ((int(match[1]), path) for path in directory.glob('*.zip')
         if (match := PATTERN.fullmatch(path.name))),
        reverse=True,
    )


def prune_releases(directory, keep=KEEP_RELEASES):
    """Only remove older numbered PSG archives in the explicit release directory."""
    if keep < 1:
        raise ValueError('keep must be positive')
    removed = []
    for _, path in releases(directory)[keep:]:
        path.unlink()
        removed.append(path.name)
    return removed


def main():
    directory = ROOT / 'releases'
    archives = releases(directory)
    assert len(archives) <= KEEP_RELEASES, 'Keep only the latest 10 numbered releases'
    assert not list(ROOT.glob('*.zip')), 'ZIP builds belong in releases/, not the root'
    assert len(list(directory.glob('*.zip'))) == len(archives), 'Legacy ZIP copies are not releases'
    for path in ['mods/current/PlatoonSquadGenerator/mod_info.lua', 'mods/legacy',
                 'docs/README.md', 'replays/README.md', 'logs/README.md']:
        assert (ROOT / path).exists(), path
    print(f'Repository layout OK; {len(archives)}/{KEEP_RELEASES} releases retained')


if __name__ == '__main__':
    main()

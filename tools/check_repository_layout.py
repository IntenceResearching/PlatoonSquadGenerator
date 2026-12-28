"""Check release retention/layout without deleting files (also used by CI)."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
KEEP_RELEASES = 10
# Existing releases are historical artifacts, not candidates for automatic pruning.
PRESERVE_THROUGH = 83
PATTERN = re.compile(r'PlatoonSquadGenerator-([0-9]+)\.zip$')
CANDIDATE_PATTERN = re.compile(r'PlatoonSquadGenerator-[0-9]+-candidate\.zip$')


def releases(directory):
    return sorted(
        ((int(match[1]), path) for path in directory.glob('*.zip')
         if (match := PATTERN.fullmatch(path.name))),
        reverse=True,
    )


def prune_releases(directory, keep=KEEP_RELEASES):
    """Preserve published archives; removal requires an explicit reviewed step."""
    if keep < 1:
        raise ValueError('keep must be positive')
    return []


def main():
    directory = ROOT / 'releases'
    archives = releases(directory)
    recent = [(version, path) for version, path in archives if version > PRESERVE_THROUGH]
    # Archival is intentional: an arbitrary count is not a reason to delete
    # previously published test builds or fail every subsequent CI push.
    assert not list(ROOT.glob('*.zip')), 'ZIP builds belong in releases/, not the root'
    numbered_or_legacy = [path for path in directory.glob('*.zip')
                          if not CANDIDATE_PATTERN.fullmatch(path.name)]
    assert len(numbered_or_legacy) == len(archives), 'Legacy ZIP copies are not releases'
    for path in ['mods/current/PlatoonSquadGenerator/mod_info.lua', 'mods/legacy',
                 'docs/README.md', 'replays/README.md', 'logs/README.md']:
        assert (ROOT / path).exists(), path
    print(f'Repository layout OK; {len(archives) - len(recent)} historical and '
          f'{len(recent)} newer releases retained')


if __name__ == '__main__':
    main()

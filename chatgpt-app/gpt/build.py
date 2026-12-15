"""Build the knowledge files for the E2 EBT custom GPT into chatgpt-app/gpt/dist/."""
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = Path(__file__).resolve().parent / 'dist'


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    for src, name in [('needs/MAP.md', 'needs-MAP.md'), ('processes/CATALOG.md', 'processes-CATALOG.md'),
                      ('paperwork/CATALOG.md', 'paperwork-CATALOG.md'), ('FORMS.md', 'FORMS.md'),
                      ('AGENTS.md', 'AGENTS.md'), ('PRIVACY.md', 'PRIVACY.md')]:
        shutil.copy(ROOT / src, DIST / name)
    # Only files Git tracks, so nothing private or generated ends up in the GPT.
    files = subprocess.run(['git', '-C', str(ROOT), 'ls-files'], capture_output=True, text=True, check=True).stdout.split()
    files = [f for f in files if not f.startswith('chatgpt-app/')]
    subprocess.run(['git', '-C', str(ROOT), 'archive', '--format=zip', '-o', str(DIST / 'e2ebt.zip'), 'HEAD', '--', *files], check=True)
    print('\n'.join(sorted(p.name for p in DIST.iterdir())))


if __name__ == '__main__':
    main()

"""Fail if a tracked file looks like it holds personal data or a secret.

    python3 privacy_check.py          # check every file Git tracks

This repository must stay safe to publish. It holds reusable tools only: no
applicant names, identifiers, filled forms, messages or keys.

Checks:
  - email addresses outside public agency and example domains
  - SSN-shaped numbers other than obvious test values
  - API keys, tokens and private keys
  - PDFs, images and other attachments (blanks are downloaded at run time)
  - any line of an optional, untracked .privacy-denylist file (one name,
    number or phrase per line), so maintainers can block their own details
    without writing them into the repository
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URL = re.compile(r'https?://\S+')
EMAIL = re.compile(r'[\w.+-]+@([\w-]+(?:\.[\w-]+)+)')
SSN = re.compile(r'(?<![\w-])\d{3}-\d{2}-\d{4}(?![\w-])')
SECRET = re.compile(r'sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[abpr]-[A-Za-z0-9-]{10,}'
                    r'|-----BEGIN [A-Z ]*PRIVATE KEY-----')
SAFE_EMAIL = re.compile(r'(^|\.)(gov|example\.(org|com|net)|b\.org)$', re.I)
# The maintainer's published contact address (README "Need help").
CONTACT = {'rbross3@gmail.com'}
SAFE_SSN = re.compile(r'^(000-|123-45-6789$|999-)')
BINARY = re.compile(r'\.(pdf|png|jpe?g|gif|heic|tiff?|docx?|xlsx?|zip|eml|msg)$', re.I)
SKIP = {'privacy_check.py', 'test_privacy.py', 'LICENSE'}


def tracked():
    out = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '-z'], capture_output=True, check=True).stdout
    return [p for p in out.decode().split('\0') if p]


def denylist(path=ROOT / '.privacy-denylist'):
    if not path.exists():
        return []
    return [line.strip() for line in path.read_text().splitlines() if line.strip() and not line.startswith('#')]


def problems(name, text, deny=()):
    found = []
    if BINARY.search(name):
        return [f'{name}: attachment or image file; keep blanks and drafts out of Git']
    bare = URL.sub(' ', text)
    for n, line in enumerate(bare.splitlines(), 1):
        for m in EMAIL.finditer(line):
            if not SAFE_EMAIL.search(m.group(1)) and m.group(0).lower() not in CONTACT:
                found.append(f'{name}:{n}: email address at {m.group(1)}')
        for m in SSN.finditer(line):
            if not SAFE_SSN.match(m.group(0)):
                found.append(f'{name}:{n}: SSN-shaped number')
        if SECRET.search(line):
            found.append(f'{name}:{n}: looks like a key or token')
        low = line.lower()
        for c in CONTACT:
            low = low.replace(c, ' ')
        for i, term in enumerate(deny):
            if term.lower() in low:
                found.append(f'{name}:{n}: matches denylist line {i + 1}')
    return found


def main():
    deny = denylist()
    found = []
    for name in tracked():
        if name in SKIP:
            continue
        path = ROOT / name
        if not path.is_file():
            continue
        found += problems(name, path.read_bytes().decode('utf-8', 'replace'), deny)
    for f in found:
        print(f)
    print(f'privacy check: {len(found)} problem(s)' + ('' if deny else ' (no .privacy-denylist)'))
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())

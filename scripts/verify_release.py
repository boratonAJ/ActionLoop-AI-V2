"""Verify shipped source/build files against the release SHA-256 inventory.

This detects changes/corruption, not a maliciously replaced inventory. Run
before first launch: the generator may legitimately update reference CSV
exports on first initialization, and developer rebuilds change compiled files.
"""
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parents[1]
def main():
    manifest=json.loads((ROOT/'release-manifest.json').read_text(encoding='utf-8'))
    failures=[]
    for item in manifest['files']:
        path=ROOT/item['path']
        if ROOT.resolve() not in path.resolve().parents or not path.is_file():
            failures.append(item['path']+': missing/unsafe');continue
        if hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256']:failures.append(item['path']+': changed')
    print(json.dumps({'status':'failed' if failures else 'passed','checked_files':len(manifest['files']),'failures':failures},indent=2))
    return 1 if failures else 0
if __name__=='__main__':sys.exit(main())

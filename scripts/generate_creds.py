#!/usr/bin/env python3
"""Generate credentials file from JSON source."""
import json
import sys
from pathlib import Path

def main():
    if len(sys.argv) < 2:
        output_file = Path('./deployment-output/DEMO_ACCOUNTS.txt')
    else:
        output_file = Path(sys.argv[1])
    
    creds_file = Path('.local/credentials.json')
    
    if creds_file.exists():
        try:
            creds = json.loads(creds_file.read_text())
            lines = ['ACTIONLOOP AI - LOCAL DEMO ACCOUNTS', 'Keep this file private.', '']
            for email, password in creds.items():
                lines.append(f'{email:32s} {password}')
            output_file.write_text('\n'.join(lines) + '\n')
            print(f"✅ Credentials written to {output_file}")
            return 0
        except Exception as e:
            print(f"❌ Error reading credentials: {e}", file=sys.stderr)
            return 1
    else:
        print(f"❌ Credentials file not found: {creds_file}", file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())

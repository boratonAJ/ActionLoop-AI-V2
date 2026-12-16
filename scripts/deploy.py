"""One Docker deployment command for local and HTTPS hosted installations."""
from pathlib import Path
import argparse,os,re,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from configure_live import set_values

def effective_data_mode(path, explicit=None):
    values = dict(line.split('=', 1) for line in path.read_text().splitlines() if '=' in line and not line.lstrip().startswith('#'))
    mode = explicit or values.get('DATA_MODE', 'synthetic')
    if mode not in ('synthetic', 'real'):
        raise ValueError('DATA_MODE must be synthetic or real.')
    return mode

def run(cmd):
    # Do not print rendered compose config or environment values: both contain secrets.
    subprocess.run([str(v) for v in cmd],cwd=ROOT,check=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('target',choices=['local','production']);p.add_argument('--domain');p.add_argument('--data-mode',choices=['synthetic','real'],default=None)
    p.add_argument('--semantic',action='store_true');p.add_argument('--action',choices=['up','down','status','logs'],default='up');p.add_argument('--no-build',action='store_true');a=p.parse_args()
    if a.action=='up':run([sys.executable,ROOT/'scripts/setup.py'])
    env=ROOT/('.env.production' if a.target=='production' else '.env')
    if a.target=='production' and a.action=='up':
        if not env.exists():
            if not a.domain:p.error('--domain is required the first time production configuration is created.')
            env.write_text((ROOT/'.env').read_text());env.chmod(0o600)
        if a.domain:
            if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]{1,250})\.[A-Za-z]{2,63}',a.domain):p.error('Use a DNS hostname, not a URL or IP address.')
            set_values(env,{'APP_DOMAIN':a.domain.lower(),'ALLOWED_ORIGINS':'https://'+a.domain.lower()})
        mode=effective_data_mode(env,a.data_mode)
        set_values(env,{'ENVIRONMENT':'production','COOKIE_SECURE':'true','DATA_MODE':mode,'SEED_SYNTHETIC':'true' if mode=='synthetic' else 'false'})
    if not env.exists():p.error('Configuration does not exist; run the up action first.')
    command=['docker','compose','--project-directory',ROOT,'--env-file',env,'-f',ROOT/'deployment/compose/docker-compose.yml']
    if a.target=='production':command+=['-f',ROOT/'deployment/compose/compose.production.yml']
    run(['docker','version']);run(command+['config','--quiet'])
    if a.action=='up':
        if a.semantic:
            set_values(env,{'INSTALL_SEMANTIC':'true','EMBEDDING_PROVIDER':'sentence-transformers'})
            run(command+['--profile','tooling','run','--build','--rm','--no-deps','model-download'])
        if not a.no_build:run(command+['build'])
        # Re-run the explicit initialization job for every release, even if its
        # previous container exited successfully with an older schema.
        if a.target=='production':run(command+['stop','web','api','worker','scheduler','source-simulator'])
        run(command+['up','-d','--wait','db','redis'])
        run(command+['run','--rm','initialize'])
        run(command+['up','-d','--wait'])
        print('Services started. Run scripts/acceptance.py against the actual application origin before announcing acceptance.')
    elif a.action=='down':run(command+['down']) # Intentionally no volume deletion.
    elif a.action=='status':run(command+['ps'])
    else:run(command+['logs','--tail','150'])
if __name__=='__main__':
    try:main()
    except subprocess.CalledProcessError as e:raise SystemExit(f'Deployment command failed (exit {e.returncode}); existing persistent volumes were not deleted.')

"""Configure a private server-side model key without displaying or logging it."""
from pathlib import Path
from getpass import getpass
import argparse,math,os,re,sys,tempfile
from dotenv import dotenv_values
ROOT=Path(__file__).resolve().parents[1]
def set_values(path,updates):
    lines=path.read_text(encoding='utf-8').splitlines() if path.exists() else []
    seen=set();out=[]
    for line in lines:
        key=line.split('=',1)[0]
        if key in updates:out.append(key+'='+updates[key]);seen.add(key)
        else:out.append(line)
    out.extend(k+'='+v for k,v in updates.items() if k not in seen)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write('\n'.join(out)+'\n')
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--env-file',default=str(ROOT/'.env'))
    p.add_argument('--provider',choices=('openai','azure'),default='openai')
    p.add_argument('--resource',help='Assigned classroom Azure resource, such as gw-sb-02.')
    p.add_argument('--model',help='OpenAI model ID or the assigned Azure deployment name.')
    p.add_argument('--input-rate',type=float)
    p.add_argument('--output-rate',type=float)
    p.add_argument('--daily-usd',type=float)
    p.add_argument('--requests',type=int)
    p.add_argument('--disable',action='store_true')
    a=p.parse_args()
    path=Path(a.env_file)
    if a.disable:set_values(path,{'ENABLE_LIVE_AI':'false','APPROVE_SYNTHETIC_EGRESS':'false'});print('Live provider disabled; restart the application.');return
    if not sys.stdin.isatty():p.error('Run this command in an interactive terminal for hidden key entry.')
    if a.provider=='azure':
        saved=dotenv_values(path) if path.is_file() else {}
        old_resource=saved.get('GW_AZURE_OPENAI_RESOURCE') or ''
        resource=(a.resource or input('Assigned Azure resource (example gw-sb-02, Enter keeps saved): ').strip() or old_resource).lower()
        model=a.model or input('Assigned Azure deployment name (Enter keeps saved): ').strip() or saved.get('GW_AZURE_OPENAI_DEPLOYMENT') or ''
        if not re.fullmatch(r'gw-sb-[a-z0-9]{2,25}',resource):
            p.error('Enter the assigned gw-sb resource name without the URL.')
        exported=os.getenv('GW_AZURE_OPENAI_KEY')
        key=exported or (saved.get('GW_AZURE_OPENAI_KEY') if resource==old_resource else None)
        if exported:
            print('Using the classroom key already set in this terminal environment.')
        elif key and input('Replace the saved key? [y/N] ').strip().lower()=='y':
            key=None
        key=key or getpass('Classroom Azure API key (hidden input): ').strip()
        if not re.fullmatch(r'[A-Za-z0-9._-]+',key) or key in resource:
            p.error('Enter a valid resource name and key.')
        try:
            requests=int(input('Daily request limit (Enter for 1): ').strip() or '1') if a.requests is None else a.requests
        except ValueError:
            p.error('Enter a whole number for the daily request limit.')
        price_in=10.0 if a.input_rate is None else a.input_rate
        price_out=40.0 if a.output_rate is None else a.output_rate
        daily=0.50 if a.daily_usd is None else a.daily_usd
        credentials={'GW_AZURE_OPENAI_RESOURCE':resource,'GW_AZURE_OPENAI_DEPLOYMENT':model,'GW_AZURE_OPENAI_KEY':key}
        print('ActionLoop uses local budgeting estimates. Your classroom Azure account sets its actual costs and limits.')
    else:
        model=a.model or input('Responses API model ID available to your project: ').strip()
        try:
            price_in=a.input_rate if a.input_rate is not None else float(input('Current USD per million input tokens: '))
            price_out=a.output_rate if a.output_rate is not None else float(input('Current USD per million output tokens: '))
        except ValueError:
            p.error('Enter numeric token rates.')
        key=getpass('Server-side OpenAI API key (hidden input): ').strip()
        daily=25.0 if a.daily_usd is None else a.daily_usd
        requests=1000 if a.requests is None else a.requests
        credentials={'OPENAI_API_KEY':key,'OPENAI_MODEL':model}
    if not key or any(character.isspace() for character in key) or not re.fullmatch(r'[A-Za-z0-9._:-]{1,150}',model) or model.startswith('sk-') or key in model:
        p.error('Enter a valid single-line key and model or deployment name.')
    if not all(math.isfinite(amount) and amount > 0 for amount in (price_in,price_out,daily,requests)):
        p.error('Token rates and spending/request allowances must be positive.')
    print('This enables optional external requests using opaque references to authorized evidence.')
    approval=input('Type ENABLE to save this configuration: ').strip()
    if approval!='ENABLE':raise SystemExit('No changes made.')
    set_values(path,{'ENABLE_LIVE_AI':'true','AI_PROVIDER_MODE':a.provider,'APPROVE_SYNTHETIC_EGRESS':'true',**credentials,
        'AI_INPUT_USD_PER_MILLION':str(price_in),'AI_OUTPUT_USD_PER_MILLION':str(price_out),'AI_DAILY_USD':str(daily),'AI_DAILY_REQUESTS':str(requests)})
    print('Private configuration saved. Restart ActionLoop to load it, then use the Live AI switch.')
if __name__=='__main__':main()

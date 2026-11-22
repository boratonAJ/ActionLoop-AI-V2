"""Configure a private server-side OpenAI key without displaying or logging it."""
from pathlib import Path
from getpass import getpass
import argparse,os
ROOT=Path(__file__).resolve().parents[1]
def set_values(path,updates):
    lines=path.read_text(encoding='utf-8').splitlines() if path.exists() else []
    seen=set();out=[]
    for line in lines:
        key=line.split('=',1)[0]
        if key in updates:out.append(key+'='+updates[key]);seen.add(key)
        else:out.append(line)
    out.extend(k+'='+v for k,v in updates.items() if k not in seen)
    temporary=path.with_suffix(path.suffix+'.tmp');temporary.write_text('\n'.join(out)+'\n',encoding='utf-8')
    try:temporary.chmod(0o600)
    except OSError:pass
    temporary.replace(path)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--env-file',default=str(ROOT/'.env'));p.add_argument('--model');p.add_argument('--input-rate',type=float);p.add_argument('--output-rate',type=float);p.add_argument('--daily-usd',type=float,default=25);p.add_argument('--requests',type=int,default=1000);p.add_argument('--disable',action='store_true');a=p.parse_args()
    path=Path(a.env_file)
    if a.disable:set_values(path,{'ENABLE_LIVE_AI':'false'});print('Live provider disabled; restart the application.');return
    model=a.model or input('Responses API model ID available to your project: ').strip()
    price_in=a.input_rate if a.input_rate is not None else float(input('Current USD per million input tokens: '))
    price_out=a.output_rate if a.output_rate is not None else float(input('Current USD per million output tokens: '))
    key=getpass('Server-side OpenAI API key (hidden input): ').strip()
    if not key or any(x in key for x in ('\n','\r',' ')) or not model or any(x in model for x in ('\n','\r',' ')):p.error('A valid single-line key and model ID are required.')
    if min(price_in,price_out,a.daily_usd,a.requests)<=0:p.error('Token rates and spending/request allowances must be positive.')
    print('This enables billed external requests using authorized evidence. No employee comments, credentials or original questions are sent.')
    approval=input('Type ENABLE to save this configuration: ').strip()
    if approval!='ENABLE':raise SystemExit('No changes made.')
    set_values(path,{'ENABLE_LIVE_AI':'true','APPROVE_SYNTHETIC_EGRESS':'true','OPENAI_API_KEY':key,'OPENAI_MODEL':model,
        'AI_INPUT_USD_PER_MILLION':str(price_in),'AI_OUTPUT_USD_PER_MILLION':str(price_out),'AI_DAILY_USD':str(a.daily_usd),'AI_DAILY_REQUESTS':str(a.requests)})
    print('Private configuration updated. Recreate Docker services or restart native mode. Run the live acceptance test to verify provider behavior.')
if __name__=='__main__':main()

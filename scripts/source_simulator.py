"""Read-only fictional source-system HTTP service, using the bundled source files.

It exposes HRIS, survey and operational snapshots and a normalized incremental
feed. Advancing a connector cursor creates a reproducible changed snapshot.
No real employee data or simulator ground-truth coefficients enter the app.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,os,sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'services/api'))
from app.ingestion import REQUIRED,DIM_COLS

def snapshot(org,revision):
    directory=ROOT/'data/synthetic'
    with (directory/'observations.csv').open(encoding='utf-8',newline='') as f:obs=list(csv.DictReader(f))
    with (directory/'dimensions.csv').open(encoding='utf-8',newline='') as f:dims=list(csv.DictReader(f))
    latest=max(r['period'] for r in obs);dim_map={}
    for row in dims:dim_map.setdefault(row['observation_id'],{})[row['name']]=row['score']
    rows=[]
    for i,o in enumerate(r for r in obs if r['org_id']==org and r['period']==latest):
        row={k:o.get(k) for k in REQUIRED if k not in DIM_COLS}
        for k in ['headcount','responses','leavers','safety_incidents']:row[k]=int(row[k])
        for k in ['absence_days','scheduled_days','productivity','quality','customer_satisfaction']:row[k]=float(row[k]) if row[k] else None
        delta=math.sin((revision+i)/3)*.4
        for key,name in DIM_COLS.items():
            score=dim_map[o['id']].get(name)
            row[key]=round(max(0,min(100,float(score)+delta)),4) if score else None
        if sum(row[k] is not None for k in DIM_COLS)<8:continue
        row['absence_days']=round(max(0,min(row['scheduled_days'],row['absence_days']+revision*(i%3-1)*.15)),3)
        if row['productivity'] is not None:row['productivity']=round(max(0,row['productivity']+delta*.2),3)
        rows.append(row)
    return rows

class Handler(BaseHTTPRequestHandler):
    server_version='ActionLoopSyntheticSource/2.0'
    def do_GET(self):
        parsed=urlparse(self.path);q=parse_qs(parsed.query);token=os.getenv('SOURCE_SIMULATOR_TOKEN','')
        if parsed.path=='/health':return self.reply(200,{'status':'ok','synthetic':True})
        if token and self.headers.get('Authorization')!='Bearer '+token:return self.reply(401,{'detail':'Unauthorized source access'})
        if parsed.path not in ('/v1/events','/v1/hris','/v1/surveys','/v1/operations'):return self.reply(404,{'detail':'Unknown source endpoint'})
        org=q.get('organization_id',['org_demo'])[0]
        if org not in ('org_demo','org_care','org_factory'):return self.reply(404,{'detail':'Unknown synthetic organization'})
        try:
            cursor=int(q.get('cursor',['0'])[0] or '0')
            if not 0<=cursor<100000:raise ValueError()
        except ValueError:return self.reply(422,{'detail':'Invalid source cursor'})
        rows=snapshot(org,cursor+1)
        if parsed.path=='/v1/events':
            events=[{'event_id':f'{org}:{r["team_id"]}:{r["period"]}:r{cursor+1}','source_revision':cursor+1,'row':r} for r in rows]
            return self.reply(200,{'schema_version':'1.0','data_classification':'synthetic','events':events,'next_cursor':str(cursor+1)})
        cols={'/v1/hris':['headcount','leavers'], '/v1/surveys':['responses']+list(DIM_COLS),
              '/v1/operations':['absence_days','scheduled_days','productivity','quality','customer_satisfaction','safety_incidents']}[parsed.path]
        return self.reply(200,{'data_classification':'synthetic','rows':[{k:r[k] for k in ['team_id','period']+cols} for r in rows]})
    def reply(self,status,payload):
        body=json.dumps(payload,allow_nan=False).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def log_message(self,fmt,*args):pass

def main():
    p=argparse.ArgumentParser();p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8090);a=p.parse_args()
    server=ThreadingHTTPServer((a.host,a.port),Handler)
    print(f'Synthetic source service listening on {a.host}:{a.port}',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=='__main__':main()

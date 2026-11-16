"""Provision a new empty real-data tenant, never convert a synthetic tenant.
Run with migration-owner database credentials. Import hierarchy JSON afterwards.
"""
from pathlib import Path
import argparse,json,os,re,secrets,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'services/api'))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--org-id',required=True);p.add_argument('--name',required=True);p.add_argument('--admin-email',required=True);p.add_argument('--sector',default='Contact center operations');p.add_argument('--hierarchy',type=Path,required=True,help='JSON list of units, departments and teams with stable IDs.');p.add_argument('--credentials-output',type=Path,required=True);p.add_argument('--confirm-real-tenant',action='store_true');a=p.parse_args()
 if not a.confirm_real_tenant:p.error('--confirm-real-tenant is required.')
 if not re.fullmatch(r'[A-Za-z0-9_-]{3,70}',a.org_id):p.error('Use a stable 3–70 character tenant ID.')
 if a.credentials_output.exists():p.error('Credential output already exists; no overwrite is permitted.')
 from app import config as C
 from app.db import SessionLocal
 from app.models import Organization,Unit,Department,Team,Instrument,User,Period
 from app.registry import DIMENSIONS
 from app.security import hasher
 from sqlalchemy import select
 from datetime import date
 import calendar
 C.validate()
 if C.DATA_MODE!='real':p.error('Set DATA_MODE=real on the dedicated installation before provisioning real data.')
 structure=json.loads(a.hierarchy.read_text());password=secrets.token_urlsafe(28)
 with SessionLocal() as db:
  if db.get(Organization,a.org_id) or db.scalar(select(User).where(User.email==a.admin_email.lower())):p.error('Tenant or account already exists. No records were changed.')
  if set(structure)!={'units','departments','teams'}:p.error('Hierarchy must contain exactly units, departments, teams.')
  db.add(Organization(id=a.org_id,name=a.name,sector=a.sector,synthetic=False,settings={}));db.flush()
  units={r['id'] for r in structure['units']};deps={r['id'] for r in structure['departments']}
  if not units or not deps or not structure['teams']:p.error('Provide a nonempty authorized organizational hierarchy.')
  for row in structure['units']:db.add(Unit(id=row['id'],org_id=a.org_id,name=row['name']))
  db.flush()
  for row in structure['departments']:
   if row['unit_id'] not in units:p.error('Department refers to a unit outside the submitted hierarchy.')
   db.add(Department(id=row['id'],org_id=a.org_id,name=row['name'],unit_id=row['unit_id']))
  db.flush()
  for row in structure['teams']:
   if row['department_id'] not in deps:p.error('Team refers to a department outside the submitted hierarchy.')
   db.add(Team(id=row['id'],org_id=a.org_id,name=row['name'],department_id=row['department_id'],work_arrangement=row.get('work_arrangement','unspecified')))
  db.add(Instrument(id=a.org_id+'_instrument_v1',org_id=a.org_id,name='Approved aggregate survey scale',version='1',dimensions=DIMENSIONS))
  db.add(User(org_id=a.org_id,email=a.admin_email.lower(),name='Organization administrator',role='org_admin',team_ids=[],password_hash=hasher.hash(password)))
  for year in range(date.today().year-6,date.today().year+2):
   for q in range(1,5):
    key=f'{year}-Q{q}'
    if not db.get(Period,key):
     start=(q-1)*3+1;end=q*3
     db.add(Period(id=key,ordinal=year*4+q-1,start_date=f'{year}-{start:02d}-01',end_date=f'{year}-{end:02d}-{calendar.monthrange(year,end)[1]:02d}'))
  db.flush()
  a.credentials_output.parent.mkdir(parents=True,exist_ok=True)
  with a.credentials_output.open('x',encoding='utf-8') as f:json.dump({a.admin_email.lower():password},f,indent=2)
  try:a.credentials_output.chmod(0o600)
  except OSError:pass
  db.commit()
 print('Empty real-data tenant provisioned. Credentials were saved privately. No observations, external provider approval or source permissions were fabricated.')
if __name__=='__main__':main()

"""Staged, atomic aggregate imports. Every submitted row is accounted for."""
from __future__ import annotations
import csv, hashlib, io, json, math, re, zipfile
from pathlib import Path
from fastapi import HTTPException
from sqlalchemy import select
from .models import Ingestion, Observation, Dimension, Team, Instrument, Period, Document
from .security import scope, require_role, ANALYSTS, ADMINS, audit
from .registry import DIMENSIONS
from .analytics import clean

DIM_COLS={re.sub(r'[^a-z0-9]+','_',d.lower()).strip('_'):d for d in DIMENSIONS}
REQUIRED=['team_id','period','instrument_id','headcount','responses','leavers','absence_days','scheduled_days','productivity','quality','customer_satisfaction','safety_incidents']+list(DIM_COLS)

def zip_check(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if len(z.infolist())>1000 or sum(x.file_size for x in z.infolist())>32_000_000: raise HTTPException(413,'Expanded document exceeds the safe processing limit.')
    except zipfile.BadZipFile: raise HTTPException(422,'Invalid document archive.')

def spreadsheet_records(data, max_columns):
    """Read one bounded worksheet without evaluating formulas."""
    from openpyxl import load_workbook

    zip_check(data)
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
        try:
            if len(workbook.worksheets) != 1:
                raise HTTPException(422, 'Upload exactly one worksheet.')
            sheet = workbook.worksheets[0]
            if (sheet.max_row or 0) > 20001 or (sheet.max_column or 0) > max_columns:
                raise HTTPException(413, 'Worksheet exceeds the row or column limit.')
            records = []
            for row in sheet.iter_rows():
                if len(records) >= 20001 or len(row) > max_columns:
                    raise HTTPException(413, 'Worksheet exceeds the row or column limit.')
                if any(cell.data_type == 'f' or isinstance(cell.value, str) and cell.value.startswith('=') for cell in row):
                    raise HTTPException(422, 'Replace spreadsheet formulas with their values before uploading.')
                records.append(tuple(cell.value for cell in row))
            return records
        finally:
            workbook.close()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, 'Could not read this Excel workbook.') from None


def parse_table(filename,data):
    if len(data)>5_000_000: raise HTTPException(413,'Aggregate uploads are limited to 5 MB.')
    ext=Path(filename).suffix.lower()
    if ext=='.csv':
        try:
            text=data.decode('utf-8-sig');reader=csv.DictReader(io.StringIO(text));rows=list(reader);headers=reader.fieldnames or []
        except (UnicodeDecodeError,csv.Error): raise HTTPException(422,'Upload a valid UTF-8 CSV file.')
    elif ext=='.xlsx':
        records = spreadsheet_records(data, 60)
        headers = [str(value) if value is not None else '' for value in records[0]] if records else []
        rows = [dict(zip(headers, row)) for row in records[1:]]
    else: raise HTTPException(415,'Use CSV or XLSX for aggregate data.')
    if len(rows)>20000: raise HTTPException(413,'Maximum 20,000 rows per staged batch.')
    if len(headers)!=len(set(headers)): raise HTTPException(422,'Duplicate column names are not allowed.')
    if set(headers)!=set(REQUIRED):
        raise HTTPException(422,{'message':'Column contract mismatch; no data imported.','missing':sorted(set(REQUIRED)-set(headers)),'unexpected':sorted(set(headers)-set(REQUIRED))})
    return rows

def stage(db,user,filename,data,allow_existing=False):
    require_role(user,ANALYSTS)
    raw=parse_table(filename,data);allowed=set(scope(db,user));periods={p.id for p in db.scalars(select(Period))}
    instruments={i.id for i in db.scalars(select(Instrument).where(Instrument.org_id==user.org_id,Instrument.active==True))}
    existing=set(db.execute(select(Observation.team_id,Observation.period).where(Observation.org_id==user.org_id)).all())
    seen=set();valid=[];report=[]
    for line,r in enumerate(raw,start=2):
        try:
            team=str(r['team_id']);period=str(r['period']);instrument=str(r['instrument_id'])
            if team not in allowed: raise ValueError('Team is missing or outside your authorized scope.')
            if period not in periods: raise ValueError('Register this reporting period before importing.')
            if instrument not in instruments: raise ValueError('An active tenant-owned instrument is required.')
            key=(team,period)
            if key in seen or (key in existing and not allow_existing): raise ValueError('Duplicate team-period: existing observations are never silently overwritten.')
            seen.add(key)
            item={'team_id':team,'period':period,'instrument_id':instrument}
            for k in REQUIRED[3:]:
                value=r[k]
                if value is None or str(value).strip()=='':
                    if k in DIM_COLS or k in ['productivity','quality','customer_satisfaction']:item[k]=None;continue
                    raise ValueError(f'{k} is required.')
                v=float(value)
                if not math.isfinite(v) or v<0: raise ValueError(f'{k} must be a finite nonnegative number.')
                if k in ['headcount','responses','leavers','safety_incidents']:
                    if v!=int(v):raise ValueError(f'{k} must be an integer.')
                    v=int(v)
                if (k in DIM_COLS or k in ['quality','customer_satisfaction']) and v>100:raise ValueError(f'{k} must be between 0 and 100.')
                item[k]=v
            if not 1<=item['headcount']<=100000:raise ValueError('Headcount must be 1–100,000.')
            if item['responses']>item['headcount'] or item['leavers']>item['headcount']:raise ValueError('Responses and leavers cannot exceed eligible headcount.')
            if item['scheduled_days']<=0 or item['absence_days']>item['scheduled_days']:raise ValueError('Absence days cannot exceed positive scheduled days.')
            scores=[item[k] for k in DIM_COLS if item[k] is not None]
            if len(scores)<8:raise ValueError('At least eight engagement dimensions are required.')
            item['engagement']=sum(scores)/len(scores);valid.append(clean(item));report.append({'row':line,'status':'accepted','message':'Validated; awaiting explicit publication.'})
        except (ValueError,TypeError,KeyError) as ex:report.append({'row':line,'status':'rejected','message':str(ex)})
    batch=Ingestion(org_id=user.org_id,filename=Path(filename).name[:200],sha256=hashlib.sha256(data).hexdigest(),accepted=len(valid),rejected=len(raw)-len(valid),total=len(raw),report=report,rows=valid,actor_id=user.id)
    db.add(batch);db.flush();audit(db,user,'ingestion_staged',batch.id,{'total':len(raw),'accepted':len(valid),'rejected':len(raw)-len(valid)});db.commit()
    return batch

def publish(db,user,batch):
    require_role(user,ADMINS)
    if batch.status!='staged': raise HTTPException(409,'This batch is already finalized.')
    if batch.rejected or not batch.accepted: raise HTTPException(422,'Atomic publication requires every row to validate. Correct rejected rows and stage the entire file again.')
    for r in batch.rows:
        scope(db,user,[r['team_id']])
        if db.scalar(select(Observation.id).where(Observation.team_id==r['team_id'],Observation.period==r['period'])):
            raise HTTPException(409,'The dataset changed after staging. Re-stage to resolve duplicates.')
    for r in batch.rows:
        values={k:v for k,v in r.items() if k not in DIM_COLS}
        obs=Observation(org_id=user.org_id,**values,tenure_counts={},context={'imported':True,'data_classification':'synthetic' if db.get(__import__('app.models',fromlist=['Organization']).Organization,user.org_id).synthetic else 'real'},quality_status='imported aggregate',source=f'ingestion:{batch.id}:{batch.sha256}')
        db.add(obs);db.flush()
        for key,name in DIM_COLS.items():db.add(Dimension(org_id=user.org_id,observation_id=obs.id,name=name,score=r[key],n=r['responses']))
    batch.status='published';audit(db,user,'ingestion_published',batch.id,{'rows':batch.accepted,'source_sha256':batch.sha256});db.commit()
    return {'status':'published','rows':batch.accepted,'id':batch.id}

def document_text(filename,data):
    if len(data)>5_000_000:raise HTTPException(413,'Document uploads are limited to 5 MB.')
    ext=Path(filename).suffix.lower()
    try:
        if ext in ['.txt','.md']:body=data.decode('utf-8-sig')
        elif ext=='.pdf':
            from pypdf import PdfReader
            reader=PdfReader(io.BytesIO(data),strict=True)
            if reader.is_encrypted or len(reader.pages)>100:raise HTTPException(422,'Encrypted or >100-page PDFs are not accepted.')
            body='\n\n'.join(f'[Page {i+1}]\n'+(p.extract_text() or '') for i,p in enumerate(reader.pages))
        elif ext=='.docx':
            zip_check(data)
            from docx import Document as Docx
            doc=Docx(io.BytesIO(data));body='\n'.join(p.text for p in doc.paragraphs)
            for table in doc.tables:body+='\n'+'\n'.join(' | '.join(c.text for c in row.cells) for row in table.rows)
        else:raise HTTPException(415,'Use TXT, Markdown, text-based PDF or DOCX. Images and executable formats are not supported.')
    except HTTPException:raise
    except Exception:raise HTTPException(422,'Document parsing failed; no document was published.')
    if len(body.strip())<40:raise HTTPException(422,'No sufficient extractable text. Image-only PDFs require an independently reviewed text transcription.')
    if len(body)>150000:raise HTTPException(413,'Extracted text exceeds 150,000 characters; split into reviewed documents.')
    return body.replace('\x00','')

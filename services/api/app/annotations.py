"""Double-blind identity-separated annotation; no synthetic 'human' labels."""
from __future__ import annotations
import hashlib
import joblib
import numpy as np
from sqlalchemy import select, func
from fastapi import HTTPException
from sklearn.model_selection import GroupShuffleSplit
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.metrics import classification_report, confusion_matrix, cohen_kappa_score
from .models import Comment, Annotation, Adjudication, ModelVersion
from .registry import THEMES
from .security import require_role, ANALYSTS, ADMINS, entity, scope, audit
from .config import DATA


def summary(db,user):
    own=db.scalar(select(func.count()).select_from(Annotation).where(Annotation.org_id==user.org_id,Annotation.reviewer_id==user.id,Annotation.submitted==True))
    count=db.scalar(select(func.count()).select_from(Comment).where(Comment.org_id==user.org_id,Comment.team_id.in_(scope(db,user))))
    gold=db.scalar(select(func.count()).select_from(Adjudication).where(Adjudication.org_id==user.org_id)) if user.role in ANALYSTS else None
    versions=list(db.scalars(select(ModelVersion).where(ModelVersion.org_id==user.org_id))) if user.role in ANALYSTS else []
    return {'comments':count,'your_submitted_labels':own,'adjudicated_labels':gold,'status':'MODEL_UNAVAILABLE' if not versions else versions[-1].state,
        'models':[{'id':v.id,'state':v.state,'metrics':v.metrics} for v in versions],
        'notice':'Two distinct authenticated reviewers must actually label comments. Independent human review cannot be manufactured by this application. Seed themes are simulation aggregates, not validated NLP outputs.'}

def label(db,user,req):
    require_role(user,ANALYSTS);c=entity(db,Comment,req.comment_id,user)
    if req.theme not in THEMES: raise HTTPException(422,'Choose a registered theme.')
    existing=db.scalar(select(Annotation).where(Annotation.comment_id==c.id,Annotation.reviewer_id==user.id))
    if existing and existing.submitted: raise HTTPException(409,'A submitted independent label is immutable.')
    if not existing:
        existing=Annotation(org_id=user.org_id,comment_id=c.id,reviewer_id=user.id,theme=req.theme,sentiment=req.sentiment,submitted=req.submit);db.add(existing)
    else:existing.theme=req.theme;existing.sentiment=req.sentiment;existing.submitted=req.submit
    audit(db,user,'annotation_submitted' if req.submit else 'annotation_draft',c.id);db.commit()
    return {'status':'submitted' if req.submit else 'draft'}

def adjudicate(db,user,req):
    require_role(user,ADMINS);entity(db,Comment,req.comment_id,user)
    labels=list(db.scalars(select(Annotation).where(Annotation.comment_id==req.comment_id,Annotation.org_id==user.org_id,Annotation.submitted==True)))
    if len({x.reviewer_id for x in labels})<2: raise HTTPException(409,'Two independent submitted labels are required before adjudication.')
    if user.id in {x.reviewer_id for x in labels}: raise HTTPException(403,'Adjudication requires a third reviewer who did not label this comment.')
    if req.theme not in THEMES: raise HTTPException(422,'Unknown theme.')
    if db.scalar(select(Adjudication).where(Adjudication.comment_id==req.comment_id)): raise HTTPException(409,'Adjudication already recorded.')
    db.add(Adjudication(org_id=user.org_id,comment_id=req.comment_id,reviewer_id=user.id,theme=req.theme,reason=req.reason));audit(db,user,'annotation_adjudicated',req.comment_id);db.commit()
    return {'status':'adjudicated'}

def train_evaluate(db,user):
    require_role(user,ANALYSTS)
    rows=db.execute(select(Comment,Adjudication).join(Adjudication,Comment.id==Adjudication.comment_id).where(Comment.org_id==user.org_id,Comment.team_id.in_(scope(db,user)))).all()
    if len(rows)<80: raise HTTPException(409,'At least 80 independently reviewed and adjudicated examples are required. No metrics will be fabricated.')
    texts=[c.text for c,a in rows];labels=[a.theme for c,a in rows];groups=[c.duplicate_group for c,a in rows]
    if len(set(labels))<2 or len(set(groups))<10: raise HTTPException(409,'Need multiple classes and at least ten unique text groups.')
    train,test=next(GroupShuffleSplit(n_splits=1,test_size=.25,random_state=731904).split(texts,labels,groups))
    if len(set(labels[i] for i in train))<2: raise HTTPException(409,'Training split contains fewer than two classes.')
    train_groups={groups[i] for i in train};test_groups={groups[i] for i in test}
    assert not train_groups & test_groups
    model=Pipeline([('tfidf',TfidfVectorizer(ngram_range=(1,2),min_df=1)),('classifier',LogisticRegression(max_iter=1000,random_state=731904))])
    model.fit([texts[i] for i in train],[labels[i] for i in train])
    predicted=model.predict([texts[i] for i in test]);truth=[labels[i] for i in test]
    report=classification_report(truth,predicted,labels=THEMES,output_dict=True,zero_division=0)
    present=set(truth)==set(THEMES) and set(labels[i] for i in train)==set(THEMES)
    passed=present and report['macro avg']['f1-score']>=.75 and all(report[t]['recall']>=.65 for t in THEMES)
    metrics={'classification_report':report,'confusion_matrix':confusion_matrix(truth,predicted,labels=THEMES).tolist(),'class_order':THEMES,
        'train_rows':len(train),'test_rows':len(test),'train_groups':len(train_groups),'test_groups':len(test_groups),'duplicate_group_overlap':0,
        'split':'group-disjoint normalized exact text; TF-IDF fitted on training only','all_classes_present':present,'release_gate_passed':bool(passed),
        'limitations':['Synthetic-only, templated corpus; not organizational validity.','No prospective external organization validation.','Semantic paraphrase leakage is not ruled out by exact-text grouping.','Sentiment is annotated but this evaluation trains theme classification only.']}
    version=ModelVersion(org_id=user.org_id,name='TF-IDF + logistic regression',metrics=metrics,state='review_required' if passed else 'gate_failed',artifact_path='',creator_id=user.id)
    db.add(version);db.flush();out=DATA/'models';out.mkdir(exist_ok=True);path=out/(version.id+'.joblib')
    joblib.dump(model,path);version.artifact_path=path.name
    audit(db,user,'model_evaluated',version.id,{'gate_passed':bool(passed),'no_automatic_release':True});db.commit()
    return {'id':version.id,'state':version.state,'metrics':metrics}

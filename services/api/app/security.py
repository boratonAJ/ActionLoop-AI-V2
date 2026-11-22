from __future__ import annotations
import hashlib, secrets, time
from datetime import datetime, timezone, timedelta
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
import jwt
from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session as DB
from . import config as C
from .db import get_db
from .models import User, Team, Session, LoginAttempt, Audit, uid

hasher = PasswordHasher()
DUMMY = hasher.hash('timing-equalizer-not-an-account')
bearer = HTTPBearer(auto_error=False)
ROLES = ['platform_admin','org_admin','executive','hr_partner','team_manager','people_analyst','approver','auditor']
EDITORS = {'platform_admin','org_admin','hr_partner','team_manager','people_analyst'}
REVIEWERS = {'platform_admin','org_admin','hr_partner','approver'}
ANALYSTS = {'platform_admin','org_admin','hr_partner','people_analyst'}
ADMINS = {'platform_admin','org_admin'}

def audit(db: DB, user: User, action: str, entity: str = '', details: dict | None = None):
    db.add(Audit(org_id=user.org_id, actor_id=user.id, action=action, entity_id=entity, details=details or {}))

def require_role(user: User, allowed: set[str]):
    if user.role not in allowed: raise HTTPException(403, 'Your role cannot perform this action.')

def scope(db: DB, user: User, requested: list[str] | None = None) -> list[str]:
    q = select(Team.id).where(Team.org_id == user.org_id)
    if user.role == 'team_manager' or user.team_ids:
        q = q.where(Team.id.in_(user.team_ids))
    allowed = set(db.scalars(q).all())
    if requested is not None:
        if not set(requested).issubset(allowed):
            audit(db, user, 'authorization_denied', details={'boundary':'team_scope'})
            db.commit()
            raise HTTPException(403, 'One or more teams are outside your authorized scope.')
        return sorted(set(requested))
    return sorted(allowed)

def entity(db: DB, cls, object_id: str, user: User):
    obj = db.get(cls, object_id)
    if not obj or obj.org_id != user.org_id: raise HTTPException(404, 'Not found.')
    if hasattr(obj, 'team_id') and obj.team_id: scope(db, user, [obj.team_id])
    if hasattr(obj, 'team_ids') and obj.team_ids: scope(db, user, obj.team_ids)
    return obj

def public_user(u: User) -> dict:
    return {k:getattr(u,k) for k in ['id','email','name','role','org_id','team_ids']}

def access_token(u: User) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({'sub':u.id,'iss':'actionloop','aud':'actionloop-web','iat':now,
        'exp':now+timedelta(minutes=C.TOKEN_MINUTES),'v':u.token_version}, C.JWT_SECRET, algorithm='HS256')

def current_user(auth: HTTPAuthorizationCredentials | None = Depends(bearer), db: DB = Depends(get_db)) -> User:
    if not auth: raise HTTPException(401, 'Sign in to continue.', headers={'WWW-Authenticate':'Bearer'})
    try:
        p = jwt.decode(auth.credentials, C.JWT_SECRET, algorithms=['HS256'], audience='actionloop-web', issuer='actionloop',
                       options={'require':['sub','iat','exp','v']})
        u = db.get(User, p['sub'])
        if not u or not u.active or u.token_version != p['v']: raise ValueError()
        return u
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(401, 'Your session expired. Please sign in again.')

def check_browser(request: Request):
    origin = request.headers.get('origin')
    if request.headers.get('x-requested-with') != 'ActionLoop' or (origin and origin not in C.ORIGINS):
        raise HTTPException(403, 'Browser origin or CSRF header rejected.')

def login(db: DB, email: str, password: str, ip: str) -> User:
    now = time.time()
    key = hashlib.sha256((email.lower()+':'+ip).encode()).hexdigest()
    ipkey = hashlib.sha256(('ip:'+ip).encode()).hexdigest()
    db.execute(delete(LoginAttempt).where(LoginAttempt.timestamp < now-900))
    attempts=[]
    for k, limit in [(key,8),(ipkey,80)]:
        count = db.scalar(select(func.count()).select_from(LoginAttempt).where(LoginAttempt.key==k, LoginAttempt.timestamp>now-600))
        if count >= limit: raise HTTPException(429, 'Too many sign-in attempts. Try again after ten minutes.')
        attempt=LoginAttempt(key=k,timestamp=now);db.add(attempt);attempts.append(attempt)
    db.commit()
    u = db.scalar(select(User).where(User.email == email.lower()))
    try:
        hasher.verify(u.password_hash if u else DUMMY, password)
    except (VerifyMismatchError, VerificationError):
        raise HTTPException(401, 'Email or password is incorrect.')
    if not u or not u.active: raise HTTPException(401, 'Email or password is incorrect.')
    # Failed attempts stay throttled; successful authentication is not counted
    # as a failure, and clears the account's prior failed-password streak.
    db.execute(delete(LoginAttempt).where(LoginAttempt.key==key))
    db.delete(attempts[-1])
    audit(db,u,'login')
    db.commit()
    return u

def new_session(db: DB, u: User, family: str | None = None) -> str:
    token = secrets.token_urlsafe(48)
    db.add(Session(org_id=u.org_id,user_id=u.id,token_hash=hashlib.sha256(token.encode()).hexdigest(),
                   family=family or uid(),expires=time.time()+C.SESSION_HOURS*3600))
    db.commit()
    return token

def rotate_session(db: DB, token: str | None):
    if not token: raise HTTPException(401, 'No active session.')
    s = db.scalar(select(Session).where(Session.token_hash==hashlib.sha256(token.encode()).hexdigest()).with_for_update())
    if not s: raise HTTPException(401, 'Invalid session.')
    if s.revoked:
        for other in db.scalars(select(Session).where(Session.family==s.family)): other.revoked=True
        u=db.get(User,s.user_id)
        if u: u.token_version += 1
        db.commit()
        raise HTTPException(401, 'Session reuse detected; sign in again.')
    if s.expires < time.time(): raise HTTPException(401, 'Session expired.')
    u = db.get(User,s.user_id)
    if not u or not u.active: raise HTTPException(401, 'Account unavailable.')
    s.revoked=True
    return u, new_session(db,u,s.family)

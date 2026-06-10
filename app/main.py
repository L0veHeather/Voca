import hashlib
import json
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

import redis
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from passlib.context import CryptContext
from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import CodeDocument, User
from app.schemas import CodeUpsert, LoginRequest

passwords = CryptContext(schemes=["bcrypt"], deprecated="auto")
cache = redis.Redis.from_url(settings.redis_url, decode_responses=True)
static_dir = Path(__file__).parent.parent / "static"


def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def require_user(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    username = cache.get(f"token:{authorization[7:]}")
    if not username:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return username


def create_admin() -> None:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == settings.admin_username))
        if not user:
            db.add(
                User(
                    username=settings.admin_username,
                    password_hash=passwords.hash(settings.admin_password),
                )
            )
            db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    create_admin()
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(static_dir / "index.html")


@app.get("/api/health")
def health(db: Session = Depends(db_session)):
    try:
        db.execute(text("SELECT 1"))
        cache.ping()
        return {"status": "ok", "domain": settings.domain, "mysql": "ok", "redis": "ok"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/login")
def login(body: LoginRequest, db: Session = Depends(db_session)):
    user = db.scalar(select(User).where(User.username == body.username))
    if not user or not passwords.verify(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = secrets.token_urlsafe(32)
    cache.setex(f"token:{token}", settings.token_ttl_seconds, user.username)
    return {"token": token, "expires_in": settings.token_ttl_seconds}


@app.put("/api/code", dependencies=[Depends(require_user)])
def upsert_code(body: CodeUpsert, db: Session = Depends(db_session)):
    statement = insert(CodeDocument).values(**body.model_dump())
    statement = statement.on_duplicate_key_update(
        language=statement.inserted.language,
        content=statement.inserted.content,
        updated_at=func.now(),
    )
    db.execute(statement)
    db.commit()
    cache.incr("search:version")
    return {"status": "indexed", "repository": body.repository, "path": body.path}


@app.delete("/api/code", dependencies=[Depends(require_user)])
def remove_code(
    repository: str,
    path: str,
    db: Session = Depends(db_session),
):
    result = db.execute(
        delete(CodeDocument).where(
            CodeDocument.repository == repository, CodeDocument.path == path
        )
    )
    db.commit()
    cache.incr("search:version")
    return {"status": "deleted", "count": result.rowcount}


@app.get("/api/search", dependencies=[Depends(require_user)])
def search_code(
    q: str = Query(min_length=1, max_length=200),
    repository: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(db_session),
):
    version = cache.get("search:version") or "0"
    raw_key = f"{version}:{q}:{repository or ''}:{limit}"
    cache_key = "search:" + hashlib.sha256(raw_key.encode()).hexdigest()
    cached = cache.get(cache_key)
    if cached:
        return {"cached": True, "items": json.loads(cached)}

    sql = """
        SELECT id, repository, path, language,
               MATCH(repository, path, content) AGAINST (:query IN BOOLEAN MODE) AS score,
               LEFT(content, 500) AS snippet
        FROM code_documents
        WHERE MATCH(repository, path, content) AGAINST (:query IN BOOLEAN MODE)
          AND (:repository IS NULL OR repository = :repository)
        ORDER BY score DESC, updated_at DESC
        LIMIT :limit
    """
    rows = db.execute(
        text(sql),
        {"query": q, "repository": repository, "limit": limit},
    ).mappings()
    items = [
        {
            **dict(row),
            "score": float(row["score"]) if row["score"] is not None else 0.0,
        }
        for row in rows
    ]
    cache.setex(cache_key, settings.search_cache_seconds, json.dumps(items))
    return {"cached": False, "items": items}

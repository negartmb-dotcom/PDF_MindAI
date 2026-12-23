"""SQLAlchemy database connection; supports free external PostgreSQL providers."""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import DB_PATH, DATABASE_URL

url = DATABASE_URL or f'sqlite:///{DB_PATH.as_posix()}'
if url.startswith('postgres://'):
    url = 'postgresql+psycopg://' + url[len('postgres://'):]
elif url.startswith('postgresql://'):
    url = 'postgresql+psycopg://' + url[len('postgresql://'):]
elif url.startswith('postgresql+psycopg2://'):
    url = 'postgresql+psycopg://' + url[len('postgresql+psycopg2://'):]
connect_args = {'check_same_thread': False} if url.startswith('sqlite') else {}
engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

class Base(DeclarativeBase):
    pass

def init_db():
    from . import models  # noqa: F401
    Base.metadata.create_all(bind=engine)

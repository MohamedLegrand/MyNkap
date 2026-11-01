from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# Durcissement anti-saturation de la base (DoS) — appliqué uniquement sur
# PostgreSQL (la prod). En dev/test sur SQLite, les pools StaticPool/
# SingletonThreadPool rejettent pool_size et les options psycopg2 n'ont pas
# de sens : on garde alors un moteur simple.
_url = settings.sync_database_url
if _url.startswith("postgresql"):
    engine = create_engine(
        _url,
        pool_pre_ping=True,
        # Pool borné et explicite : au plus 30 connexions, et on échoue vite
        # (10 s) au lieu d'empiler les requêtes 30 s par défaut sous charge.
        pool_size=10,
        max_overflow=20,
        pool_timeout=10,
        pool_recycle=1800,
        # statement_timeout : tue toute requête qui dépasse 30 s — empêche
        # qu'une requête pathologique (ou une attaque) garde une connexion
        # indéfiniment et finisse par épuiser le pool. 30 s reste large pour
        # toute requête légitime (les tâches de fond font des requêtes
        # courtes, le rendu PDF est du CPU, pas du SQL).
        connect_args={"options": "-c statement_timeout=30000"},
    )
else:
    engine = create_engine(_url, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# Dépendance pour obtenir la session de base de données dans les endpoints FastAPI
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

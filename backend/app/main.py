import logging
import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.exceptions import MyNkapException
from app.core.limiter import limiter
from app.core import models_registry  # noqa: F401 (enregistre toutes les tables/relations)
from app.modules.auth.router import router as auth_router
from app.modules.comptes.router import router as comptes_router
from app.modules.transactions.router import router as transactions_router
from app.modules.dettes.router import router as dettes_router
from app.modules.budgets.router import router as budgets_router
from app.modules.epargne.router import router as epargne_router
from app.modules.jarvis.router import router as jarvis_router
from app.modules.analyse.router import router as analyse_router
from app.modules.plans.router import router as plans_router
from app.modules.rapports.router import router as rapports_router
from app.modules.admin.router import router as admin_router
from app.modules.notifications.router import router as notifications_router
from app.modules.tontines.router import router as tontines_router
from app.modules.avis.router import router as avis_router
from app.modules.recharges.router import router as recharges_router
from app.modules.relances.router import router as relances_router
from app.modules.emails.router import router as emails_router
from app.modules.push.router import router as push_router
from app.modules.astuces.router import router as astuces_router
from app.modules.alertes.router import router as alertes_router
from app.modules.sms.router import router as sms_router

logger = logging.getLogger(__name__)

# Le schéma de la base de données est géré par Alembic (voir backend/alembic/).
# Lancer `alembic upgrade head` avant de démarrer l'API.

# Documentation interactive (Swagger/ReDoc) et schéma OpenAPI : publiés en
# développement seulement — en production ils exposeraient tout le plan de
# l'API (routes admin incluses) à quiconque, sans aucune authentification.
_est_dev = settings.ENVIRONMENT.lower() == "development"

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="0.1.0",
    openapi_url=f"{settings.API_V1_STR}/openapi.json" if _est_dev else None,
    docs_url="/docs" if _est_dev else None,
    redoc_url="/redoc" if _est_dev else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


class EntetesSecuriteMiddleware(BaseHTTPMiddleware):
    """
    En-têtes de durcissement absents par défaut chez FastAPI/Starlette —
    aucun n'est spécifique à une route, donc posés une fois ici plutôt que
    dupliqués partout. HSTS est sans effet en HTTP simple (dev local) et ne
    présente aucun risque à être toujours présent : les navigateurs
    l'ignorent hors HTTPS.
    """

    async def dispatch(self, request: Request, call_next):
        reponse = await call_next(request)
        reponse.headers["X-Content-Type-Options"] = "nosniff"
        reponse.headers["X-Frame-Options"] = "DENY"
        reponse.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        reponse.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        reponse.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        return reponse


app.add_middleware(EntetesSecuriteMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Photos de profil uploadées (voir auth.router, POST /auth/profile/photo) —
# stockage local pour l'instant, servi tel quel (voir AVATARS_DOSSIER).
os.makedirs(settings.AVATARS_DOSSIER, exist_ok=True)
app.mount("/avatars", StaticFiles(directory=settings.AVATARS_DOSSIER), name="avatars")

@app.exception_handler(MyNkapException)
def mynkap_exception_handler(_request: Request, exc: MyNkapException):
    # Jamais str(exc) dans la réponse : un futur module qui lève
    # MyNkapException avec un détail interne (requête SQL, chemin de
    # fichier...) ne doit jamais l'exposer tel quel au frontend. Le détail
    # réel part dans les logs serveur, jamais dans la réponse HTTP.
    logger.warning("MyNkapException non gérée spécifiquement : %s", exc)
    return JSONResponse(status_code=400, content={"detail": "Une erreur est survenue, veuillez réessayer."})

# Enregistrement des points d'accès (routes)
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(comptes_router, prefix=settings.API_V1_STR)
app.include_router(transactions_router, prefix=settings.API_V1_STR)
app.include_router(dettes_router, prefix=settings.API_V1_STR)
app.include_router(budgets_router, prefix=settings.API_V1_STR)
app.include_router(epargne_router, prefix=settings.API_V1_STR)
app.include_router(jarvis_router, prefix=settings.API_V1_STR)
app.include_router(analyse_router, prefix=settings.API_V1_STR)
app.include_router(plans_router, prefix=settings.API_V1_STR)
app.include_router(rapports_router, prefix=settings.API_V1_STR)
app.include_router(admin_router, prefix=settings.API_V1_STR)
app.include_router(notifications_router, prefix=settings.API_V1_STR)
app.include_router(tontines_router, prefix=settings.API_V1_STR)
app.include_router(avis_router, prefix=settings.API_V1_STR)
app.include_router(recharges_router, prefix=settings.API_V1_STR)
app.include_router(relances_router, prefix=settings.API_V1_STR)
app.include_router(emails_router, prefix=settings.API_V1_STR)
app.include_router(push_router, prefix=settings.API_V1_STR)
app.include_router(astuces_router, prefix=settings.API_V1_STR)
app.include_router(alertes_router, prefix=settings.API_V1_STR)
app.include_router(sms_router, prefix=settings.API_V1_STR)


@app.get("/")
def read_root():
    return {"message": f"Bienvenue sur l'API de {settings.PROJECT_NAME}"}

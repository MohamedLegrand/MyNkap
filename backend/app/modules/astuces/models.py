from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint

from app.core.database import Base
from app.core.time import maintenant_utc


class AstuceEnvoyee(Base):
    """Astuce « Le saviez-vous ? » déjà envoyée à un client — jamais deux fois la même."""
    __tablename__ = "astuces_envoyees"
    __table_args__ = (UniqueConstraint("id_client", "code", name="uq_astuce_client_code"),)

    id_astuce_envoyee = Column(Integer, primary_key=True, index=True)
    id_client = Column(Integer, ForeignKey("clients.id_client", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String(40), nullable=False)
    date_envoi = Column(DateTime, default=maintenant_utc, nullable=False)


class EncouragementEnvoye(Base):
    """Message d'encouragement hebdomadaire envoyé à un client qui saisit
    régulièrement. `serie` = nombre de semaines régulières d'affilée."""
    __tablename__ = "encouragements_envoyes"

    id_encouragement = Column(Integer, primary_key=True, index=True)
    id_client = Column(Integer, ForeignKey("clients.id_client", ondelete="CASCADE"), nullable=False, index=True)
    serie = Column(Integer, nullable=False, default=1)
    jours_actifs = Column(Integer, nullable=False)
    nb_operations = Column(Integer, nullable=False)
    date_envoi = Column(DateTime, default=maintenant_utc, nullable=False)

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint

from app.core.database import Base
from app.core.time import maintenant_utc


class SmsImporte(Base):
    """
    Trace de chaque SMS d'opérateur déjà traité pour un client : le
    téléphone renvoie les SMS des derniers jours à chaque synchronisation,
    et l'empreinte garantit qu'un même SMS ne crée jamais deux transactions.

    Le texte du SMS n'est PAS conservé : seulement son empreinte SHA-256,
    le résultat du traitement et la transaction créée.

    - statut : AJOUTEE, IGNOREE (pas une opération d'argent : code,
      publicité, échec…), SOLDE_INSUFFISANT, AUCUN_COMPTE.
    """
    __tablename__ = "sms_importes"
    __table_args__ = (
        UniqueConstraint("id_client", "empreinte", name="uq_sms_importes_client_empreinte"),
    )

    id_sms = Column(Integer, primary_key=True, index=True)
    id_client = Column(Integer, ForeignKey("clients.id_client", ondelete="CASCADE"), nullable=False, index=True)
    empreinte = Column(String(64), nullable=False)
    statut = Column(String(20), nullable=False)
    id_transaction = Column(Integer, ForeignKey("transactions.id_transaction"), nullable=True)
    date_import = Column(DateTime, default=maintenant_utc, nullable=False)

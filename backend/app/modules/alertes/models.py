from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String

from app.core.database import Base
from app.core.time import maintenant_utc


class AlerteDepenseEnvoyee(Base):
    """
    Trace de chaque alerte de dépense signalée à un client, pour ne pas
    répéter la même alerte dans le mois (anti-spam) et espacer les e-mails.

    - type : RUPTURE (un compte va tomber à zéro avant la fin du mois) ou
      DERAPAGE (une catégorie coûte nettement plus que d'habitude) ;
    - cle : id du compte (RUPTURE) ou nom de la catégorie (DERAPAGE) ;
    - mois : « AAAA-MM », une même alerte n'est signalée qu'une fois par mois ;
    - par_email : vrai si l'alerte figurait dans un e-mail envoyé.
    """
    __tablename__ = "alertes_depenses_envoyees"

    id_alerte = Column(Integer, primary_key=True, index=True)
    id_client = Column(Integer, ForeignKey("clients.id_client", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String(20), nullable=False)
    cle = Column(String(120), nullable=False)
    mois = Column(String(7), nullable=False)
    par_email = Column(Boolean, nullable=False, default=False)
    date_envoi = Column(DateTime, default=maintenant_utc, nullable=False)

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.time import maintenant_utc


class AppareilPush(Base):
    """
    Téléphone (ou navigateur) d'un client capable de recevoir des
    notifications push via Firebase Cloud Messaging. Un client peut en avoir
    plusieurs (Android + autre téléphone…) : chaque notification part vers
    tous. Le jeton est fourni par Firebase côté appareil ; il change parfois
    (réinstallation), d'où l'unicité sur le jeton et non sur le client.
    """
    __tablename__ = "appareils_push"

    id_appareil = Column(Integer, primary_key=True, index=True)
    id_client = Column(Integer, ForeignKey("clients.id_client", ondelete="CASCADE"), nullable=False, index=True)
    token = Column(String(512), unique=True, index=True, nullable=False)
    plateforme = Column(String(20), nullable=False)  # android, ios, web
    date_creation = Column(DateTime, default=maintenant_utc, nullable=False)
    date_derniere_utilisation = Column(DateTime, default=maintenant_utc, nullable=False)

    client = relationship("Client", back_populates="appareils_push")

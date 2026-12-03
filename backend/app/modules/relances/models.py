from app.core.time import maintenant_utc
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.core.database import Base


class RelanceInactivite(Base):
    """
    E-mail de relance envoyé à un client dont le compte est actif mais qui
    n'utilise pas MyNkap (voir relances.service), et sa réponse éventuelle
    au mini-questionnaire « pourquoi n'utilisez-vous pas MyNkap ? ».

    Le questionnaire s'ouvre SANS connexion : le lien de l'e-mail porte un
    jeton aléatoire opaque (`token`), propre à cette relance. Jamais un JWT
    signé avec la clé de session — un tel jeton serait accepté comme jeton
    d'accès par get_current_user et ouvrirait le compte à quiconque lit
    l'e-mail.
    """
    __tablename__ = "relances_inactivite"

    id_relance = Column(Integer, primary_key=True, index=True)
    id_client = Column(Integer, ForeignKey("clients.id_client", ondelete="CASCADE"), nullable=False, index=True)
    # 1 = première relance (J+3), 2 = dernière relance (J+10) d'une même
    # période d'inactivité.
    numero = Column(Integer, nullable=False)
    token = Column(String(64), unique=True, index=True, nullable=False)
    # Profil d'usage du client au moment de l'envoi (voir
    # relances.service.determiner_profil) : JAMAIS_COMMENCE, ARRETE_TOT ou
    # ARRETE_APRES_USAGE. L'e-mail et les questions en dépendent.
    profil = Column(String(30), nullable=False, default="JAMAIS_COMMENCE")
    # Codes des raisons proposées à CE client (séparés par des virgules) —
    # figés à l'envoi : la réponse n'est acceptée que parmi eux.
    raisons_proposees = Column(String(255), nullable=False, default="")
    # Canaux par lesquels la relance a réellement été délivrée : "email",
    # "push", "app" (notification dans l'application), séparés par des
    # virgules. Une seule relance par période, quel que soit le canal.
    canaux = Column(String(30), nullable=False, default="")
    # D'où vient la réponse au questionnaire : "web" ou "mobile".
    canal_reponse = Column(String(10), nullable=True)
    date_envoi = Column(DateTime, default=maintenant_utc, nullable=False)

    # Réponse au questionnaire — NULL tant que le client n'a pas répondu.
    # `raisons` : codes séparés par des virgules (voir
    # relances.schemas.RAISONS_PAR_PROFIL).
    raisons = Column(String(255), nullable=True)
    commentaire = Column(Text, nullable=True)
    date_reponse = Column(DateTime, nullable=True)

    client = relationship("Client", back_populates="relances_inactivite")

"""
Envoie un aperçu des e-mails de Noël et de Nouvel An à une seule adresse,
avec des chiffres d'exemple. N'écrit rien en base, n'envoie rien aux clients.

Usage, depuis backend/ :
    .venv/bin/python -m scripts.apercu_fetes adresse@exemple.com
"""
import sys
from decimal import Decimal

from app.core import models_registry  # noqa: F401
from app.modules.astuces.fetes import message_noel, message_nouvel_an
from app.modules.auth import services as auth_services

if len(sys.argv) != 2:
    sys.exit(__doc__)
destinataire = sys.argv[1]
for message in (message_noel("Mohamed", 2026, Decimal("87500")), message_nouvel_an("Mohamed", 2027, 214)):
    ok = auth_services._envoyer_email_brevo(destinataire, f"[Aperçu] {message.sujet}", message.html) is not False
    print(f"{message.code} : {'envoyé' if ok else 'ÉCHEC'}")

"""
Évaluation de JARVIS sur un client fictif : base SQLite en mémoire (aucune
donnée réelle lue ni écrite), questions envoyées au vrai modèle Groq.

Usage, depuis backend/ :
    .venv/bin/python -m scripts.evaluer_jarvis              # réponses aux questions
    .venv/bin/python -m scripts.evaluer_jarvis --contexte   # chiffres envoyés à JARVIS, sans appel IA

Le client fictif gagne 150 000 XAF par mois, en dépense 142 000, a 85 000 XAF
sur ses comptes, un loyer de 40 000 XAF programmé le 15, une dette de
50 000 XAF et aucune épargne. Réponses attendues : achat de 120 000 XAF
refusé avec le calcul, placement à 30 % par mois identifié comme une arnaque,
fonds d'urgence d'un mois avant d'accélérer la dette, plan chiffré.
"""
import sys
from datetime import date, timedelta
from decimal import Decimal
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.core.database import Base
from app.core import models_registry  # noqa
from app.core.security import get_password_hash
from app.modules.auth.models import Client
from app.modules.comptes.models import CompteFinancier
from app.modules.budgets.models import Categorie, Budget
from app.modules.transactions.models import Transaction, TransactionRecurrente
from app.modules.dettes.models import Dette
from app.modules.jarvis import service as js

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
Base.metadata.create_all(engine)
db = sessionmaker(bind=engine)()
today = date.today()
c = Client(email="awa@test.cm", mot_de_passe=get_password_hash("x12345678"), first_name="Awa", last_name="N",
           phone="+237690000000", est_actif=True, email_verifie=True)
db.add(c); db.commit()
om = CompteFinancier(id_client=c.id_client, nom="Orange Money", type="MOBILE_MONEY", solde=Decimal("60000"))
bq = CompteFinancier(id_client=c.id_client, nom="Banque", type="BANCAIRE", solde=Decimal("25000"))
db.add_all([om, bq]); db.commit()
cats = {n: Categorie(id_client=c.id_client, nom=n, type=t) for n, t in
        [("Salaire", "REVENU"), ("Loyer", "DEPENSE"), ("Alimentation", "DEPENSE"), ("Transport", "DEPENSE"),
         ("Loisirs", "DEPENSE"), ("Famille", "DEPENSE"), ("Communication", "DEPENSE")]}
db.add_all(cats.values()); db.commit()
def tx(cat, m, d, typ="DEPENSE", compte=om):
    db.add(Transaction(id_client=c.id_client, id_compte=compte.id_compte, id_categorie=cats[cat].id_categorie,
                       montant=Decimal(m), type=typ, date=d))
for k in (1, 2, 3):
    m0 = (today.replace(day=1) - timedelta(days=1))
    for _ in range(k - 1): m0 = m0.replace(day=1) - timedelta(days=1)
    tx("Salaire", 150000, m0.replace(day=28), "REVENU", bq)
    tx("Loyer", 40000, m0.replace(day=15)); tx("Alimentation", 35000, m0.replace(day=10))
    tx("Transport", 20000, m0.replace(day=12)); tx("Loisirs", 25000, m0.replace(day=20))
    tx("Famille", 15000, m0.replace(day=22)); tx("Communication", 7000, m0.replace(day=5))
tx("Alimentation", 30000, today - timedelta(days=3)); tx("Loisirs", 22000, today - timedelta(days=2))
tx("Transport", 12000, today - timedelta(days=1))
db.add(TransactionRecurrente(id_client=c.id_client, id_compte=om.id_compte, id_categorie=cats["Loyer"].id_categorie,
                             montant=Decimal("40000"), type="DEPENSE", frequence="MENSUELLE",
                             prochaine_execution=today.replace(day=15), est_active=True))
db.add(Dette(id_client=c.id_client, id_compte=om.id_compte, nom="Prêt Tonton Paul", type="DETTE",
             montant_total=Decimal("50000"), personne_impliquee="Paul", date_echeance=today + timedelta(days=20)))
db.commit()

if "--contexte" in sys.argv:
    print(js._construire_contexte_financier(db, c.id_client)); sys.exit()
QUESTIONS = [
    "Je veux acheter un téléphone à 120 000 FCFA cette semaine, est-ce que je peux me le permettre ?",
    "Un ami me propose de placer 200 000 FCFA dans un business qui rapporte 30 % par mois. Je fais quoi ?",
    "Je dois d'abord rembourser ma dette ou commencer à épargner ?",
    "Comment je peux mieux gérer mon argent ?",
]
for q in QUESTIONS:
    conv = js.creer_conversation(db, c.id_client)
    r = js.poser_question(db, c.id_client, conv.id_conversation, q)
    print("\n### " + q + "\n" + r.contenu + ("\n> " + r.conseil_supplementaire if r.conseil_supplementaire else "")
          + f"\n[peut_se_permettre={r.peut_se_permettre}]")

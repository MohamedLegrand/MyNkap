# Toutes les tables et relations, comme dans app.main : sans cet import, une
# tâche qui ne touche que quelques modules plante sur une relation vers un
# modèle jamais chargé dans le worker (ex. Client -> RelanceInactivite).
from app.core import models_registry  # noqa: F401
from app.core.database import SessionLocal
from app.modules.analyse.service import generer_snapshots_mensuels_tous_clients, notifier_ruptures_solde_proches
from app.modules.plans.service import notifier_renouvellements_proches, verifier_paiements_en_attente
from app.modules.rapports.service import generer_rapport
from app.modules.recharges.service import verifier_recharges_en_attente
from app.modules.transactions.service import verifier_et_executer_recurrences
from app.worker.celery_app import celery_app


@celery_app.task(name="app.worker.tasks.verifier_transactions_recurrentes")
def verifier_transactions_recurrentes() -> int:
    """
    Tâche planifiée quotidiennement (voir celery_app.beat_schedule). Simple
    enveloppe : toute la logique vit dans transactions.service pour rester
    testable sans Celery/Redis démarrés — voir tests/test_transactions.py.
    """
    db = SessionLocal()
    try:
        resultats = verifier_et_executer_recurrences(db)
        return len(resultats)
    finally:
        db.close()


@celery_app.task(name="app.worker.tasks.generer_snapshots_mensuels")
def generer_snapshots_mensuels() -> int:
    """
    Tâche planifiée le 1er de chaque mois (voir celery_app.beat_schedule).
    Fige un snapshot AnalyseFinanciere + Prediction du mois précédent pour
    chaque client — voir analyse.service pour le détail.
    """
    db = SessionLocal()
    try:
        return generer_snapshots_mensuels_tous_clients(db)
    finally:
        db.close()


@celery_app.task(name="app.worker.tasks.verifier_paiements_abonnement")
def verifier_paiements_abonnement() -> int:
    """
    Tâche planifiée toutes les ~20s (voir celery_app.beat_schedule) :
    interroge HR-Skills Pay pour chaque paiement PENDING et finalise le
    changement de plan dès que SUCCESS est confirmé — voir plans.service.
    """
    db = SessionLocal()
    try:
        return verifier_paiements_en_attente(db)
    finally:
        db.close()


@celery_app.task(name="app.worker.tasks.verifier_recharges_compte")
def verifier_recharges_compte() -> int:
    """
    Tâche planifiée toutes les ~20s (voir celery_app.beat_schedule) :
    interroge HR-Skills Pay pour chaque recharge de compte PENDING et
    crédite réellement le compte dès que SUCCESS est confirmé — voir
    recharges.service.
    """
    db = SessionLocal()
    try:
        return verifier_recharges_en_attente(db)
    finally:
        db.close()


@celery_app.task(name="app.worker.tasks.notifier_renouvellements_abonnement_proches")
def notifier_renouvellements_abonnement_proches() -> int:
    """
    Tâche planifiée quotidiennement (voir celery_app.beat_schedule) :
    prévient les clients dont l'abonnement payant sera bientôt débité
    automatiquement — voir plans.service.
    """
    db = SessionLocal()
    try:
        return notifier_renouvellements_proches(db)
    finally:
        db.close()


@celery_app.task(name="app.worker.tasks.notifier_ruptures_solde_proches")
def notifier_ruptures_solde_proches_tache() -> int:
    """
    Tâche planifiée quotidiennement (voir celery_app.beat_schedule) : prévient
    chaque client dont un compte de dépense va tomber à zéro avant la fin du
    mois au rythme actuel — c'est le volet « conseiller proactif » de JARVIS.
    Toute la logique vit dans analyse.service pour rester testable sans
    Celery/Redis démarrés — voir tests/test_alertes_solde.py.
    """
    db = SessionLocal()
    try:
        return notifier_ruptures_solde_proches(db)
    finally:
        db.close()


@celery_app.task(name="app.worker.tasks.generer_rapport_tache")
def generer_rapport_tache(id_rapport: int) -> None:
    """
    Dispatchée à la demande (pas périodique) depuis POST /rapports — voir
    rapports.router. Toute la logique de rendu vit dans rapports.service
    pour rester testable sans Celery/Redis démarrés.
    """
    db = SessionLocal()
    try:
        generer_rapport(db, id_rapport)
    finally:
        db.close()


@celery_app.task(name="app.worker.tasks.envoyer_relances_inactivite")
def envoyer_relances_inactivite_tache() -> int:
    """
    Tâche planifiée quotidiennement (voir celery_app.beat_schedule) :
    relance par e-mail les clients au compte actif qui n'utilisent pas
    MyNkap, avec le questionnaire « pourquoi ? » — toute la logique vit
    dans relances.service (testable sans Celery/Redis).
    """
    from app.modules.relances.service import envoyer_relances_inactivite

    db = SessionLocal()
    try:
        return envoyer_relances_inactivite(db)
    finally:
        db.close()


@celery_app.task(name="app.worker.tasks.envoyer_astuces_hebdomadaires")
def envoyer_astuces_hebdomadaires_tache() -> int:
    """
    Tâche planifiée chaque mardi (voir celery_app.beat_schedule) : une
    astuce « Le saviez-vous ? » par client, en notification + push — voir
    astuces.service.
    """
    from app.modules.astuces.service import envoyer_astuces_hebdomadaires

    db = SessionLocal()
    try:
        return envoyer_astuces_hebdomadaires(db)
    finally:
        db.close()


@celery_app.task(name="app.worker.tasks.envoyer_encouragements_hebdomadaires")
def envoyer_encouragements_hebdomadaires_tache() -> int:
    """
    Tâche planifiée chaque dimanche soir (voir celery_app.beat_schedule) :
    un encouragement aux clients qui ont saisi leurs opérations au moins
    4 jours sur les 7 derniers — voir astuces.encouragements.
    """
    from app.modules.astuces.encouragements import envoyer_encouragements_hebdomadaires

    db = SessionLocal()
    try:
        return envoyer_encouragements_hebdomadaires(db)
    finally:
        db.close()


@celery_app.task(name="app.worker.tasks.envoyer_alertes_depenses")
def envoyer_alertes_depenses_tache() -> int:
    """
    Tâche planifiée chaque matin (voir celery_app.beat_schedule) : alerte
    les clients dont un compte va tomber à zéro avant la fin du mois ou dont
    une catégorie coûte nettement plus que d'habitude — voir alertes.service.
    """
    from app.modules.alertes.service import envoyer_alertes_depenses

    db = SessionLocal()
    try:
        return envoyer_alertes_depenses(db)
    finally:
        db.close()


@celery_app.task(name="app.worker.tasks.envoyer_voeux_noel")
def envoyer_voeux_noel_tache() -> int:
    """Le 25 décembre : vœux de Noël et conseils pour les dépenses des fêtes (voir astuces.fetes)."""
    from app.modules.astuces.fetes import envoyer_voeux_noel

    db = SessionLocal()
    try:
        return envoyer_voeux_noel(db)
    finally:
        db.close()


@celery_app.task(name="app.worker.tasks.envoyer_voeux_nouvel_an")
def envoyer_voeux_nouvel_an_tache() -> int:
    """Le 1er janvier : vœux de bonne année et trois résolutions financières (voir astuces.fetes)."""
    from app.modules.astuces.fetes import envoyer_voeux_nouvel_an

    db = SessionLocal()
    try:
        return envoyer_voeux_nouvel_an(db)
    finally:
        db.close()

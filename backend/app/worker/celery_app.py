from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

# Un seul beat scheduler doit tourner à la fois (déploiement Celery Beat
# standard) — c'est ce qui rend inutile un verrou distribué inter-process
# pour verifier_et_executer_recurrences (voir transactions.service).
celery_app = Celery(
    "mynkap",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.worker.tasks"],
)

celery_app.conf.beat_schedule = {
    "verifier-transactions-recurrentes-quotidien": {
        "task": "app.worker.tasks.verifier_transactions_recurrentes",
        # 00h05 chaque jour : après minuit pour éviter toute ambiguïté de
        # fuseau horaire sur "le jour J", avant les heures d'usage typique.
        "schedule": crontab(hour=0, minute=5),
    },
    "generer-snapshots-mensuels": {
        "task": "app.worker.tasks.generer_snapshots_mensuels",
        # Le 1er de chaque mois, après la vérification quotidienne des
        # récurrences du même jour (00h05) pour partir de données à jour.
        "schedule": crontab(day_of_month=1, hour=1, minute=0),
    },
    "verifier-paiements-abonnement": {
        "task": "app.worker.tasks.verifier_paiements_abonnement",
        # Cadence bien plus rapide que les autres tâches (secondes, pas
        # jours) : un client attend la confirmation de son paiement en
        # direct, contrairement aux snapshots mensuels/récurrences.
        "schedule": 20.0,
    },
    "verifier-recharges-compte": {
        "task": "app.worker.tasks.verifier_recharges_compte",
        # Même cadence que les paiements d'abonnement — un client attend la
        # confirmation de sa recharge en direct.
        "schedule": 20.0,
    },
    "notifier-renouvellements-abonnement-proches": {
        "task": "app.worker.tasks.notifier_renouvellements_abonnement_proches",
        # 00h10, juste après la vérification quotidienne des récurrences
        # (00h05) — une échéance se compte en jours, pas besoin de plus.
        "schedule": crontab(hour=0, minute=10),
    },
    "notifier-ruptures-solde-proches": {
        "task": "app.worker.tasks.notifier_ruptures_solde_proches",
        # 00h15, après les récurrences du jour (00h05) pour projeter sur des
        # soldes à jour. Une rupture de solde se compte en jours : une passe
        # quotidienne suffit (et l'anti-spam évite de re-notifier chaque jour).
        "schedule": crontab(hour=0, minute=15),
    },
    "envoyer-relances-inactivite": {
        "task": "app.worker.tasks.envoyer_relances_inactivite",
        # 9h UTC = 10h à Douala/Yaoundé : un e-mail lu en journée, pas
        # enterré sous ceux de la nuit.
        "schedule": crontab(hour=9, minute=0),
    },
    "envoyer-astuces-hebdomadaires": {
        "task": "app.worker.tasks.envoyer_astuces_hebdomadaires",
        # Mardi 9h30 UTC (10h30 à Douala), une demi-heure après les
        # relances du jour : un client relancé n'a pas d'astuce en plus.
        "schedule": crontab(day_of_week=2, hour=9, minute=30),
    },
    "envoyer-encouragements-hebdomadaires": {
        "task": "app.worker.tasks.envoyer_encouragements_hebdomadaires",
        # Dimanche 18h UTC = 19h à Douala : le bilan de la semaine écoulée,
        # quand la semaine se termine.
        "schedule": crontab(day_of_week=0, hour=18, minute=0),
    },
    "envoyer-voeux-noel": {
        "task": "app.worker.tasks.envoyer_voeux_noel",
        # Minuit pile à Douala le 25 décembre = 24 décembre à 23h UTC.
        "schedule": crontab(month_of_year=12, day_of_month=24, hour=23, minute=0),
    },
    "envoyer-voeux-nouvel-an": {
        "task": "app.worker.tasks.envoyer_voeux_nouvel_an",
        # Minuit pile à Douala le 1er janvier = 31 décembre à 23h UTC.
        "schedule": crontab(month_of_year=12, day_of_month=31, hour=23, minute=0),
    },
    "envoyer-alertes-depenses": {
        "task": "app.worker.tasks.envoyer_alertes_depenses",
        # 7h UTC = 8h à Douala : l'alerte arrive avant les dépenses de la
        # journée, après les projections de solde de la nuit (00h15).
        "schedule": crontab(hour=7, minute=0),
    },
}
celery_app.conf.timezone = "UTC"

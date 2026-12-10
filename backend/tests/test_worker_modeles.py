"""Le worker Celery doit pouvoir utiliser les modèles sans passer par app.main."""
import subprocess
import sys


def test_le_worker_charge_toutes_les_relations():
    # Processus neuf : seul le module des tâches est importé, comme dans Celery.
    code = "import app.worker.tasks; from sqlalchemy.orm import configure_mappers; configure_mappers()"
    resultat = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert resultat.returncode == 0, resultat.stderr[-2000:]

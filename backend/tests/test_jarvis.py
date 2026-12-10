from datetime import date, timedelta
from app.core.time import maintenant_utc
from decimal import Decimal

import app.modules.jarvis.service as jarvis_service
import app.modules.jarvis.router as jarvis_router
from app.modules.plans import service as plans_service
from tests.conftest import TestingSessionLocal
from tests.conftest import se_connecter


def _upgrader_plan(id_client, nom_plan):
    """Passe directement par le service (jamais par HR-Skills Pay) — voir
    test_dettes.py pour le détail du partage de connexion StaticPool."""
    session = TestingSessionLocal()
    try:
        plans_service.changer_plan(session, id_client, nom_plan, "MENSUEL")
    finally:
        session.close()


def _register_and_login(client, email="jarvis.test@example.com", mot_de_passe="motdepasse123"):
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "mot_de_passe": mot_de_passe,
            "first_name": "Jarvis",
            "last_name": "Test",
            "phone": "+237600000000",
        },
    )
    access_token = se_connecter(client, email, mot_de_passe).json()["access_token"]
    headers = {"Authorization": f"Bearer {access_token}"}

    # JARVIS est réservé au palier PREMIUM (voir module Plans/Abonnement)
    # — un client GRATUIT/ESSENTIEL recevrait 403 partout ici.
    id_client = client.get("/api/v1/auth/me", headers=headers).json()["id_client"]
    _upgrader_plan(id_client, "PREMIUM")
    return headers


def _reponse_groq(**overrides):
    donnees = {
        "contenu": "Oui, vous pouvez vous permettre cette dépense.",
        "necessite_clarification": False,
        "options_suggerees": None,
        "peut_se_permettre": True,
        "montant_suggere": 5000,
        "conseil_supplementaire": "Pensez à garder une réserve.",
        "actions": [],
    }
    donnees.update(overrides)
    return donnees


def test_crud_conversation(client):
    headers = _register_and_login(client)

    creation = client.post("/api/v1/jarvis/conversations", json={"titre": "Question budget"}, headers=headers)
    assert creation.status_code == 201
    conversation = creation.json()
    assert conversation["titre"] == "Question budget"

    liste = client.get("/api/v1/jarvis/conversations", headers=headers).json()
    assert len(liste) == 1

    detail = client.get(f"/api/v1/jarvis/conversations/{conversation['id_conversation']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["messages"] == []

    suppression = client.delete(f"/api/v1/jarvis/conversations/{conversation['id_conversation']}", headers=headers)
    assert suppression.status_code == 204
    apres = client.get(f"/api/v1/jarvis/conversations/{conversation['id_conversation']}", headers=headers)
    assert apres.status_code == 404


def test_conversation_dun_autre_client_renvoie_404(client):
    headers_a = _register_and_login(client, "jarvis.a@example.com")
    headers_b = _register_and_login(client, "jarvis.b@example.com")

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers_a).json()

    reponse = client.get(f"/api/v1/jarvis/conversations/{conversation['id_conversation']}", headers=headers_b)
    assert reponse.status_code == 404


def test_poser_question_cree_question_et_reponse_avec_contexte_financier(client, monkeypatch):
    headers = _register_and_login(client, "jarvis.question@example.com")
    client.post(
        "/api/v1/comptes", json={"nom": "Cash", "type": "ESPECES", "solde_initial": 100000}, headers=headers
    )

    contexte_capture = {}

    def fausse_reponse(system_prompt, historique, question):
        contexte_capture["system_prompt"] = system_prompt
        contexte_capture["historique"] = historique
        contexte_capture["question"] = question
        return _reponse_groq()

    monkeypatch.setattr(jarvis_service, "_appeler_groq", fausse_reponse)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "Puis-je me permettre 5000 XAF de dépense ?"},
        headers=headers,
    )
    assert reponse.status_code == 201
    body = reponse.json()
    assert body["type"] == "REPONSE"
    assert body["peut_se_permettre"] is True
    assert Decimal(body["montant_suggere"]) == Decimal("5000")
    assert body["necessite_clarification"] is False

    # Le contexte financier réel a bien été injecté (pas juste un prompt générique)
    assert "100000" in contexte_capture["system_prompt"]
    assert contexte_capture["historique"] == []
    assert contexte_capture["question"] == "Puis-je me permettre 5000 XAF de dépense ?"

    detail = client.get(f"/api/v1/jarvis/conversations/{conversation['id_conversation']}", headers=headers).json()
    assert len(detail["messages"]) == 2
    assert detail["messages"][0]["type"] == "QUESTION"
    assert detail["messages"][1]["type"] == "REPONSE"
    # Titre auto-rempli à partir de la première question
    assert detail["titre"] == "Puis-je me permettre 5000 XAF de dépense ?"


def test_contexte_financier_inclut_creances_perdues_et_tontines(client, monkeypatch):
    """
    JARVIS ne doit rien oublier du comportement du client : une créance
    jamais remboursée (constatée en perte) et une tontine dont un tour est
    en retard doivent apparaître dans le contexte injecté, même si la
    créance perdue est verrouillée (STATUTS_VERROUILLES) et donc absente
    des listes "actives" habituelles.
    """
    headers = _register_and_login(client, "jarvis.contexte.complet@example.com")
    compte = client.post(
        "/api/v1/comptes", json={"nom": "Cash", "type": "ESPECES", "solde_initial": 100000}, headers=headers
    ).json()

    creance = client.post(
        "/api/v1/dettes",
        json={"id_compte": compte["id_compte"], "type": "CREANCE", "nom": "Prêt à Paul", "montant_total": 15000},
        headers=headers,
    ).json()
    client.post(f"/api/v1/dettes/{creance['id_dette']}/marquer-perte", headers=headers)

    client.post(
        "/api/v1/tontines",
        json={
            "nom": "Tontine du bureau", "montant_cotisation": 5000, "frequence": "HEBDOMADAIRE",
            "date_debut": (date.today() - timedelta(days=1)).isoformat(),
            "membres": [{"nom": "Membre A"}, {"nom": "Membre B"}],
        },
        headers=headers,
    )

    contexte_capture = {}

    def fausse_reponse(system_prompt, historique, question):
        contexte_capture["system_prompt"] = system_prompt
        return _reponse_groq()

    monkeypatch.setattr(jarvis_service, "_appeler_groq", fausse_reponse)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "Je veux prêter de l'argent à un ami, qu'en penses-tu ?"},
        headers=headers,
    )

    prompt = contexte_capture["system_prompt"]
    assert "Prêt à Paul" in prompt
    assert "constatées en perte" in prompt
    assert "Tontine du bureau" in prompt
    assert "cotisation(s) impayée(s)" in prompt


def test_reponse_clarification_avec_options(client, monkeypatch):
    headers = _register_and_login(client, "jarvis.clarification@example.com")

    def fausse_reponse(system_prompt, historique, question):
        return _reponse_groq(
            contenu="De quel type d'achat s'agit-il ?",
            necessite_clarification=True,
            options_suggerees=["Alimentation", "Loisirs", "Autre"],
            peut_se_permettre=None,
            montant_suggere=None,
            conseil_supplementaire=None,
        )

    monkeypatch.setattr(jarvis_service, "_appeler_groq", fausse_reponse)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "Je veux dépenser un peu d'argent"},
        headers=headers,
    )
    body = reponse.json()
    assert body["necessite_clarification"] is True
    assert body["options_suggerees"] == ["Alimentation", "Loisirs", "Autre"]
    assert body["peut_se_permettre"] is None
    assert body["montant_suggere"] is None


def test_service_ia_indisponible_conserve_la_question_et_renvoie_503(client, monkeypatch):
    headers = _register_and_login(client, "jarvis.echec@example.com")

    def echec(system_prompt, historique, question):
        raise jarvis_service.ServiceIAIndisponibleError("timeout")

    monkeypatch.setattr(jarvis_service, "_appeler_groq", echec)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "Une question quelconque"},
        headers=headers,
    )
    assert reponse.status_code == 503

    detail = client.get(f"/api/v1/jarvis/conversations/{conversation['id_conversation']}", headers=headers).json()
    assert len(detail["messages"]) == 1
    assert detail["messages"][0]["type"] == "QUESTION"


# --- Actions proposées par JARVIS (créer transaction / créer compte) ---

def test_jarvis_propose_une_transaction_en_attente_de_confirmation(client, monkeypatch):
    headers = _register_and_login(client, "jarvis.action.tx@example.com")
    compte = client.post(
        "/api/v1/comptes", json={"nom": "MOMO", "type": "MOBILE_MONEY", "solde_initial": 50000}, headers=headers
    ).json()
    categorie = next(
        c for c in client.get("/api/v1/categories", headers=headers).json() if c["type"] == "DEPENSE"
    )

    def fausse_reponse(system_prompt, historique, question):
        # Le catalogue de comptes/catégories réels doit être injecté dans le prompt.
        assert str(compte["id_compte"]) in system_prompt
        assert str(categorie["id_categorie"]) in system_prompt
        return _reponse_groq(
            contenu="Je vais enregistrer votre dépense de 2000 XAF.",
            actions=[{
                "type": "CREER_TRANSACTION", "id_compte": compte["id_compte"],
                "id_categorie": categorie["id_categorie"], "montant": 2000,
                "type_transaction": "DEPENSE", "description": "Courses au marché",
            }],
        )

    monkeypatch.setattr(jarvis_service, "_appeler_groq", fausse_reponse)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "J'ai dépensé 2000 pour manger"},
        headers=headers,
    )
    body = reponse.json()
    assert len(body["actions"]) == 1
    action = body["actions"][0]
    assert action["type_action"] == "CREER_TRANSACTION"
    assert action["statut"] == "EN_ATTENTE"
    assert "2000" in action["resume"]

    # Seul le DEPOT_INITIAL du compte existe pour l'instant — la dépense
    # proposée par JARVIS n'est pas encore confirmée.
    avant = client.get("/api/v1/transactions", headers=headers).json()
    assert len(avant) == 1
    assert avant[0]["type"] == "DEPOT_INITIAL"

    confirmation = client.post(f"/api/v1/jarvis/actions/{action['id_action']}/confirmer", headers=headers)
    assert confirmation.status_code == 200
    assert confirmation.json()["statut"] == "EXECUTE"

    transactions = client.get("/api/v1/transactions", headers=headers).json()
    assert len(transactions) == 2
    depense = next(t for t in transactions if t["type"] == "DEPENSE")
    assert Decimal(depense["montant"]) == Decimal("2000")

    # Une action déjà exécutée ne peut plus être reconfirmée.
    reconfirmation = client.post(f"/api/v1/jarvis/actions/{action['id_action']}/confirmer", headers=headers)
    assert reconfirmation.status_code == 404


def test_jarvis_propose_plusieurs_actions_dans_un_seul_message(client, monkeypatch):
    """
    "Aujourd'hui j'ai fait plusieurs achats" décrit plusieurs transactions
    en une seule phrase — chacune doit ressortir comme une action distincte,
    confirmable indépendamment des autres.
    """
    headers = _register_and_login(client, "jarvis.action.multiple@example.com")
    compte = client.post(
        "/api/v1/comptes", json={"nom": "MOMO", "type": "MOBILE_MONEY", "solde_initial": 50000}, headers=headers
    ).json()
    categorie = next(
        c for c in client.get("/api/v1/categories", headers=headers).json() if c["type"] == "DEPENSE"
    )

    monkeypatch.setattr(
        jarvis_service, "_appeler_groq",
        lambda *a, **k: _reponse_groq(actions=[
            {
                "type": "CREER_TRANSACTION", "id_compte": compte["id_compte"],
                "id_categorie": categorie["id_categorie"], "montant": 2000,
                "type_transaction": "DEPENSE", "description": "Marché",
            },
            {
                "type": "CREER_TRANSACTION", "id_compte": compte["id_compte"],
                "id_categorie": categorie["id_categorie"], "montant": 500,
                "type_transaction": "DEPENSE", "description": "Taxi",
            },
        ]),
    )

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "Aujourd'hui j'ai dépensé 2000 au marché et 500 en taxi"},
        headers=headers,
    )
    actions = reponse.json()["actions"]
    assert len(actions) == 2
    assert {a["statut"] for a in actions} == {"EN_ATTENTE"}

    # Confirmer la première n'affecte pas la seconde.
    client.post(f"/api/v1/jarvis/actions/{actions[0]['id_action']}/confirmer", headers=headers)
    detail = client.get(f"/api/v1/jarvis/conversations/{conversation['id_conversation']}", headers=headers).json()
    actions_apres = detail["messages"][1]["actions"]
    statuts_par_id = {a["id_action"]: a["statut"] for a in actions_apres}
    assert statuts_par_id[actions[0]["id_action"]] == "EXECUTE"
    assert statuts_par_id[actions[1]["id_action"]] == "EN_ATTENTE"

    transactions = client.get("/api/v1/transactions", headers=headers).json()
    depenses = [t for t in transactions if t["type"] == "DEPENSE"]
    assert len(depenses) == 1
    assert Decimal(depenses[0]["montant"]) == Decimal("2000")


def test_jarvis_ignore_une_action_avec_id_compte_hallucine(client, monkeypatch):
    headers = _register_and_login(client, "jarvis.action.hallucination@example.com")

    def fausse_reponse(system_prompt, historique, question):
        return _reponse_groq(actions=[{
            "type": "CREER_TRANSACTION", "id_compte": 999999, "id_categorie": 999999,
            "montant": 2000, "type_transaction": "DEPENSE",
        }])

    monkeypatch.setattr(jarvis_service, "_appeler_groq", fausse_reponse)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "J'ai dépensé 2000 pour manger"},
        headers=headers,
    )
    # Aucune action n'est proposée : l'id_compte n'appartient pas au client.
    assert reponse.json()["actions"] == []


def test_jarvis_propose_creer_un_compte(client, monkeypatch):
    headers = _register_and_login(client, "jarvis.action.compte@example.com")

    def fausse_reponse(system_prompt, historique, question):
        return _reponse_groq(actions=[{
            "type": "CREER_COMPTE", "nom": "Épargne vacances", "type_compte": "EPARGNE",
            "devise": "XAF", "solde_initial": 20000,
        }])

    monkeypatch.setattr(jarvis_service, "_appeler_groq", fausse_reponse)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "Crée-moi un compte épargne vacances avec 20000"},
        headers=headers,
    )
    action = reponse.json()["actions"][0]
    assert action["type_action"] == "CREER_COMPTE"

    confirmation = client.post(f"/api/v1/jarvis/actions/{action['id_action']}/confirmer", headers=headers)
    assert confirmation.status_code == 200

    comptes = client.get("/api/v1/comptes", headers=headers).json()
    assert any(c["nom"] == "Épargne vacances" for c in comptes)


def test_jarvis_propose_un_budget_et_le_client_le_confirme(client, monkeypatch):
    """
    Cas central : un client qui ne sait pas gérer son argent doit pouvoir
    se voir proposer un vrai plan budgétaire (une action CREER_BUDGET par
    catégorie), pas juste un conseil textuel — voir SYSTEM_PROMPT_TEMPLATE.
    """
    headers = _register_and_login(client, "jarvis.action.budget@example.com")
    categorie_alimentation = next(
        c for c in client.get("/api/v1/categories", headers=headers).json()
        if c["type"] == "DEPENSE" and c["nom"] == "Alimentation"
    )

    def fausse_reponse(system_prompt, historique, question):
        assert str(categorie_alimentation["id_categorie"]) in system_prompt
        return _reponse_groq(
            contenu="Je vous propose de démarrer avec un budget Alimentation de 60000 XAF ce mois-ci.",
            actions=[{"type": "CREER_BUDGET", "id_categorie": categorie_alimentation["id_categorie"], "montant_limite": 60000}],
        )

    monkeypatch.setattr(jarvis_service, "_appeler_groq", fausse_reponse)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "Je gagne 200000 par mois mais je ne sais pas comment gérer mon argent"},
        headers=headers,
    )
    action = reponse.json()["actions"][0]
    assert action["type_action"] == "CREER_BUDGET"
    assert "60000" in action["resume"]

    # Aucun budget n'existe encore avant confirmation.
    assert client.get("/api/v1/budgets", headers=headers).json() == []

    confirmation = client.post(f"/api/v1/jarvis/actions/{action['id_action']}/confirmer", headers=headers)
    assert confirmation.status_code == 200
    assert confirmation.json()["statut"] == "EXECUTE"

    budgets = client.get("/api/v1/budgets", headers=headers).json()
    assert len(budgets) == 1
    assert budgets[0]["id_categorie"] == categorie_alimentation["id_categorie"]
    assert Decimal(budgets[0]["montant_limite"]) == Decimal("60000")


def test_jarvis_ne_propose_pas_de_budget_sur_une_categorie_revenu(client, monkeypatch):
    """Un budget n'a de sens que sur une catégorie de dépense — une
    catégorie REVENU hallucinée par erreur ne doit jamais être proposée."""
    headers = _register_and_login(client, "jarvis.action.budget.revenu@example.com")
    categorie_revenu = next(
        c for c in client.get("/api/v1/categories", headers=headers).json() if c["type"] == "REVENU"
    )

    monkeypatch.setattr(
        jarvis_service, "_appeler_groq",
        lambda *a, **k: _reponse_groq(actions=[
            {"type": "CREER_BUDGET", "id_categorie": categorie_revenu["id_categorie"], "montant_limite": 10000}
        ]),
    )

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "Question quelconque"},
        headers=headers,
    )
    assert reponse.json()["actions"] == []


def test_jarvis_propose_une_action_via_le_canal_vocal(client, monkeypatch):
    """
    Le vocal transcrit puis appelle le même poser_question() que le texte
    (voir poser_question_vocale) — les actions proposées doivent donc
    apparaître à l'identique dans la réponse vocale, et rester exécutables
    via /jarvis/actions/{id}/confirmer comme n'importe quelle action issue
    du chat écrit.
    """
    headers = _register_and_login(client, "jarvis.action.vocal@example.com")
    compte = client.post(
        "/api/v1/comptes", json={"nom": "MOMO", "type": "MOBILE_MONEY", "solde_initial": 50000}, headers=headers
    ).json()
    categorie = next(
        c for c in client.get("/api/v1/categories", headers=headers).json() if c["type"] == "DEPENSE"
    )

    monkeypatch.setattr(jarvis_service, "_transcrire_audio", lambda *a, **k: "J'ai dépensé 2000 pour manger")
    monkeypatch.setattr(
        jarvis_service, "_appeler_groq",
        lambda *a, **k: _reponse_groq(actions=[{
            "type": "CREER_TRANSACTION", "id_compte": compte["id_compte"],
            "id_categorie": categorie["id_categorie"], "montant": 2000, "type_transaction": "DEPENSE",
        }]),
    )
    monkeypatch.setattr(jarvis_service, "_synthetiser_voix", lambda texte: b"FAUX_AUDIO_WAV")

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages/vocal",
        files={"audio": ("question.wav", b"contenu audio factice", "audio/wav")},
        headers=headers,
    )
    assert reponse.status_code == 201
    body = reponse.json()
    assert body["canal"] == "VOCAL"
    assert len(body["actions"]) == 1
    action = body["actions"][0]
    assert action["type_action"] == "CREER_TRANSACTION"
    assert action["statut"] == "EN_ATTENTE"

    # Rejouée via GET (comme le fait le frontend après un message vocal) :
    # l'action proposée doit toujours être là.
    detail = client.get(f"/api/v1/jarvis/conversations/{conversation['id_conversation']}", headers=headers).json()
    action_dans_historique = detail["messages"][1]["actions"][0]
    assert action_dans_historique["id_action"] == action["id_action"]

    confirmation = client.post(f"/api/v1/jarvis/actions/{action['id_action']}/confirmer", headers=headers)
    assert confirmation.status_code == 200
    assert confirmation.json()["statut"] == "EXECUTE"

    transactions = client.get("/api/v1/transactions", headers=headers).json()
    depense = next(t for t in transactions if t["type"] == "DEPENSE")
    assert Decimal(depense["montant"]) == Decimal("2000")


def test_jarvis_annuler_une_action_empeche_toute_execution(client, monkeypatch):
    headers = _register_and_login(client, "jarvis.action.annuler@example.com")
    compte = client.post(
        "/api/v1/comptes", json={"nom": "MOMO", "type": "MOBILE_MONEY", "solde_initial": 50000}, headers=headers
    ).json()
    categorie = next(
        c for c in client.get("/api/v1/categories", headers=headers).json() if c["type"] == "DEPENSE"
    )

    monkeypatch.setattr(
        jarvis_service, "_appeler_groq",
        lambda *a, **k: _reponse_groq(actions=[{
            "type": "CREER_TRANSACTION", "id_compte": compte["id_compte"],
            "id_categorie": categorie["id_categorie"], "montant": 2000, "type_transaction": "DEPENSE",
        }]),
    )

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "J'ai dépensé 2000 pour manger"},
        headers=headers,
    )
    action = reponse.json()["actions"][0]

    annulation = client.post(f"/api/v1/jarvis/actions/{action['id_action']}/annuler", headers=headers)
    assert annulation.status_code == 200
    assert annulation.json()["statut"] == "ANNULE"

    # Seul le DEPOT_INITIAL du compte existe — la dépense annulée n'a jamais été créée.
    transactions = client.get("/api/v1/transactions", headers=headers).json()
    assert len(transactions) == 1
    assert transactions[0]["type"] == "DEPOT_INITIAL"

    confirmation_apres_annulation = client.post(
        f"/api/v1/jarvis/actions/{action['id_action']}/confirmer", headers=headers
    )
    assert confirmation_apres_annulation.status_code == 404


def test_jarvis_confirmer_une_action_expiree_la_marque_annulee(client, monkeypatch):
    headers = _register_and_login(client, "jarvis.action.expiree@example.com")
    compte = client.post(
        "/api/v1/comptes", json={"nom": "MOMO", "type": "MOBILE_MONEY", "solde_initial": 50000}, headers=headers
    ).json()
    categorie = next(
        c for c in client.get("/api/v1/categories", headers=headers).json() if c["type"] == "DEPENSE"
    )

    monkeypatch.setattr(
        jarvis_service, "_appeler_groq",
        lambda *a, **k: _reponse_groq(actions=[{
            "type": "CREER_TRANSACTION", "id_compte": compte["id_compte"],
            "id_categorie": categorie["id_categorie"], "montant": 2000, "type_transaction": "DEPENSE",
        }]),
    )

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "J'ai dépensé 2000 pour manger"},
        headers=headers,
    )
    id_action = reponse.json()["actions"][0]["id_action"]

    import uuid
    from datetime import datetime, timedelta
    from app.modules.jarvis.models import ActionIA
    session = TestingSessionLocal()
    try:
        action_db = session.query(ActionIA).filter(ActionIA.id_action == uuid.UUID(id_action)).first()
        action_db.date_expiration = maintenant_utc() - timedelta(minutes=1)
        session.commit()
    finally:
        session.close()

    confirmation = client.post(f"/api/v1/jarvis/actions/{id_action}/confirmer", headers=headers)
    assert confirmation.status_code == 400

    # Seul le DEPOT_INITIAL du compte existe — l'action expirée n'a jamais été exécutée.
    transactions = client.get("/api/v1/transactions", headers=headers).json()
    assert len(transactions) == 1
    assert transactions[0]["type"] == "DEPOT_INITIAL"


def test_poser_question_sur_conversation_introuvable_renvoie_404(client, monkeypatch):
    headers = _register_and_login(client, "jarvis.404@example.com")
    monkeypatch.setattr(jarvis_service, "_appeler_groq", lambda *a, **k: _reponse_groq())

    reponse = client.post(
        "/api/v1/jarvis/conversations/00000000-0000-0000-0000-000000000000/messages",
        json={"contenu": "Question"},
        headers=headers,
    )
    assert reponse.status_code == 404


# --- Chat vocal ---

def test_poser_question_vocale_transcrit_repond_et_synthetise(client, monkeypatch):
    headers = _register_and_login(client, "jarvis.vocal@example.com")

    monkeypatch.setattr(jarvis_service, "_transcrire_audio", lambda *a, **k: "Puis-je me permettre 5000 XAF ?")
    monkeypatch.setattr(jarvis_service, "_appeler_groq", lambda *a, **k: _reponse_groq())
    monkeypatch.setattr(jarvis_service, "_synthetiser_voix", lambda texte: b"FAUX_AUDIO_WAV")

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages/vocal",
        files={"audio": ("question.wav", b"contenu audio factice", "audio/wav")},
        headers=headers,
    )
    assert reponse.status_code == 201
    body = reponse.json()
    assert body["type"] == "REPONSE"
    assert body["canal"] == "VOCAL"
    assert body["audio_base64"] is not None

    import base64
    assert base64.b64decode(body["audio_base64"]) == b"FAUX_AUDIO_WAV"

    detail = client.get(f"/api/v1/jarvis/conversations/{conversation['id_conversation']}", headers=headers).json()
    assert len(detail["messages"]) == 2
    assert detail["messages"][0]["canal"] == "VOCAL"
    assert detail["messages"][0]["contenu"] == "Puis-je me permettre 5000 XAF ?"


def test_poser_question_vocale_echec_synthese_renvoie_texte_sans_audio(client, monkeypatch):
    headers = _register_and_login(client, "jarvis.vocal.echecsynthese@example.com")

    monkeypatch.setattr(jarvis_service, "_transcrire_audio", lambda *a, **k: "Une question")
    monkeypatch.setattr(jarvis_service, "_appeler_groq", lambda *a, **k: _reponse_groq())

    def echec_synthese(texte):
        raise jarvis_service.ServiceIAIndisponibleError("panne TTS")

    monkeypatch.setattr(jarvis_service, "_synthetiser_voix", echec_synthese)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages/vocal",
        files={"audio": ("question.wav", b"contenu audio factice", "audio/wav")},
        headers=headers,
    )
    assert reponse.status_code == 201
    body = reponse.json()
    assert body["audio_base64"] is None
    assert body["contenu"]  # la réponse texte reste bien présente


def test_poser_question_vocale_echec_transcription_renvoie_503(client, monkeypatch):
    headers = _register_and_login(client, "jarvis.vocal.echectranscription@example.com")

    def echec_transcription(*a, **k):
        raise jarvis_service.ServiceIAIndisponibleError("audio incompréhensible")

    monkeypatch.setattr(jarvis_service, "_transcrire_audio", echec_transcription)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages/vocal",
        files={"audio": ("question.wav", b"contenu audio factice", "audio/wav")},
        headers=headers,
    )
    assert reponse.status_code == 503

    detail = client.get(f"/api/v1/jarvis/conversations/{conversation['id_conversation']}", headers=headers).json()
    assert len(detail["messages"]) == 0


def test_poser_question_vocale_rejette_un_enregistrement_trop_volumineux(client, monkeypatch):
    """
    Voir jarvis.router.TAILLE_MAX_AUDIO_VOCAL : sans cette limite, un
    enregistrement démesuré serait entièrement chargé en mémoire puis
    transmis à Groq/Gemini avant tout contrôle — un client authentifié
    pourrait épuiser la mémoire du serveur ou gaspiller des appels payants.
    """
    headers = _register_and_login(client, "jarvis.vocal.troplourd@example.com")

    def jamais_appelee(*a, **k):
        raise AssertionError("la transcription ne doit jamais être atteinte pour un fichier trop volumineux")

    monkeypatch.setattr(jarvis_service, "_transcrire_audio", jamais_appelee)
    monkeypatch.setattr(jarvis_router, "TAILLE_MAX_AUDIO_VOCAL", 10)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages/vocal",
        files={"audio": ("question.wav", b"beaucoup-plus-de-dix-octets", "audio/wav")},
        headers=headers,
    )
    assert reponse.status_code == 400


# --- Contexte enrichi depuis l'onglet Analyse (type_analyse) ---

def test_type_analyse_injecte_historique_transactions_et_resultats_analyse(client, monkeypatch):
    """
    Quand la question vient de l'onglet Analyse (payload.type_analyse), le
    system prompt doit contenir l'historique détaillé des transactions
    (pas seulement des agrégats) et les résultats déjà calculés par le
    module Analyse pour ce type — jamais pour une question "normale" sans
    type_analyse (voir test_type_analyse_absent_najoute_rien_au_prompt).
    """
    headers = _register_and_login(client, "jarvis.analyse.contexte@example.com")
    compte = client.post(
        "/api/v1/comptes", json={"nom": "Cash", "type": "ESPECES", "solde_initial": 200000}, headers=headers
    ).json()
    categorie = next(
        c for c in client.get("/api/v1/categories", headers=headers).json()
        if c["type"] == "DEPENSE"
    )
    client.post(
        "/api/v1/transactions",
        json={
            "id_compte": compte["id_compte"], "id_categorie": categorie["id_categorie"],
            "montant": 12345, "type": "DEPENSE", "description": "Marché du dimanche",
        },
        headers=headers,
    )

    contexte_capture = {}

    def fausse_reponse(system_prompt, historique, question):
        contexte_capture["system_prompt"] = system_prompt
        return _reponse_groq()

    monkeypatch.setattr(jarvis_service, "_appeler_groq", fausse_reponse)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "Que penses-tu de mes habitudes ?", "type_analyse": "HABITUDES"},
        headers=headers,
    )
    assert reponse.status_code == 201

    prompt = contexte_capture["system_prompt"]
    assert "Contexte d'analyse actuel" in prompt
    assert "Marché du dimanche" in prompt
    assert "12345" in prompt
    assert "Score financier du mois en cours" in prompt
    assert "Analyse HABITUDES" in prompt


def test_type_analyse_absent_najoute_rien_au_prompt(client, monkeypatch):
    """La bulle de chat générale (sans type_analyse) ne doit jamais payer le
    coût du contexte enrichi — comportement strictement inchangé."""
    headers = _register_and_login(client, "jarvis.sans.analyse@example.com")

    contexte_capture = {}

    def fausse_reponse(system_prompt, historique, question):
        contexte_capture["system_prompt"] = system_prompt
        return _reponse_groq()

    monkeypatch.setattr(jarvis_service, "_appeler_groq", fausse_reponse)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "Quel est mon solde ?"},
        headers=headers,
    )
    assert "Contexte d'analyse actuel" not in contexte_capture["system_prompt"]


def test_type_analyse_inconnu_ne_fait_jamais_echouer_la_requete(client, monkeypatch):
    """Un type_analyse invalide/inattendu (bug frontend, valeur manipulée...)
    ne doit jamais faire planter la requête — repli silencieux sur
    HABITUDES, jamais d'erreur remontée au client pour un champ qu'il ne
    saisit pas lui-même."""
    headers = _register_and_login(client, "jarvis.analyse.type.bizarre@example.com")
    monkeypatch.setattr(jarvis_service, "_appeler_groq", lambda *a, **k: _reponse_groq())

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "Une question", "type_analyse": "CECI_NEXISTE_PAS"},
        headers=headers,
    )
    assert reponse.status_code == 201


def test_message_uniquement_des_espaces_est_rejete(client):
    """min_length=1 seul laisse passer un message qui ne contient que des
    espaces — voir MessageCreate._rejeter_message_vide_apres_nettoyage."""
    headers = _register_and_login(client, "jarvis.message.vide@example.com")
    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()

    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "   \n\t  "},
        headers=headers,
    )
    assert reponse.status_code == 422


def test_appel_groq_reessaie_une_fois_avant_dechouer(client, monkeypatch):
    """Une panne transitoire (timeout réseau ponctuel) ne doit pas faire
    échouer tout l'échange si une seconde tentative immédiate aurait
    réussi — voir jarvis.service.NB_TENTATIVES_GROQ."""
    headers = _register_and_login(client, "jarvis.retry@example.com")

    appels = {"nombre": 0}

    class FausseReponseHTTP:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": '{"contenu": "ok", "actions": []}'}}]}

    def faux_post(url, headers=None, json=None, timeout=None):
        appels["nombre"] += 1
        if appels["nombre"] == 1:
            import httpx
            raise httpx.ConnectTimeout("simulation d'un aléa réseau ponctuel")
        return FausseReponseHTTP()

    monkeypatch.setattr(jarvis_service.httpx, "post", faux_post)
    monkeypatch.setattr(jarvis_service.time, "sleep", lambda *_: None)

    conversation = client.post("/api/v1/jarvis/conversations", json={}, headers=headers).json()
    reponse = client.post(
        f"/api/v1/jarvis/conversations/{conversation['id_conversation']}/messages",
        json={"contenu": "Une question"},
        headers=headers,
    )
    assert reponse.status_code == 201
    assert appels["nombre"] == 2


def test_contexte_contient_flux_charges_a_venir_et_reste_estime(db_session):
    """JARVIS reçoit les chiffres calculés pour juger un achat : moyennes,
    charges récurrentes à venir, reste estimé en fin de mois."""
    from datetime import date, timedelta
    from decimal import Decimal

    from app.core.security import get_password_hash
    from app.modules.auth.models import Client
    from app.modules.budgets.models import Categorie
    from app.modules.comptes.models import CompteFinancier
    from app.modules.transactions.models import Transaction, TransactionRecurrente

    aujourdhui = date(2026, 12, 10)
    client = Client(email="flux@test.cm", mot_de_passe=get_password_hash("x12345678"), first_name="A",
                    last_name="B", phone="+237690000000", est_actif=True, email_verifie=True)
    db_session.add(client)
    db_session.commit()
    compte = CompteFinancier(id_client=client.id_client, nom="MoMo", type="MOBILE_MONEY", solde=Decimal("85000"))
    loyer = Categorie(id_client=client.id_client, nom="Loyer", type="DEPENSE")
    salaire = Categorie(id_client=client.id_client, nom="Salaire", type="REVENU")
    db_session.add_all([compte, loyer, salaire])
    db_session.commit()
    for mois in (9, 10, 11):
        db_session.add(Transaction(id_client=client.id_client, id_compte=compte.id_compte, id_categorie=salaire.id_categorie,
                                   montant=Decimal("150000"), type="REVENU", date=date(2026, mois, 28)))
        db_session.add(Transaction(id_client=client.id_client, id_compte=compte.id_compte, id_categorie=loyer.id_categorie,
                                   montant=Decimal("100000"), type="DEPENSE", date=date(2026, mois, 15)))
    db_session.add(TransactionRecurrente(id_client=client.id_client, id_compte=compte.id_compte,
                                         id_categorie=loyer.id_categorie, montant=Decimal("40000"), type="DEPENSE",
                                         frequence="HEBDOMADAIRE", prochaine_execution=date(2026, 12, 15), est_active=True))
    db_session.commit()

    texte = "\n".join(jarvis_service._construire_flux_et_projections(db_session, client.id_client, aujourdhui))
    assert "10 décembre 2026 (21 jour(s) avant la fin du mois)" in texte
    assert "150000 XAF de revenus et 100000 XAF de dépenses par mois" in texte
    assert "Taux d'épargne moyen (revenus - dépenses) / revenus : 33 %" in texte
    # Hebdomadaire : 15, 22 et 29 décembre.
    assert texte.count("-40000 XAF") == 3
    assert "après les opérations récurrentes d'ici la fin du mois : -35000 XAF" in texte
    assert "Revenus habituels pas encore reçus ce mois-ci : environ 150000 XAF" in texte

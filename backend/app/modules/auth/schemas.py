from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.telephone import normaliser_telephone


def limiter_mot_de_passe(valeur: str) -> str:
    """bcrypt n'utilise que les 72 premiers octets : au-delà, deux mots de
    passe différents seraient acceptés l'un pour l'autre. On refuse donc
    un nouveau mot de passe plus long plutôt que de le tronquer en silence."""
    if len(valeur.encode("utf-8")) > 72:
        raise ValueError("Le mot de passe ne doit pas dépasser 72 octets (environ 70 caractères).")
    return valeur


def _normaliser_email(valeur: str) -> str:
    """
    RFC 5321/5322 autorise en théorie une casse significative sur la partie
    locale d'une adresse, mais en pratique aucun fournisseur grand public
    (Gmail, Outlook, Yahoo...) ne la respecte : Jean@x.com et jean@x.com
    délivrent au même destinataire. La comparaison SQL sur `email`, elle,
    est sensible à la casse — sans cette normalisation, un attaquant peut
    créer un second compte MyNkap sur une variante de casse d'une adresse
    qu'il ne possède pas (contournement du contrôle "déjà enregistrée" de
    POST /auth/register) et faire recevoir ses codes OTP/mots de passe
    oubliés à la vraie boîte mail du titulaire. Appliquée à l'inscription
    ET à chaque connexion/vérification pour rester cohérente avec les
    comptes déjà stockés en minuscules.
    """
    return valeur.strip().lower()

# --- Schémas pour les profils ---
class ProfileOut(BaseModel):
    id_profile: int
    avatar: Optional[str] = None
    devise: str
    langue: str

    class Config:
        from_attributes = True

class ProfileUpdate(BaseModel):
    # Une URL externe reste acceptée (compatibilité, voir
    # auth.services.supprimer_fichier_avatar), mais uniquement http(s) — un
    # avatar est affiché publiquement (avis client sur la landing page, voir
    # avis.schemas.AvisPublicOut) : accepter n'importe quelle chaîne
    # permettrait d'y stocker un schéma javascript:/data: ou une valeur
    # disproportionnée.
    avatar: Optional[str] = Field(default=None, max_length=2048)
    devise: Optional[str] = None
    langue: Optional[str] = None

    @field_validator("avatar")
    @classmethod
    def _avatar_doit_etre_une_url_http(cls, valeur: Optional[str]) -> Optional[str]:
        if valeur is None or valeur == "":
            return valeur
        if not (valeur.startswith("http://") or valeur.startswith("https://")):
            raise ValueError("L'avatar doit être une URL http(s) valide.")
        return valeur

# --- Schéma pour le changement de mot de passe (client déjà connecté) ---
class ChangePasswordRequest(BaseModel):
    """Distinct du flux mot de passe oublié (ResetPasswordRequest) : ici le
    client est déjà authentifié et doit prouver qu'il connaît son mot de
    passe actuel, pas un jeton reçu par e-mail."""
    mot_de_passe_actuel: str
    nouveau_mot_de_passe: str = Field(..., min_length=8)

    _limiter = field_validator("nouveau_mot_de_passe")(limiter_mot_de_passe)

# --- Schéma pour la modification des informations d'identité ---
class ClientInfoUpdate(BaseModel):
    """Mise à jour sélective : seuls les champs fournis sont modifiés (voir
    PUT /auth/me). L'e-mail n'est volontairement pas modifiable ici — c'est
    l'identifiant de connexion, un changement nécessiterait une nouvelle
    vérification OTP, hors scope de ce simple formulaire de profil."""
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    phone: Optional[str] = Field(default=None, min_length=1, max_length=30)

    @field_validator("phone")
    @classmethod
    def _telephone_au_format_international(cls, valeur: Optional[str]) -> Optional[str]:
        return None if valeur is None else normaliser_telephone(valeur)

# --- Schémas pour l'inscription ---
class UserRegister(BaseModel):
    email: EmailStr
    mot_de_passe: str = Field(..., min_length=8)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    phone: str = Field(..., max_length=30)

    _normaliser = field_validator("email")(_normaliser_email)

    @field_validator("phone")
    @classmethod
    def _telephone_au_format_international(cls, valeur: str) -> str:
        # Pays choisi avant la saisie (sélecteur web/mobile) : un seul format
        # en base, « +237655500393 » — voir app.core.telephone.
        return normaliser_telephone(valeur)

    _limiter_mdp = field_validator("mot_de_passe")(limiter_mot_de_passe)

# --- Schémas pour la connexion ---

class UserLogin(BaseModel):
    email: EmailStr
    mot_de_passe: str

    _normaliser = field_validator("email")(_normaliser_email)

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user_type: str

class TokenRefreshRequest(BaseModel):
    refresh_token: str

# --- Schémas pour la vérification d'e-mail par code OTP à l'inscription ---
# (n'intervient qu'à l'inscription, voir POST /auth/register puis
# POST /auth/verify-otp — la connexion, elle, n'a plus d'étape OTP)
class RegisterOtpResponse(BaseModel):
    otp_requis: bool = True
    message: str = "Compte créé. Un code de vérification a été envoyé par e-mail."
    expires_in: int

class VerifyOtpRequest(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=6, max_length=6)

    _normaliser = field_validator("email")(_normaliser_email)

class VerifyOtpResponse(BaseModel):
    """N'émet aucun jeton de session : confirme seulement que l'adresse
    e-mail est vérifiée. Le client doit ensuite se connecter normalement
    via POST /auth/login (e-mail + mot de passe)."""
    message: str = "Adresse e-mail vérifiée avec succès. Vous pouvez maintenant vous connecter."

# --- Schéma pour la connexion via Google (Google Identity Services) ---
class GoogleLoginRequest(BaseModel):
    # Jeton d'identité (JWT) renvoyé par le bouton Google côté frontend —
    # jamais un access_token OAuth classique, voir auth.services.
    id_token: str

# --- Schémas de sortie pour les utilisateurs ---
class ClientOut(BaseModel):
    id_client: int
    email: EmailStr
    first_name: str
    last_name: str
    phone: str
    est_actif: bool
    statut_compte: str = "ACTIF"
    date_creation: datetime
    profile: Optional[ProfileOut] = None

    class Config:
        from_attributes = True

class AdminOut(BaseModel):
    id_administrateur: int
    email: EmailStr
    username: str
    niveau_acces: int
    est_actif: bool
    date_creation: datetime

    class Config:
        from_attributes = True

# --- Schémas pour la récupération de mot de passe ---
class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    _normaliser = field_validator("email")(_normaliser_email)

class ResetPasswordRequest(BaseModel):
    token: str
    nouveau_mot_de_passe: str = Field(..., min_length=8)

    _limiter = field_validator("nouveau_mot_de_passe")(limiter_mot_de_passe)

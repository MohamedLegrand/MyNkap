import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { X, ShieldCheck, ShieldOff, Key, Sliders, CheckCircle2, XCircle, FileCode, Loader2, UserCog, Crown, AlertOctagon, Wand2, Star, MessageSquareHeart } from 'lucide-react';
import { api } from '../services/api';
import { PasswordInput } from './PasswordInput';
import { genererMotDePasse } from '../utils/genererMotDePasse';
import type { AdminClientDetail, AdminTransactionSuspecteDetail, Plan, AdminAvisItem } from '../types';

// --- 1. Modal Créer un Administrateur ---
interface CreateAdminModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (data: { username: string; email: string; mot_de_passe: string; niveau_acces: number }) => void;
}

export const CreateAdminModal: React.FC<CreateAdminModalProps> = ({ isOpen, onClose, onSubmit }) => {
  const { t } = useTranslation();
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [motDePasse, setMotDePasse] = useState('');
  const [niveauAcces, setNiveauAcces] = useState(1);
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setTimeout(() => {
      onSubmit({ username, email, mot_de_passe: motDePasse, niveau_acces: niveauAcces });
      setIsSubmitting(false);
      onClose();
    }, 500);
  };

  return (
    <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-card w-full max-w-md rounded-2xl border border-border shadow-2xl overflow-hidden">
        <div className="p-5 border-b border-border flex items-center justify-between bg-muted/40">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-primary" />
            <h3 className="text-base font-semibold">{t('admin.modals.create_admin.title')}</h3>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-muted text-muted-foreground">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          <div className="space-y-1">
            <label className="text-xs font-semibold text-muted-foreground">{t('admin.modals.create_admin.username_label')}</label>
            <input
              type="text"
              required
              placeholder={t('admin.modals.create_admin.username_placeholder')}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full bg-background border border-border rounded-xl px-3.5 py-2 text-sm font-semibold focus:ring-2 focus:ring-primary focus:outline-hidden"
            />
          </div>

          <div className="space-y-1">
            <label className="text-xs font-semibold text-muted-foreground">{t('auth.email')}</label>
            <input
              type="email"
              required
              placeholder={t('admin.modals.create_admin.email_placeholder')}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full bg-background border border-border rounded-xl px-3.5 py-2 text-sm font-semibold focus:ring-2 focus:ring-primary focus:outline-hidden"
            />
          </div>

          <div className="space-y-1">
            <div className="flex items-center justify-between">
              <label className="text-xs font-semibold text-muted-foreground">{t('admin.modals.create_admin.password_label')}</label>
              <button
                type="button"
                onClick={() => setMotDePasse(genererMotDePasse())}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
              >
                <Wand2 className="h-3 w-3" />
                <span>{t('admin.modals.create_admin.generate_password')}</span>
              </button>
            </div>
            <PasswordInput
              required
              minLength={12}
              placeholder="••••••••"
              value={motDePasse}
              onChange={(e) => setMotDePasse(e.target.value)}
              showLockIcon={false}
            />
          </div>

          <div className="space-y-1">
            <label className="text-xs font-semibold text-muted-foreground">{t('admin.modals.create_admin.access_level_label')}</label>
            <select
              value={niveauAcces}
              onChange={(e) => setNiveauAcces(Number(e.target.value))}
              className="w-full bg-background border border-border rounded-xl px-3.5 py-2 text-sm font-semibold focus:ring-2 focus:ring-primary focus:outline-hidden"
            >
              <option value={1}>{t('admin.modals.create_admin.access_level_1')}</option>
              <option value={2}>{t('admin.modals.create_admin.access_level_2')}</option>
              <option value={3}>{t('admin.modals.create_admin.access_level_3')}</option>
            </select>
          </div>

          <div className="pt-2 flex gap-3">
            <button type="button" onClick={onClose} className="flex-1 py-2.5 rounded-xl border border-border text-xs font-semibold hover:bg-muted">
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="flex-1 py-2.5 rounded-xl bg-primary text-primary-foreground text-xs font-semibold shadow-md hover:bg-primary/90 flex items-center justify-center gap-2"
            >
              {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>{t('admin.modals.create_admin.submit')}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

// --- 2. Modal Réinitialiser Mot de Passe Client ---
interface ResetClientPasswordModalProps {
  isOpen: boolean;
  clientName: string;
  onClose: () => void;
  onConfirm: () => void;
  tempPasswordResult?: string | null;
}

export const ResetClientPasswordModal: React.FC<ResetClientPasswordModalProps> = ({
  isOpen,
  clientName,
  onClose,
  onConfirm,
  tempPasswordResult,
}) => {
  const { t } = useTranslation();
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-card w-full max-w-md rounded-2xl border border-border shadow-2xl overflow-hidden">
        <div className="p-5 border-b border-border flex items-center justify-between bg-muted/40">
          <div className="flex items-center gap-2">
            <Key className="h-5 w-5 text-primary" />
            <h3 className="text-base font-semibold">{t('admin.modals.reset_password.title')}</h3>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-muted text-muted-foreground">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6 space-y-4 text-center">
          {!tempPasswordResult ? (
            <>
              <p className="text-xs text-muted-foreground leading-relaxed">
                {t('admin.modals.reset_password.confirm_part1')}{' '}
                <strong className="text-foreground">{clientName}</strong>
                {' '}{t('admin.modals.reset_password.confirm_part2')}
              </p>
              <div className="pt-2 flex gap-3">
                <button onClick={onClose} className="flex-1 py-2.5 rounded-xl border border-border text-xs font-semibold hover:bg-muted">
                  {t('common.cancel')}
                </button>
                <button
                  onClick={onConfirm}
                  className="flex-1 py-2.5 rounded-xl bg-destructive text-destructive-foreground text-xs font-semibold shadow-md hover:bg-destructive/90"
                >
                  {t('admin.modals.reset_password.generate')}
                </button>
              </div>
            </>
          ) : (
            <div className="space-y-4">
              <div className="p-4 rounded-xl bg-forest-500/10 border border-forest-500/20 text-forest-600 dark:text-forest-400 space-y-2">
                <CheckCircle2 className="h-8 w-8 mx-auto" />
                <h4 className="text-sm font-semibold">{t('admin.modals.reset_password.generated_title')}</h4>
                <div className="bg-background px-4 py-2 rounded-lg border border-border font-mono text-base font-semibold text-foreground select-all">
                  {tempPasswordResult}
                </div>
              </div>
              <p className="text-[11px] text-muted-foreground">
                {t('admin.modals.reset_password.transmit_hint')}
              </p>
              <button onClick={onClose} className="w-full py-2.5 rounded-xl bg-primary text-primary-foreground text-xs font-semibold">
                {t('common.close')}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

// --- 3. Modal Configuration Système à Chaud ---
interface EditConfigModalProps {
  isOpen: boolean;
  configKey: string;
  initialValue: string;
  typeDonnee: string;
  onClose: () => void;
  onSubmit: (valeur: string) => void;
}

export const EditConfigModal: React.FC<EditConfigModalProps> = ({
  isOpen,
  configKey,
  initialValue,
  typeDonnee,
  onClose,
  onSubmit,
}) => {
  const { t } = useTranslation();
  const [valeur, setValeur] = useState(initialValue);

  useEffect(() => {
    // Resynchronise avec la valeur fraîchement chargée à chaque ouverture —
    // ce composant reste monté en arrière-plan (isOpen ne fait que masquer
    // son rendu), donc l'état initial de useState ne se remet pas à jour
    // tout seul quand une nouvelle clé est ouverte.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (isOpen) setValeur(initialValue);
  }, [isOpen, initialValue]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-card w-full max-w-md rounded-2xl border border-border shadow-2xl overflow-hidden">
        <div className="p-5 border-b border-border flex items-center justify-between bg-muted/40">
          <div className="flex items-center gap-2">
            <Sliders className="h-5 w-5 text-primary" />
            <h3 className="text-base font-semibold">{t('admin.modals.edit_config.title')}</h3>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-muted text-muted-foreground">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={(e) => { e.preventDefault(); onSubmit(valeur); onClose(); }} className="p-6 space-y-4">
          <div className="space-y-1">
            <span className="text-xs font-semibold text-muted-foreground">{t('admin.modals.edit_config.system_key_label')}</span>
            <div className="bg-muted px-3 py-2 rounded-xl text-xs font-mono font-semibold text-foreground">
              {configKey} ({typeDonnee})
            </div>
          </div>

          <div className="space-y-1">
            <label className="text-xs font-semibold text-muted-foreground">{t('admin.modals.edit_config.new_value_label')}</label>
            <textarea
              rows={3}
              required
              value={valeur}
              onChange={(e) => setValeur(e.target.value)}
              className="w-full bg-background border border-border rounded-xl p-3 text-xs font-mono focus:ring-2 focus:ring-primary focus:outline-hidden"
            />
          </div>

          <div className="pt-2 flex gap-3">
            <button type="button" onClick={onClose} className="flex-1 py-2.5 rounded-xl border border-border text-xs font-semibold hover:bg-muted">
              {t('common.cancel')}
            </button>
            <button type="submit" className="flex-1 py-2.5 rounded-xl bg-primary text-primary-foreground text-xs font-semibold shadow-md hover:bg-primary/90">
              {t('admin.modals.edit_config.submit')}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

// --- 4. Modal Visualiseur d'Audit JSON ---
interface AuditItemDetail {
  id_log: number;
  utilisateur_email: string | null;
  id_utilisateur: number;
  action: string;
  ressource: string;
  id_ressource: number | null;
  date_action: string;
  donnees_avant: Record<string, unknown> | null;
  donnees_apres: Record<string, unknown> | null;
}

interface ViewAuditDetailModalProps {
  isOpen: boolean;
  auditItem: AuditItemDetail | null;
  onClose: () => void;
}

export const ViewAuditDetailModal: React.FC<ViewAuditDetailModalProps> = ({ isOpen, auditItem, onClose }) => {
  const { t } = useTranslation();
  if (!isOpen || !auditItem) return null;

  return (
    <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-card w-full max-w-2xl rounded-2xl border border-border shadow-2xl overflow-hidden max-h-[85vh] flex flex-col">
        <div className="p-5 border-b border-border flex items-center justify-between bg-muted/40 shrink-0">
          <div className="flex items-center gap-2">
            <FileCode className="h-5 w-5 text-primary" />
            <h3 className="text-base font-semibold">{t('admin.modals.audit_detail.title', { id: auditItem.id_log })}</h3>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-muted text-muted-foreground">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6 space-y-4 overflow-y-auto flex-1 text-xs">
          <div className="grid grid-cols-2 gap-4 bg-muted/30 p-4 rounded-xl border border-border">
            <div>
              <span className="text-muted-foreground font-semibold">{t('admin.modals.audit_detail.user_label')}</span>{' '}
              <strong className="text-foreground">{auditItem.utilisateur_email || `ID ${auditItem.id_utilisateur}`}</strong>
            </div>
            <div>
              <span className="text-muted-foreground font-semibold">{t('admin.modals.audit_detail.action_label')}</span>{' '}
              <span className="bg-primary/10 text-primary font-semibold px-2 py-0.5 rounded">{auditItem.action}</span>
            </div>
            <div>
              <span className="text-muted-foreground font-semibold">{t('admin.modals.audit_detail.resource_label')}</span>{' '}
              <strong className="text-foreground">{auditItem.ressource} (ID {auditItem.id_ressource})</strong>
            </div>
            <div>
              <span className="text-muted-foreground font-semibold">{t('admin.modals.audit_detail.timestamp_label')}</span>{' '}
              <span className="text-foreground">{auditItem.date_action}</span>
            </div>
          </div>

          {/* JSON Donnees Avant */}
          <div className="space-y-1">
            <span className="font-semibold text-muted-foreground text-[11px]">{t('admin.modals.audit_detail.data_before')}</span>
            <pre className="bg-slate-950 text-slate-200 p-3 rounded-xl overflow-x-auto text-[11px] font-mono border border-slate-800">
              {auditItem.donnees_avant ? JSON.stringify(auditItem.donnees_avant, null, 2) : 'null'}
            </pre>
          </div>

          {/* JSON Donnees Apres */}
          <div className="space-y-1">
            <span className="font-semibold text-muted-foreground text-[11px]">{t('admin.modals.audit_detail.data_after')}</span>
            <pre className="bg-slate-950 text-forest-400 p-3 rounded-xl overflow-x-auto text-[11px] font-mono border border-slate-800">
              {auditItem.donnees_apres ? JSON.stringify(auditItem.donnees_apres, null, 2) : 'null'}
            </pre>
          </div>
        </div>
      </div>
    </div>
  );
};

// --- 5. Modal Détail Client + Forcer un plan d'abonnement ---
interface ClientDetailModalProps {
  isOpen: boolean;
  idClient: number | null;
  onClose: () => void;
  onForced: () => void;
}

const formatXAF2 = (valeur: number) => `${Number(valeur).toLocaleString('fr-FR')} XAF`;

export const ClientDetailModal: React.FC<ClientDetailModalProps> = ({ isOpen, idClient, onClose, onForced }) => {
  const { t } = useTranslation();
  const [detail, setDetail] = useState<AdminClientDetail | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [plans, setPlans] = useState<Plan[]>([]);
  const [idPlan, setIdPlan] = useState('');
  const [statutForce, setStatutForce] = useState<'ESSAI' | 'ACTIF' | 'EXPIRE' | 'ANNULE'>('ACTIF');
  const [dureeJours, setDureeJours] = useState('30');
  const [isForcing, setIsForcing] = useState(false);
  const [messageForcage, setMessageForcage] = useState<string | null>(null);
  const [isTogglingStatut, setIsTogglingStatut] = useState(false);

  useEffect(() => {
    if (!isOpen || idClient === null) return;
    // Chargement à l'ouverture — pas une synchronisation d'état dérivé.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setIsLoading(true);
    setError(null);
    setMessageForcage(null);
    Promise.all([
      api.request<AdminClientDetail>(`/admin/clients/${idClient}`),
      api.request<Plan[]>('/plans'),
    ])
      .then(([d, p]) => {
        setDetail(d);
        setPlans(p);
        if (p.length > 0) setIdPlan(String(p[0].id_plan));
      })
      .catch((err) => setError(err instanceof Error ? err.message : t('admin.modals.client_detail.error_load')))
      .finally(() => setIsLoading(false));
  }, [isOpen, idClient, t]);

  if (!isOpen || idClient === null) return null;

  const handleForcer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!idPlan) return;
    setIsForcing(true);
    setError(null);
    setMessageForcage(null);
    try {
      await api.request(`/admin/clients/${idClient}/abonnement/forcer`, {
        method: 'POST',
        body: JSON.stringify({
          id_plan: Number(idPlan),
          statut: statutForce,
          duree_jours: dureeJours ? Number(dureeJours) : undefined,
        }),
      });
      setMessageForcage(t('admin.modals.client_detail.plan_assigned_success'));
      onForced();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('admin.modals.client_detail.error_assign'));
    } finally {
      setIsForcing(false);
    }
  };

  const handleChangeStatut = async (statut: 'ACTIF' | 'SUSPENDU' | 'DESACTIVE') => {
    if (!detail) return;
    if (statut === 'DESACTIVE' && !window.confirm(t('admin.dashboard.clients.confirm_deactivate'))) return;
    setIsTogglingStatut(true);
    setError(null);
    try {
      const misAJour = await api.request<{ est_actif: boolean; statut_compte: 'ACTIF' | 'SUSPENDU' | 'DESACTIVE' }>(`/admin/clients/${idClient}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ statut }),
      });
      // Désactivation logique uniquement — jamais de suppression réelle
      // (principe d'immuabilité du cahier des charges) : le compte et
      // toutes ses données restent intactes, seul l'accès est coupé.
      setDetail((prev) => (prev ? { ...prev, est_actif: misAJour.est_actif, statut_compte: misAJour.statut_compte } : prev));
      onForced();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.error_action'));
    } finally {
      setIsTogglingStatut(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-card w-full max-w-lg rounded-2xl border border-border shadow-2xl overflow-hidden max-h-[90vh] flex flex-col">
        <div className="p-5 border-b border-border flex items-center justify-between bg-muted/40 shrink-0">
          <div className="flex items-center gap-2">
            <UserCog className="h-5 w-5 text-primary" />
            <h3 className="text-base font-semibold">{t('admin.modals.client_detail.title')}</h3>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-muted text-muted-foreground">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6 space-y-5 overflow-y-auto flex-1">
          {isLoading ? (
            <div className="flex justify-center py-10"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
          ) : !detail ? (
            <p className="text-sm text-destructive text-center">{error ?? t('admin.modals.client_detail.not_found')}</p>
          ) : (
            <>
              <div className="p-4 rounded-xl bg-muted/30 border border-border space-y-1 text-xs">
                <p className="font-semibold text-foreground text-sm">{detail.first_name} {detail.last_name}</p>
                <p className="text-muted-foreground">{detail.email} • {detail.phone}</p>
                <dl className="pt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
                  <dt className="text-muted-foreground">{t('admin.modals.client_detail.created_at')}</dt>
                  <dd className="text-foreground font-medium tabular-nums">
                    {new Date(detail.date_creation).toLocaleString('fr-FR', { dateStyle: 'long', timeStyle: 'short' })}
                  </dd>
                  <dt className="text-muted-foreground">{t('admin.modals.client_detail.last_activity')}</dt>
                  <dd className="text-foreground tabular-nums">
                    {detail.derniere_activite
                      ? new Date(detail.derniere_activite).toLocaleString('fr-FR', { dateStyle: 'long', timeStyle: 'short' })
                      : t('admin.modals.client_detail.never_active')}
                  </dd>
                </dl>
              </div>

              <div className="p-4 rounded-xl border border-border flex items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  {detail.est_actif ? (
                    <ShieldCheck className="h-4 w-4 text-forest-600 dark:text-forest-400" />
                  ) : (
                    <ShieldOff className="h-4 w-4 text-destructive" />
                  )}
                  <span className={`text-xs font-semibold ${detail.est_actif ? 'text-forest-600 dark:text-forest-400' : 'text-destructive'}`}>
                    {detail.est_actif
                      ? t('admin.modals.client_detail.status_active')
                      : detail.statut_compte === 'DESACTIVE'
                        ? t('admin.modals.client_detail.status_deactivated')
                        : t('admin.modals.client_detail.status_suspended')}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2 justify-end">
                  {detail.est_actif && (
                    <button
                      type="button"
                      onClick={() => handleChangeStatut('SUSPENDU')}
                      disabled={isTogglingStatut}
                      className="px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors flex items-center gap-1.5 disabled:opacity-50 bg-secondary/10 text-secondary border-secondary/30 hover:bg-secondary/20"
                    >
                      {isTogglingStatut && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                      <span>{t('admin.dashboard.common.suspend')}</span>
                    </button>
                  )}
                  {detail.statut_compte !== 'DESACTIVE' && (
                    <button
                      type="button"
                      onClick={() => handleChangeStatut('DESACTIVE')}
                      disabled={isTogglingStatut}
                      className="px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors disabled:opacity-50 bg-destructive/10 text-destructive border-destructive/20 hover:bg-destructive/20"
                    >
                      {t('admin.dashboard.common.deactivate')}
                    </button>
                  )}
                  {!detail.est_actif && (
                    <button
                      type="button"
                      onClick={() => handleChangeStatut('ACTIF')}
                      disabled={isTogglingStatut}
                      className="px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors flex items-center gap-1.5 disabled:opacity-50 bg-forest-500/10 text-forest-600 dark:text-forest-400 border-forest-500/20 hover:bg-forest-500/20"
                    >
                      {isTogglingStatut && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                      <span>{t('common.reactivate')}</span>
                    </button>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-3 rounded-xl border border-border">
                  <p className="text-muted-foreground">{t('admin.modals.client_detail.main_balance')}</p>
                  <p className="font-semibold text-foreground text-sm">{formatXAF2(detail.solde_compte_principal)}</p>
                </div>
                <div className="p-3 rounded-xl border border-border">
                  <p className="text-muted-foreground">{t('admin.modals.client_detail.current_plan')}</p>
                  <p className="font-semibold text-primary text-sm">{detail.plan_abonnement}</p>
                </div>
                <div className="p-3 rounded-xl border border-border">
                  <p className="text-muted-foreground">{t('admin.modals.client_detail.financial_accounts')}</p>
                  <p className="font-semibold text-foreground text-sm">{detail.nombre_comptes_financiers}</p>
                </div>
                <div className="p-3 rounded-xl border border-border">
                  <p className="text-muted-foreground">{t('dashboard.nav.transactions')}</p>
                  <p className="font-semibold text-foreground text-sm">{detail.nombre_transactions}</p>
                </div>
                <div className="p-3 rounded-xl border border-border col-span-2">
                  <p className="text-muted-foreground">{t('admin.modals.client_detail.active_debts_claims')}</p>
                  <p className="font-semibold text-foreground text-sm">{detail.nombre_dettes_actives}</p>
                </div>
              </div>

              <form onSubmit={handleForcer} className="p-4 rounded-xl border border-primary/20 bg-primary/5 space-y-3">
                <p className="text-xs font-semibold text-foreground flex items-center gap-1.5">
                  <Crown className="h-3.5 w-3.5 text-primary" />
                  <span>{t('admin.modals.client_detail.force_plan_title')}</span>
                </p>
                <div className="grid grid-cols-2 gap-2">
                  <select value={idPlan} onChange={(e) => setIdPlan(e.target.value)} className="bg-background border border-border rounded-lg px-2.5 py-2 text-xs font-semibold focus:outline-hidden focus:ring-2 focus:ring-primary">
                    {plans.map((p) => <option key={p.id_plan} value={p.id_plan}>{p.nom}</option>)}
                  </select>
                  <select value={statutForce} onChange={(e) => setStatutForce(e.target.value as typeof statutForce)} className="bg-background border border-border rounded-lg px-2.5 py-2 text-xs font-semibold focus:outline-hidden focus:ring-2 focus:ring-primary">
                    <option value="ESSAI">ESSAI</option>
                    <option value="ACTIF">ACTIF</option>
                    <option value="EXPIRE">EXPIRE</option>
                    <option value="ANNULE">ANNULE</option>
                  </select>
                </div>
                <input
                  type="number"
                  min={1}
                  value={dureeJours}
                  onChange={(e) => setDureeJours(e.target.value)}
                  placeholder={t('admin.modals.client_detail.duration_placeholder')}
                  className="w-full bg-background border border-border rounded-lg px-2.5 py-2 text-xs font-semibold focus:outline-hidden focus:ring-2 focus:ring-primary"
                />
                {messageForcage && <p className="text-xs font-semibold text-forest-600 dark:text-forest-400">{messageForcage}</p>}
                <button type="submit" disabled={isForcing} className="w-full py-2 rounded-lg bg-primary text-primary-foreground text-xs font-semibold flex items-center justify-center gap-1.5 disabled:opacity-50">
                  {isForcing && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  <span>{t('admin.modals.client_detail.assign_plan')}</span>
                </button>
              </form>

              {error && <p className="text-sm text-destructive text-center">{error}</p>}
            </>
          )}
        </div>
      </div>
    </div>
  );
};

// --- 6bis. Modal Créer/Modifier un Plan Tarifaire ---
interface PlanFormData {
  nom: string;
  prix_mensuel: number;
  prix_annuel: number;
  devise: string;
  acces_dettes: boolean;
  acces_epargne: boolean;
  acces_recurrentes: boolean;
  acces_templates: boolean;
  acces_analyse: boolean;
  acces_jarvis: boolean;
  acces_rapport: boolean;
  acces_tontine: boolean;
}

interface PlanModalProps {
  isOpen: boolean;
  plan: Plan | null; // null = création d'un nouveau plan
  onClose: () => void;
  onSubmit: (data: PlanFormData) => Promise<void>;
}

// Ces 3 noms sont figés côté backend (inscription, essai gratuit, retour au
// gratuit, souscription payante) : les renommer casserait ces flux — voir
// admin.service.PLANS_SYSTEME.
const PLANS_SYSTEME = ['GRATUIT', 'ESSENTIEL', 'PREMIUM'];

const ACCES_VIDES = {
  acces_dettes: false,
  acces_epargne: false,
  acces_recurrentes: false,
  acces_templates: false,
  acces_analyse: false,
  acces_jarvis: false,
  acces_rapport: false,
  acces_tontine: false,
};

const ACCES_OPTIONS: { key: keyof typeof ACCES_VIDES; labelKey: string }[] = [
  { key: 'acces_dettes', labelKey: 'dashboard.nav.debts' },
  { key: 'acces_epargne', labelKey: 'dashboard.nav.savings' },
  { key: 'acces_recurrentes', labelKey: 'automations.recurring_title' },
  { key: 'acces_templates', labelKey: 'automations.templates_title' },
  { key: 'acces_analyse', labelKey: 'dashboard.nav.analyse' },
  { key: 'acces_jarvis', labelKey: 'dashboard.nav.jarvis' },
  { key: 'acces_rapport', labelKey: 'dashboard.nav.reports' },
  { key: 'acces_tontine', labelKey: 'admin.modals.plan.feature_tontines' },
];

export const PlanModal: React.FC<PlanModalProps> = ({ isOpen, plan, onClose, onSubmit }) => {
  const { t } = useTranslation();
  const [nom, setNom] = useState('');
  const [prixMensuel, setPrixMensuel] = useState('0');
  const [prixAnnuel, setPrixAnnuel] = useState('0');
  const [devise, setDevise] = useState('XAF');
  const [acces, setAcces] = useState(ACCES_VIDES);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    // Resynchronise à chaque ouverture — ce composant reste monté en
    // arrière-plan entre deux ouvertures (voir EditConfigModal ci-dessus).
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setError(null);
    if (plan) {
      setNom(plan.nom);
      setPrixMensuel(String(plan.prix_mensuel));
      setPrixAnnuel(String(plan.prix_annuel));
      setDevise(plan.devise);
      setAcces({
        acces_dettes: plan.acces_dettes,
        acces_epargne: plan.acces_epargne,
        acces_recurrentes: plan.acces_recurrentes,
        acces_templates: plan.acces_templates,
        acces_analyse: plan.acces_analyse,
        acces_jarvis: plan.acces_jarvis,
        acces_rapport: plan.acces_rapport,
        acces_tontine: plan.acces_tontine,
      });
    } else {
      setNom('');
      setPrixMensuel('0');
      setPrixAnnuel('0');
      setDevise('XAF');
      setAcces(ACCES_VIDES);
    }
  }, [isOpen, plan]);

  if (!isOpen) return null;

  const estPlanSysteme = plan ? PLANS_SYSTEME.includes(plan.nom) : false;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setError(null);
    try {
      await onSubmit({
        nom,
        prix_mensuel: Number(prixMensuel) || 0,
        prix_annuel: Number(prixAnnuel) || 0,
        devise,
        ...acces,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('modals.dette_operation.error'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-card w-full max-w-lg rounded-2xl border border-border shadow-2xl overflow-hidden max-h-[90vh] flex flex-col">
        <div className="p-5 border-b border-border flex items-center justify-between bg-muted/40 shrink-0">
          <div className="flex items-center gap-2">
            <Crown className="h-5 w-5 text-primary" />
            <h3 className="text-base font-semibold">{plan ? t('admin.modals.plan.title_edit') : t('admin.modals.plan.title_create')}</h3>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-muted text-muted-foreground">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4 overflow-y-auto flex-1">
          <div className="space-y-1">
            <label className="text-xs font-semibold text-muted-foreground">{t('admin.modals.plan.name_label')}</label>
            <input
              type="text"
              required
              disabled={estPlanSysteme}
              value={nom}
              onChange={(e) => setNom(e.target.value.toUpperCase())}
              placeholder={t('admin.modals.plan.name_placeholder')}
              className="w-full bg-background border border-border rounded-xl px-3.5 py-2 text-sm font-semibold focus:ring-2 focus:ring-primary focus:outline-hidden disabled:opacity-60"
            />
            {estPlanSysteme && (
              <p className="text-[11px] text-muted-foreground">{t('admin.modals.plan.system_plan_hint')}</p>
            )}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <label className="text-xs font-semibold text-muted-foreground">{t('admin.modals.plan.monthly_price_label')}</label>
              <input
                type="number"
                min={0}
                step="0.01"
                required
                value={prixMensuel}
                onChange={(e) => setPrixMensuel(e.target.value)}
                className="w-full bg-background border border-border rounded-xl px-3.5 py-2 text-sm font-semibold focus:ring-2 focus:ring-primary focus:outline-hidden"
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-semibold text-muted-foreground">{t('admin.modals.plan.yearly_price_label')}</label>
              <input
                type="number"
                min={0}
                step="0.01"
                required
                value={prixAnnuel}
                onChange={(e) => setPrixAnnuel(e.target.value)}
                className="w-full bg-background border border-border rounded-xl px-3.5 py-2 text-sm font-semibold focus:ring-2 focus:ring-primary focus:outline-hidden"
              />
            </div>
          </div>

          <div className="space-y-1">
            <label className="text-xs font-semibold text-muted-foreground">{t('admin.modals.plan.currency_label')}</label>
            <input
              type="text"
              required
              value={devise}
              onChange={(e) => setDevise(e.target.value.toUpperCase())}
              className="w-full bg-background border border-border rounded-xl px-3.5 py-2 text-sm font-semibold focus:ring-2 focus:ring-primary focus:outline-hidden"
            />
          </div>

          <div className="space-y-2">
            <span className="text-xs font-semibold text-muted-foreground">{t('admin.modals.plan.features_label')}</span>
            <div className="grid grid-cols-2 gap-2">
              {ACCES_OPTIONS.map((opt) => (
                <label key={opt.key} className="flex items-center gap-2 text-xs font-medium p-2 rounded-lg border border-border cursor-pointer hover:bg-muted/50">
                  <input
                    type="checkbox"
                    checked={acces[opt.key]}
                    onChange={(e) => setAcces((prev) => ({ ...prev, [opt.key]: e.target.checked }))}
                    className="accent-primary"
                  />
                  <span>{t(opt.labelKey)}</span>
                </label>
              ))}
            </div>
          </div>

          {error && <p className="text-xs text-destructive">{error}</p>}

          <div className="pt-2 flex gap-3">
            <button type="button" onClick={onClose} className="flex-1 py-2.5 rounded-xl border border-border text-xs font-semibold hover:bg-muted">
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="flex-1 py-2.5 rounded-xl bg-primary text-primary-foreground text-xs font-semibold shadow-md hover:bg-primary/90 flex items-center justify-center gap-2 disabled:opacity-60"
            >
              {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>{plan ? t('common.save') : t('admin.modals.plan.submit_create')}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

// --- 6. Modal Détail d'une transaction suspecte (fiche d'investigation) ---
interface TransactionSuspecteDetailModalProps {
  isOpen: boolean;
  idTransaction: number | null;
  onClose: () => void;
}

export const TransactionSuspecteDetailModal: React.FC<TransactionSuspecteDetailModalProps> = ({ isOpen, idTransaction, onClose }) => {
  const { t } = useTranslation();
  const [detail, setDetail] = useState<AdminTransactionSuspecteDetail | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen || idTransaction === null) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setIsLoading(true);
    setError(null);
    api
      .request<AdminTransactionSuspecteDetail>(`/admin/fraude/transactions/${idTransaction}`)
      .then(setDetail)
      .catch((err) => setError(err instanceof Error ? err.message : t('modals.transaction_detail.error_load')))
      .finally(() => setIsLoading(false));
  }, [isOpen, idTransaction, t]);

  if (!isOpen || idTransaction === null) return null;

  return (
    <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-card w-full max-w-md rounded-2xl border border-destructive/30 shadow-2xl overflow-hidden">
        <div className="p-5 border-b border-border flex items-center justify-between bg-destructive/10 shrink-0">
          <div className="flex items-center gap-2">
            <AlertOctagon className="h-5 w-5 text-destructive" />
            <h3 className="text-base font-semibold text-destructive">{t('admin.modals.transaction_suspecte.title')}</h3>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-muted text-muted-foreground">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6 space-y-3 text-xs">
          {isLoading ? (
            <div className="flex justify-center py-10"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
          ) : !detail ? (
            <p className="text-sm text-destructive text-center">{error ?? t('modals.transaction_detail.not_found')}</p>
          ) : (
            <>
              <div className="flex justify-between"><span className="text-muted-foreground">{t('admin.modals.transaction_suspecte.client_label')}</span><strong className="text-foreground">{detail.nom_client} ({detail.email_client})</strong></div>
              <div className="flex justify-between"><span className="text-muted-foreground">{t('modals.transaction_detail.account')}</span><strong className="text-foreground">{detail.nom_compte}</strong></div>
              <div className="flex justify-between"><span className="text-muted-foreground">{t('modals.transaction_detail.category')}</span><strong className="text-foreground">{detail.nom_categorie ?? '—'}</strong></div>
              <div className="flex justify-between"><span className="text-muted-foreground">{t('transfers.amount')}</span><strong className="text-destructive">{formatXAF2(detail.montant)}</strong></div>
              <div className="flex justify-between"><span className="text-muted-foreground">{t('modals.transaction_detail.type')}</span><strong className="text-foreground">{detail.type}</strong></div>
              <div className="flex justify-between"><span className="text-muted-foreground">{t('common.date')}</span><strong className="text-foreground">{new Date(detail.date).toLocaleDateString('fr-FR')}</strong></div>
              <div className="pt-2 mt-2 border-t border-border flex justify-between"><span className="text-muted-foreground">{t('admin.modals.transaction_suspecte.main_balance_label')}</span><strong className="text-foreground">{formatXAF2(detail.solde_compte_principal)}</strong></div>
              <div className="flex justify-between"><span className="text-muted-foreground">{t('admin.modals.transaction_suspecte.total_transactions_label')}</span><strong className="text-foreground">{detail.nombre_total_transactions_client}</strong></div>
              <div className="flex justify-between"><span className="text-muted-foreground">{t('admin.modals.transaction_suspecte.suspicious_count_label')}</span><strong className="text-destructive">{detail.nombre_transactions_suspectes_client}</strong></div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};

// --- 8. Modal Détail Avis (commentaire complet, jamais tronqué) + modération ---
interface AvisDetailModalProps {
  isOpen: boolean;
  avis: AdminAvisItem | null;
  onClose: () => void;
  onModerer: (idAvis: number, statut: 'PUBLIE' | 'REJETE') => void | Promise<void>;
}

export const AvisDetailModal: React.FC<AvisDetailModalProps> = ({ isOpen, avis, onClose, onModerer }) => {
  const { t } = useTranslation();
  if (!isOpen || !avis) return null;

  const STATUT_CLASSNAME: Record<AdminAvisItem['statut'], string> = {
    PUBLIE: 'bg-forest-500/10 text-forest-600',
    REJETE: 'bg-destructive/10 text-destructive',
    EN_ATTENTE: 'bg-amber-500/10 text-amber-600',
  };

  return (
    <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-card w-full max-w-lg rounded-2xl border border-border shadow-2xl overflow-hidden max-h-[85vh] flex flex-col">
        <div className="p-5 border-b border-border flex items-center justify-between bg-muted/40 shrink-0">
          <div className="flex items-center gap-2">
            <MessageSquareHeart className="h-5 w-5 text-primary" />
            <h3 className="text-base font-semibold">{t('admin.modals.avis_detail.title')}</h3>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-muted text-muted-foreground">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6 space-y-4 overflow-y-auto flex-1 text-xs">
          <div className="flex items-start justify-between gap-3">
            <div>
              <strong className="block text-sm text-foreground">{avis.nom_client}</strong>
              <span className="text-muted-foreground">{avis.email_client}</span>
            </div>
            <div className="flex items-center gap-0.5 shrink-0">
              {[1, 2, 3, 4, 5].map((n) => (
                <Star key={n} className={`h-4 w-4 ${n <= avis.note ? 'fill-secondary text-secondary' : 'text-muted-foreground/30'}`} />
              ))}
            </div>
          </div>

          {/* Commentaire intégral — jamais tronqué ici, contrairement à
              l'aperçu du tableau (line-clamp-2) : c'est tout l'intérêt de
              cette modale, pouvoir lire l'avis en entier avant de statuer. */}
          <div className="bg-muted/30 p-4 rounded-xl border border-border">
            <p className="text-foreground whitespace-pre-wrap wrap-break-word leading-relaxed">{avis.commentaire}</p>
          </div>

          <div className="flex items-center justify-between text-[11px] text-muted-foreground pt-1">
            <span>{t('admin.modals.avis_detail.submitted_label')} {new Date(avis.date_creation).toLocaleDateString('fr-FR')}</span>
            <span className={`inline-flex items-center gap-1 font-semibold px-2 py-0.5 rounded-full text-[11px] ${STATUT_CLASSNAME[avis.statut]}`}>
              {avis.statut}
            </span>
          </div>
        </div>

        {avis.statut === 'EN_ATTENTE' && (
          <div className="p-4 border-t border-border flex gap-3 shrink-0">
            <button
              onClick={() => onModerer(avis.id_avis, 'REJETE')}
              className="flex-1 py-2.5 rounded-xl bg-destructive/10 text-destructive text-sm font-semibold border border-destructive/20 inline-flex items-center justify-center gap-1.5 hover:bg-destructive/15"
            >
              <XCircle className="h-4 w-4" />
              <span>{t('admin.dashboard.avis.reject')}</span>
            </button>
            <button
              onClick={() => onModerer(avis.id_avis, 'PUBLIE')}
              className="flex-1 py-2.5 rounded-xl bg-forest-500/10 text-forest-600 text-sm font-semibold border border-forest-500/20 inline-flex items-center justify-center gap-1.5 hover:bg-forest-500/15"
            >
              <CheckCircle2 className="h-4 w-4" />
              <span>{t('admin.dashboard.avis.publish')}</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
};


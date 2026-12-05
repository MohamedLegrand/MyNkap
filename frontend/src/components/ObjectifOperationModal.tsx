import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { X, Loader2, AlertTriangle } from 'lucide-react';
import { api } from '../services/api';
import type { CompteFinancier, ObjectifEpargne } from '../types';

interface ObjectifOperationModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess?: () => void;
  objectif: ObjectifEpargne | null;
  operation: 'alimenter' | 'retirer' | 'abandonner';
  comptes: CompteFinancier[];
}

// Mémorise le dernier compte utilisé par sens d'opération (alimenter vs
// retirer/abandonner ont rarement le même compte source/destination) —
// même principe que TransactionModal.
const CLE_DERNIER_COMPTE = (estAlimentation: boolean) =>
  `mynkap_dernier_compte_epargne_${estAlimentation ? 'source' : 'destination'}`;

const MONTANTS_RAPIDES = [5000, 10000, 20000, 50000];

// Alimenter (verser vers l'épargne), retirer (reprendre de l'épargne) ou
// abandonner (vider et verrouiller définitivement) : même formulaire de
// base, seul l'endpoint et les champs affichés changent selon l'opération.
export const ObjectifOperationModal: React.FC<ObjectifOperationModalProps> = ({
  isOpen, onClose, onSuccess, objectif, operation, comptes,
}) => {
  const { t } = useTranslation();
  const [montant, setMontant] = useState('');
  const [idCompte, setIdCompte] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [objectifFrais, setObjectifFrais] = useState<ObjectifEpargne | null>(null);
  // Verrou virtuel : renseigné quand le serveur refuse un retrait anticipé
  // (409 RETRAIT_ANTICIPE) faute de confirmation — déclenche l'avertissement.
  const [retraitAnticipe, setRetraitAnticipe] = useState<{ moisRestants: number } | null>(null);

  useEffect(() => {
    if (isOpen && comptes.length > 0 && !idCompte) {
      let dernierCompte: string | null = null;
      try {
        dernierCompte = localStorage.getItem(CLE_DERNIER_COMPTE(operation === 'alimenter'));
      } catch {
        // Stockage indisponible (navigation privée...) : retombe sur le premier compte.
      }
      const dernierToujoursValide = dernierCompte && comptes.some((c) => String(c.id_compte) === dernierCompte);
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setIdCompte(dernierToujoursValide ? dernierCompte! : String(comptes[0].id_compte));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, comptes, operation]);

  useEffect(() => {
    // Relit l'objectif depuis le serveur à l'ouverture plutôt que de se fier
    // à la liste locale (potentiellement périmée) — pas une synchronisation
    // d'état dérivé.
    if (isOpen && objectif) {
      api.request<ObjectifEpargne>(`/epargne/${objectif.id_objectif}`).then(setObjectifFrais).catch(() => {});
    } else {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setObjectifFrais(null);
    }
  }, [isOpen, objectif]);

  if (!isOpen || !objectif) return null;

  const objectifAffiche = objectifFrais ?? objectif;
  const estAlimentation = operation === 'alimenter';
  const estAbandon = operation === 'abandonner';
  const endpoint = `/epargne/${objectifAffiche.id_objectif}/${operation}`;

  const soumettre = async (confirmerRetraitAnticipe: boolean) => {
    if (!idCompte) return;
    setError(null);
    setIsSubmitting(true);
    try {
      const body = estAbandon
        ? { id_compte_destination: Number(idCompte) }
        : {
            montant: Number(montant),
            [estAlimentation ? 'id_compte_source' : 'id_compte_destination']: Number(idCompte),
            // N'ajoute le drapeau que pour un retrait explicitement confirmé.
            ...(operation === 'retirer' && confirmerRetraitAnticipe ? { confirmer_retrait_anticipe: true } : {}),
          };
      await api.request(endpoint, { method: 'POST', body: JSON.stringify(body) });
      if (!estAbandon) {
        try {
          localStorage.setItem(CLE_DERNIER_COMPTE(estAlimentation), idCompte);
        } catch {
          // Purement un confort, jamais bloquant.
        }
      }
      setMontant('');
      setRetraitAnticipe(null);
      onSuccess?.();
      onClose();
    } catch (err) {
      const erreur = err as Error & { status?: number; detail?: { code?: string; mois_restants?: number } };
      if (operation === 'retirer' && erreur.status === 409 && erreur.detail?.code === 'RETRAIT_ANTICIPE') {
        // Pas une vraie erreur : le serveur demande une confirmation. On
        // affiche l'avertissement plutôt qu'un message d'échec.
        setRetraitAnticipe({ moisRestants: erreur.detail.mois_restants ?? 0 });
      } else {
        setError(erreur instanceof Error ? erreur.message : t('modals.objectif_operation.error'));
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    soumettre(false);
  };

  const titre = estAlimentation ? t('savings.contribute') : estAbandon ? t('savings.abandon') : t('savings.withdraw');

  return (
    <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-card w-full max-w-sm rounded-2xl border border-border shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-200">
        <div className="p-5 border-b border-border flex items-center justify-between bg-muted/40">
          <h3 className="text-lg font-semibold tracking-tight">{titre} — {objectifAffiche.nom}</h3>
          <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-muted text-muted-foreground hover:text-foreground transition-colors">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {estAbandon ? (
            <div className="p-3.5 rounded-xl bg-destructive/10 border border-destructive/20 flex items-start gap-2.5">
              <AlertTriangle className="h-4 w-4 text-destructive shrink-0 mt-0.5" />
              <p className="text-xs text-destructive leading-relaxed">
                {t('modals.objectif_operation.abandon_warning', { montant: Number(objectifAffiche.montant_actuel).toLocaleString('fr-FR') })}
              </p>
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">
              {estAlimentation ? t('modals.objectif_operation.currently_saved') : t('modals.objectif_operation.available_for_withdrawal')} : <strong className="text-foreground">{Number(objectifAffiche.montant_actuel).toLocaleString('fr-FR')} XAF</strong>
            </p>
          )}

          {!estAbandon && (
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-muted-foreground">{t('modals.dette_operation.amount_label')}</label>
              <input
                type="number"
                required
                min={1}
                max={estAlimentation ? undefined : objectifAffiche.montant_actuel}
                placeholder="ex: 20000"
                value={montant}
                onChange={(e) => { setMontant(e.target.value); setRetraitAnticipe(null); }}
                className="w-full bg-background border border-border rounded-xl px-3.5 py-2.5 text-sm font-semibold focus:outline-hidden focus:ring-2 focus:ring-primary"
              />
              <div className="flex flex-wrap gap-1.5">
                {MONTANTS_RAPIDES.filter((m) => estAlimentation || m <= Number(objectifAffiche.montant_actuel)).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setMontant(String(m))}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-colors ${
                      montant === String(m)
                        ? 'bg-primary text-primary-foreground border-primary'
                        : 'border-border text-muted-foreground hover:border-primary/50 hover:text-foreground'
                    }`}
                  >
                    {m.toLocaleString('fr-FR')}
                  </button>
                ))}
                {!estAlimentation && Number(objectifAffiche.montant_actuel) > 0 && (
                  <button
                    type="button"
                    onClick={() => setMontant(String(objectifAffiche.montant_actuel))}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-colors ${
                      montant === String(objectifAffiche.montant_actuel)
                        ? 'bg-primary text-primary-foreground border-primary'
                        : 'border-border text-muted-foreground hover:border-primary/50 hover:text-foreground'
                    }`}
                  >
                    {t('modals.objectif_operation.withdraw_all')}
                  </button>
                )}
              </div>
            </div>
          )}

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-muted-foreground">
              {estAlimentation ? t('modals.objectif_operation.source_account') : t('modals.objectif_operation.destination_account')}
            </label>
            <select
              value={idCompte}
              onChange={(e) => setIdCompte(e.target.value)}
              className="w-full bg-background border border-border rounded-xl px-3.5 py-2.5 text-sm font-semibold focus:outline-hidden focus:ring-2 focus:ring-primary"
            >
              {comptes.map((c) => (
                <option key={c.id_compte} value={c.id_compte}>{c.nom}</option>
              ))}
            </select>
          </div>

          {/* Verrou virtuel : avertissement avant de puiser dans l'épargne
              projet non arrivée à échéance. Le client peut confirmer. */}
          {retraitAnticipe && (
            <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-start gap-2.5">
              <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-500 shrink-0 mt-0.5" />
              <p className="text-xs text-amber-700 dark:text-amber-400 leading-relaxed">
                {t('modals.objectif_operation.early_withdraw_warning', { count: retraitAnticipe.moisRestants })}
              </p>
            </div>
          )}

          {error && <p className="text-sm text-destructive text-center">{error}</p>}

          {retraitAnticipe ? (
            <div className="pt-2 flex gap-3">
              <button type="button" onClick={() => setRetraitAnticipe(null)} className="flex-1 py-3 px-4 rounded-xl border border-border text-sm font-semibold hover:bg-muted">
                {t('modals.objectif_operation.keep_saving')}
              </button>
              <button
                type="button"
                onClick={() => soumettre(true)}
                disabled={isSubmitting || !idCompte}
                className="flex-1 py-3 px-4 rounded-xl bg-amber-600 text-white text-sm font-semibold shadow-md hover:bg-amber-600/90 flex items-center justify-center gap-2 disabled:opacity-50"
              >
                {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
                <span>{t('modals.objectif_operation.withdraw_anyway')}</span>
              </button>
            </div>
          ) : (
            <div className="pt-2 flex gap-3">
              <button type="button" onClick={onClose} className="flex-1 py-3 px-4 rounded-xl border border-border text-sm font-semibold hover:bg-muted">
                {t('common.cancel')}
              </button>
              <button
                type="submit"
                disabled={isSubmitting || !idCompte}
                className={`flex-1 py-3 px-4 rounded-xl text-sm font-semibold shadow-md flex items-center justify-center gap-2 disabled:opacity-50 ${
                  estAbandon ? 'bg-destructive text-destructive-foreground hover:bg-destructive/90' : 'bg-primary text-primary-foreground hover:bg-primary/95'
                }`}
              >
                {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
                <span>{estAbandon ? t('modals.objectif_operation.confirm_abandon') : t('common.confirm')}</span>
              </button>
            </div>
          )}
        </form>
      </div>
    </div>
  );
};

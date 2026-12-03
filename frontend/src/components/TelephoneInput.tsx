import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Phone } from 'lucide-react';
import {
  PAYS_TELEPHONE,
  composerTelephone,
  decouperTelephone,
  longueurAttendue,
  paysParCode,
} from '../utils/telephone';

interface TelephoneInputProps {
  id: string;
  /** Numéro complet (« +237655500393 ») ou vide. */
  value: string;
  onChange: (numeroComplet: string) => void;
  required?: boolean;
}

/**
 * Téléphone en deux temps : le client choisit d'abord son pays (+237
 * Cameroun par défaut), puis tape son numéro — chiffres seulement.
 * `onChange` reçoit toujours le numéro complet au format international.
 */
export const TelephoneInput: React.FC<TelephoneInputProps> = ({ id, value, onChange, required }) => {
  const { t } = useTranslation();
  const initial = decouperTelephone(value);
  const [pays, setPays] = useState(initial.pays);
  const [national, setNational] = useState(initial.national);
  const [touche, setTouche] = useState(false);

  // Valeur chargée après coup (profil) ou remplacée de l'extérieur : on
  // resynchronise le sélecteur et le champ.
  useEffect(() => {
    if (value && value !== composerTelephone(pays, national)) {
      const decoupe = decouperTelephone(value);
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setPays(decoupe.pays);
      setNational(decoupe.national);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  const changer = (nouveauPays: typeof pays, nouveauNational: string) => {
    setPays(nouveauPays);
    setNational(nouveauNational);
    onChange(nouveauNational ? composerTelephone(nouveauPays, nouveauNational) : '');
  };

  const attendu = touche && national ? longueurAttendue(pays, national) : null;

  return (
    <div className="space-y-1">
      <div className="flex gap-2">
        <select
          aria-label={t('auth.phone_country')}
          value={pays.code}
          onChange={(e) => changer(paysParCode(e.target.value), national)}
          className="shrink-0 w-[8.5rem] rounded-xl border border-border bg-background px-2.5 py-2.5 text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-primary/40"
        >
          {PAYS_TELEPHONE.map((p) => (
            <option key={p.code} value={p.code}>
              {p.drapeau} {p.nom} +{p.indicatif}
            </option>
          ))}
        </select>
        <div className="relative flex-1 min-w-0">
          <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 flex items-center gap-1.5 text-sm font-semibold text-muted-foreground">
            <Phone className="h-4 w-4" />+{pays.indicatif}
          </span>
          <input
            id={id}
            type="tel"
            inputMode="numeric"
            autoComplete="tel-national"
            required={required}
            value={national}
            onChange={(e) => changer(pays, e.target.value.replace(/[^\d\s]/g, ''))}
            onBlur={() => setTouche(true)}
            placeholder={pays.code === 'CM' ? '6XX XXX XXX' : ''}
            style={{ paddingLeft: `${3.4 + pays.indicatif.length * 0.55}rem` }}
            className="w-full rounded-xl border border-border bg-background py-2.5 pr-3 text-sm focus:outline-none focus:ring-2 focus:ring-primary/40"
          />
        </div>
      </div>
      {attendu && (
        <p className="text-xs text-destructive">
          {t('auth.phone_length', { pays: pays.nom, indicatif: pays.indicatif, attendu })}
        </p>
      )}
    </div>
  );
};

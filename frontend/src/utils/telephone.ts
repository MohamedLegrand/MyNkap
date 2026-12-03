// Pays proposés dans le sélecteur de téléphone (inscription, profil) — même
// liste et mêmes règles que le backend (backend/app/core/telephone.py), qui
// reste seul juge : ce contrôle-ci sert à prévenir le client avant l'envoi.
export interface PaysTelephone {
  code: string;
  nom: string;
  drapeau: string;
  indicatif: string;
  min: number;
  max: number;
  // Le 0 initial fait partie du numéro (Côte d'Ivoire, Bénin) ; ailleurs
  // c'est un préfixe local retiré.
  garderZero?: boolean;
}

export const PAYS_TELEPHONE: PaysTelephone[] = [
  { code: 'CM', nom: 'Cameroun', drapeau: '🇨🇲', indicatif: '237', min: 9, max: 9 },
  { code: 'SN', nom: 'Sénégal', drapeau: '🇸🇳', indicatif: '221', min: 9, max: 9 },
  { code: 'CI', nom: "Côte d'Ivoire", drapeau: '🇨🇮', indicatif: '225', min: 10, max: 10, garderZero: true },
  { code: 'GA', nom: 'Gabon', drapeau: '🇬🇦', indicatif: '241', min: 7, max: 9 },
  { code: 'CD', nom: 'RD Congo', drapeau: '🇨🇩', indicatif: '243', min: 9, max: 9 },
  { code: 'CG', nom: 'Congo', drapeau: '🇨🇬', indicatif: '242', min: 9, max: 9 },
  { code: 'TD', nom: 'Tchad', drapeau: '🇹🇩', indicatif: '235', min: 8, max: 8 },
  { code: 'CF', nom: 'Centrafrique', drapeau: '🇨🇫', indicatif: '236', min: 8, max: 8 },
  { code: 'ML', nom: 'Mali', drapeau: '🇲🇱', indicatif: '223', min: 8, max: 8 },
  { code: 'BF', nom: 'Burkina Faso', drapeau: '🇧🇫', indicatif: '226', min: 8, max: 8 },
  { code: 'TG', nom: 'Togo', drapeau: '🇹🇬', indicatif: '228', min: 8, max: 8 },
  { code: 'BJ', nom: 'Bénin', drapeau: '🇧🇯', indicatif: '229', min: 8, max: 10, garderZero: true },
  { code: 'NE', nom: 'Niger', drapeau: '🇳🇪', indicatif: '227', min: 8, max: 8 },
  { code: 'GW', nom: 'Guinée-Bissau', drapeau: '🇬🇼', indicatif: '245', min: 7, max: 9 },
  { code: 'GN', nom: 'Guinée', drapeau: '🇬🇳', indicatif: '224', min: 9, max: 9 },
  { code: 'GM', nom: 'Gambie', drapeau: '🇬🇲', indicatif: '220', min: 7, max: 7 },
];

export const PAYS_PAR_DEFAUT = PAYS_TELEPHONE[0]; // Cameroun, +237

export const paysParCode = (code: string): PaysTelephone =>
  PAYS_TELEPHONE.find((p) => p.code === code) ?? PAYS_PAR_DEFAUT;

const chiffresNationaux = (pays: PaysTelephone, saisie: string): string => {
  const chiffres = saisie.replace(/\D/g, '');
  return pays.garderZero ? chiffres : chiffres.replace(/^0+/, '');
};

/** Numéro complet au format enregistré : « +237655500393 ». */
export const composerTelephone = (pays: PaysTelephone, saisie: string): string =>
  `+${pays.indicatif}${chiffresNationaux(pays, saisie)}`;

/** Sépare un numéro enregistré en pays + partie nationale (pour l'éditer). */
export const decouperTelephone = (numero: string | null | undefined): { pays: PaysTelephone; national: string } => {
  const chiffres = (numero ?? '').replace(/\D/g, '');
  const pays = PAYS_TELEPHONE.find((p) => (numero ?? '').trim().startsWith('+') && chiffres.startsWith(p.indicatif));
  if (pays) return { pays, national: chiffres.slice(pays.indicatif.length) };
  return { pays: PAYS_PAR_DEFAUT, national: chiffres.replace(/^237(?=\d{9}$)/, '') };
};

/** `null` si le numéro est plausible pour ce pays, sinon le nombre de chiffres attendu. */
export const longueurAttendue = (pays: PaysTelephone, saisie: string): string | null => {
  const n = chiffresNationaux(pays, saisie).length;
  if (n >= pays.min && n <= pays.max) return null;
  return pays.min === pays.max ? `${pays.min}` : `${pays.min}-${pays.max}`;
};

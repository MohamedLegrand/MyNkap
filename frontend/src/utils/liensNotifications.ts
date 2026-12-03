// Les liens des notifications sont des chemins de l'application mobile
// (ex. « /jarvis », « /epargne/simulateur »), communs aux deux clients. Sur
// le web, ils correspondent à un onglet du tableau de bord ; les autres
// (questionnaire « /retour?token=… », « /admin?tab=… ») sont de vraies
// routes web et passent tels quels.
const ONGLETS_WEB: Record<string, string> = {
  '/comptes': 'accounts',
  '/transferts': 'accounts',
  '/recharges': 'accounts',
  '/transactions': 'transactions',
  '/budgets': 'budgets',
  '/categories': 'budgets',
  '/epargne': 'savings',
  '/dettes': 'debts',
  '/jarvis': 'jarvis',
  '/analyse': 'analyse',
  '/recurrences': 'automatisations',
  '/modeles': 'automatisations',
  '/rapports': 'reports',
  '/notifications': 'overview',
};

export const cheminWebPourLien = (lien: string): string => {
  const chemin = lien.split('?')[0];
  const racine = '/' + (chemin.split('/')[1] ?? '');
  const onglet = ONGLETS_WEB[chemin] ?? ONGLETS_WEB[racine];
  return onglet ? `/dashboard?tab=${onglet}` : lien;
};

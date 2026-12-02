import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  LayoutDashboard,
  Wallet,
  Receipt,
  PieChart,
  PiggyBank,
  HandCoins,
  Bot,
  LineChart,
  Repeat,
  FileText,
  Sun,
  Moon,
  LogOut,
  Menu,
  X,
  Crown,
  Sparkles,
  CheckCircle2,
  Lock,
  Settings,
} from 'lucide-react';
import { useAuthStore } from '../store';
import { api } from '../services/api';
import { NotificationsBell } from '../components/NotificationsBell';
import { JarvisFloatingBubble } from '../components/JarvisFloatingBubble';
import { Avatar } from '../components/Avatar';
import { LanguageSwitcher } from '../components/LanguageSwitcher';
import { HintTooltip } from '../components/HintTooltip';
import { useDarkMode } from '../hooks/useDarkMode';
import { NoIndex } from '../components/NoIndex';
import type { Plan, Abonnement } from '../types';

interface DashboardLayoutProps {
  children: React.ReactNode;
  activeTab?: string;
  onTabChange?: (tab: string) => void;
  onOpenUpgradeModal?: () => void;
  plan?: Plan | null;
  abonnement?: Abonnement | null;
  nombreComptes?: number;
}

// Nombre de jours restants avant la fin de l'essai gratuit (arrondi au
// jour supérieur pour ne jamais afficher "0 jour" alors qu'il en reste
// encore quelques heures).
const joursRestants = (dateFin: string): number =>
  Math.max(0, Math.ceil((new Date(dateFin).getTime() - Date.now()) / 86_400_000));

export const DashboardLayout: React.FC<DashboardLayoutProps> = ({
  children,
  activeTab = 'overview',
  onTabChange,
  onOpenUpgradeModal,
  plan,
  abonnement,
  nombreComptes = 0,
}) => {
  const { t } = useTranslation();
  const LABEL_PLAN: Record<string, string> = {
    GRATUIT: t('dashboard.plan_free'),
    ESSENTIEL: t('dashboard.plan_standard'),
    PREMIUM: t('dashboard.plan_premium'),
  };
  const nomPlan = plan?.nom ?? 'GRATUIT';
  const estEnEssai = abonnement?.statut === 'ESSAI' && !!abonnement.date_fin;
  // Rien à proposer au-dessus de PREMIUM une fois l'essai terminé — le
  // bouton "upgrade" n'a alors plus de sens (voir plus bas).
  const dejaAuMaximum = nomPlan === 'PREMIUM' && !estEnEssai;
  const { theme, toggleTheme } = useDarkMode();
  const navigate = useNavigate();
  const logout = useAuthStore((state) => state.logout);
  const client = useAuthStore((state) => state.client);
  const refreshToken = useAuthStore((state) => state.refreshToken);

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const handleLogout = () => {
    if (refreshToken) {
      // Révoque le refresh token côté serveur ; ne bloque jamais la
      // déconnexion locale si l'appel échoue (backend éteint, etc.).
      api.request('/auth/logout', {
        method: 'POST',
        body: JSON.stringify({ refresh_token: refreshToken }),
      }).catch(() => {});
    }
    logout();
    navigate('/login');
  };

  const navItems = [
    { id: 'overview', label: t('dashboard.nav.overview'), icon: LayoutDashboard },
    { id: 'accounts', label: t('dashboard.nav.accounts'), icon: Wallet, badge: nombreComptes > 0 ? String(nombreComptes) : undefined },
    { id: 'transactions', label: t('dashboard.nav.transactions'), icon: Receipt },
    { id: 'budgets', label: t('dashboard.nav.budgets'), icon: PieChart },
    { id: 'savings', label: t('dashboard.nav.savings'), icon: PiggyBank, gate: 'acces_epargne' as const },
    { id: 'debts', label: t('dashboard.nav.debts'), icon: HandCoins, gate: 'acces_dettes' as const },
    { id: 'jarvis', label: t('dashboard.nav.jarvis'), icon: Bot, isNew: true, gate: 'acces_jarvis' as const },
    { id: 'analyse', label: t('dashboard.nav.analyse'), icon: LineChart, gate: 'acces_analyse' as const },
    { id: 'automatisations', label: t('dashboard.nav.automations'), icon: Repeat, gate: 'acces_recurrentes' as const },
    // Pas de `gate` ici : RELEVE_TRANSACTIONS et BILAN_BUDGETAIRE sont
    // gratuits pour tous les paliers (seuls certains types de rapports,
    // filtrés à l'intérieur de la page elle-même, sont réservés — voir
    // TYPES_RAPPORT dans ClientDashboard.tsx). `acces_rapport` n'est encore
    // activé par aucun plan, gater l'onglet dessus le cacherait pour tout
    // le monde.
    { id: 'reports', label: t('dashboard.nav.reports'), icon: FileText },
    { id: 'settings', label: t('dashboard.nav.settings'), icon: Settings },
  ];

  // Tous les items restent visibles, même ceux réservés à un palier
  // supérieur — un cadenas les distingue (voir le rendu plus bas) mais
  // l'onglet reste cliquable : la page affiche alors une LockedFeatureBanner
  // (voir ClientDashboard.tsx) plutôt que de faire disparaître le module
  // sans explication, notamment quand le client y a déjà des données
  // enregistrées avant un downgrade ou la fin de son essai.
  const navItemsVisibles = navItems;
  const estVerrouille = (item: (typeof navItems)[number]) => !!item.gate && !plan?.[item.gate];

  // Barre d'onglets du bas (mobile / PWA) : les 4 écrans les plus utilisés,
  // le reste est accessible via « Plus » qui ouvre le menu complet.
  const ONGLETS_BAS = ['overview', 'accounts', 'transactions', 'budgets'];
  const ongletsBas = navItems.filter((item) => ONGLETS_BAS.includes(item.id));
  const plusActif = !ONGLETS_BAS.includes(activeTab);

  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col md:flex-row font-sans transition-colors duration-200">
      <NoIndex />
      {/* 1. Sidebar Latérale Desktop */}
      <aside className="hidden md:flex flex-col w-64 border-r border-border bg-card/60 backdrop-blur-md sticky top-0 h-screen z-30">
        {/* Brand Header */}
        <div className="p-5 border-b border-border flex items-center justify-between">
          <div className="flex items-center gap-3">
            <img src="/logo-mynkap.svg" alt="MyNkap Logo" className="h-14 w-20 rounded-xl object-contain bg-white p-1 shadow-xs border border-border" />
            <div>
              <span className="text-xl font-black tracking-tight text-primary">
                MyNkap
              </span>
              <span className="block text-[10px] uppercase tracking-wider font-semibold text-muted-foreground">
                {t('dashboard.tagline')}
              </span>
            </div>
          </div>
        </div>

        {/* User Badge / Plan */}
        <div className="p-4 border-b border-border bg-muted/30">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-medium text-muted-foreground">
              {estEnEssai ? t('dashboard.trial_label') : t('dashboard.current_plan_label')}
            </span>
            <span className="inline-flex items-center gap-1 text-[11px] font-bold text-primary bg-primary/10 px-2 py-0.5 rounded-full border border-primary/20">
              <Crown className="h-3 w-3" />
              <span>{LABEL_PLAN[nomPlan] ?? nomPlan}</span>
            </span>
          </div>
          {estEnEssai && abonnement?.date_fin && (
            <p className="text-[11px] text-muted-foreground mb-2">
              {t('dashboard.trial_prefix')}{' '}
              <strong className="text-foreground">{t('dashboard.days_count', { count: joursRestants(abonnement.date_fin) })}</strong>.
            </p>
          )}
          {dejaAuMaximum ? (
            <p className="text-[11px] font-semibold text-forest-600 dark:text-forest-400 flex items-center justify-center gap-1.5 py-1.5">
              <CheckCircle2 className="h-3.5 w-3.5" />
              <span>{t('dashboard.all_unlocked')}</span>
            </p>
          ) : (
            <button
              onClick={onOpenUpgradeModal}
              className="w-full text-xs font-semibold py-1.5 px-3 rounded-lg bg-primary/10 hover:bg-primary/20 text-primary transition-colors flex items-center justify-center gap-1.5"
            >
              <Sparkles className="h-3.5 w-3.5 text-primary" />
              <span>{estEnEssai ? t('dashboard.keep_access') : t('dashboard.upgrade')}</span>
            </button>
          )}
        </div>

        {/* Navigation Items */}
        <nav className="flex-1 p-3 space-y-1.5 overflow-y-auto">
          {navItemsVisibles.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            const verrouille = estVerrouille(item);

            return (
              <button
                key={item.id}
                onClick={() => {
                  onTabChange?.(item.id);
                }}
                className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-semibold transition-all ${
                  isActive
                    ? 'bg-primary text-primary-foreground shadow-md shadow-primary/20'
                    : verrouille
                    ? 'text-muted-foreground/60 hover:text-muted-foreground hover:bg-muted/60'
                    : 'text-muted-foreground hover:text-foreground hover:bg-muted/80'
                }`}
              >
                <div className="flex items-center gap-3">
                  <Icon className={`h-4 w-4 ${isActive ? 'text-primary-foreground' : verrouille ? 'text-muted-foreground/60' : 'text-muted-foreground'}`} />
                  <span>{item.label}</span>
                </div>
                {verrouille && <Lock className={`h-3.5 w-3.5 shrink-0 ${isActive ? 'text-primary-foreground' : 'text-muted-foreground/60'}`} />}
                {item.badge && (
                  <span className={`text-xs px-2 py-0.5 rounded-full font-bold ${
                    isActive ? 'bg-primary-foreground/20 text-primary-foreground' : 'bg-muted text-muted-foreground'
                  }`}>
                    {item.badge}
                  </span>
                )}
                {item.isNew && !verrouille && (
                  <span className="text-[10px] uppercase font-black px-1.5 py-0.5 rounded-md bg-secondary/15 text-secondary border border-secondary/30">
                    IA
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Footer Sidebar */}
        <div className="p-4 border-t border-border space-y-2">
          <div className="flex items-center gap-2">
            <LanguageSwitcher className="flex-1 justify-center" />
            <button
              onClick={toggleTheme}
              title={t('common.toggle_theme')}
              className="p-2 rounded-xl bg-muted hover:bg-accent text-foreground border border-border transition-colors duration-150"
            >
              {theme === 'light' ? <Moon className="h-4 w-4 text-secondary" /> : <Sun className="h-4 w-4 text-secondary" />}
            </button>
          </div>

          <button
            onClick={handleLogout}
            className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-semibold text-destructive hover:bg-destructive/10 transition-colors"
          >
            <LogOut className="h-4 w-4" />
            <span>{t('dashboard.logout')}</span>
          </button>
        </div>
      </aside>

      {/* 2. Drawer Mobile Menu */}
      <div className="md:hidden sticky top-0 z-40 bg-background/90 backdrop-blur-md border-b border-border px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <img src="/logo-mynkap.svg" alt="MyNkap Logo" className="h-12 w-[70px] rounded-xl object-contain bg-white p-1 border border-border" />
          <span className="text-xl font-black text-primary">
            MyNkap
          </span>
        </div>

        <div className="flex items-center gap-2">
          <LanguageSwitcher />
          <NotificationsBell basePath="/notifications" />
          <button
            onClick={toggleTheme}
            aria-label={t('common.toggle_theme')}
            className="p-2 rounded-xl bg-muted text-foreground border border-border"
          >
            {theme === 'light' ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4 text-secondary" />}
          </button>
        </div>
      </div>

      {mobileMenuOpen && (
        <div className="md:hidden fixed inset-0 z-50 bg-background/95 backdrop-blur-xl flex flex-col p-6 pb-[calc(1.5rem+env(safe-area-inset-bottom))] space-y-4">
          <div className="flex justify-between items-center pb-4 border-b border-border">
            <div className="flex items-center gap-3">
              <img src="/logo-mynkap.svg" alt="MyNkap Logo" className="h-14 w-20 rounded-xl object-contain bg-white p-1" />
              <span className="text-xl font-black text-primary">MyNkap</span>
            </div>
            <button onClick={() => setMobileMenuOpen(false)} className="p-2 rounded-xl bg-muted">
              <X className="h-6 w-6" />
            </button>
          </div>

          <nav className="space-y-2 flex-1 min-h-0 overflow-y-auto">
            {navItemsVisibles.map((item) => {
              const Icon = item.icon;
              const verrouille = estVerrouille(item);
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    onTabChange?.(item.id);
                    setMobileMenuOpen(false);
                  }}
                  className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl font-semibold text-base ${
                    activeTab === item.id ? 'bg-primary text-primary-foreground' : verrouille ? 'text-muted-foreground/60' : 'text-muted-foreground'
                  }`}
                >
                  <Icon className="h-5 w-5" />
                  <span className="flex-1 text-left">{item.label}</span>
                  {verrouille && <Lock className="h-4 w-4 shrink-0" />}
                </button>
              );
            })}
          </nav>

          <button
            onClick={handleLogout}
            className="w-full py-3 rounded-xl bg-destructive/10 text-destructive font-bold flex items-center justify-center gap-2"
          >
            <LogOut className="h-5 w-5" />
            <span>{t('dashboard.logout')}</span>
          </button>
        </div>
      )}

      {/* 3. Zone de Contenu Principal (Main Section) */}
      <main className="flex-1 flex flex-col min-w-0 min-h-screen">
        {/* Top Navbar Header */}
        <header className="hidden md:flex items-center justify-between h-16 px-8 border-b border-border bg-card sticky top-0 z-20">
          <div className="flex items-center gap-2.5">
            <h1 className="text-lg font-bold text-foreground capitalize tracking-tight">
              {navItems.find(i => i.id === activeTab)?.label || t('dashboard.default_title')}
            </h1>
            <HintTooltip text={t(`dashboard.nav_hints.${activeTab}`)} />
          </div>

          <div className="flex items-center gap-4">
            <LanguageSwitcher />

            {/* Notifications */}
            <NotificationsBell basePath="/notifications" />

            {/* User Profile Info — cliquable pour ouvrir la page Paramètres */}
            <button
              onClick={() => onTabChange?.('settings')}
              title={t('dashboard.my_profile')}
              className="flex items-center gap-3 pl-2 rounded-xl hover:bg-muted transition-colors py-1 pr-2"
            >
              <Avatar src={client?.profile?.avatar} nom={client?.first_name || 'M'} className="h-9 w-9" />
              <div className="text-left">
                <span className="block text-xs font-bold leading-tight">
                  {client?.first_name ? `${client.first_name} ${client.last_name || ''}` : 'Mohamed Legrand'}
                </span>
                <span className="block text-[10px] text-muted-foreground leading-tight">
                  {client?.email || 'client@mynkap.cm'}
                </span>
              </div>
              <Settings className="h-4 w-4 text-muted-foreground shrink-0" />
            </button>
          </div>
        </header>

        {/* Content Body */}
        <div className="flex-1 p-4 sm:p-6 lg:p-8 space-y-6 pb-[calc(6rem+env(safe-area-inset-bottom))] md:pb-8">
          {children}
        </div>
      </main>

      {/* 4. Barre d'onglets du bas (mobile / PWA), style application native */}
      <nav
        aria-label={t('dashboard.nav.mobile_label')}
        className="md:hidden fixed bottom-0 inset-x-0 z-40 bg-card/95 backdrop-blur-md border-t border-border pb-[env(safe-area-inset-bottom)]"
      >
        <div className="grid grid-cols-5 h-16">
          {ongletsBas.map((item) => {
            const Icon = item.icon;
            const actif = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onTabChange?.(item.id)}
                aria-current={actif ? 'page' : undefined}
                className={`flex flex-col items-center justify-center gap-1 min-w-0 px-1 active:scale-95 transition-transform ${
                  actif ? 'text-primary dark:text-secondary' : 'text-muted-foreground'
                }`}
              >
                <span className={`flex items-center justify-center h-7 w-12 rounded-full ${actif ? 'bg-primary/10 dark:bg-secondary/20' : ''}`}>
                  <Icon className="h-5 w-5" />
                </span>
                <span className={`text-[10px] leading-none truncate max-w-full ${actif ? 'font-bold' : 'font-medium'}`}>{t(`dashboard.nav_short.${item.id}`)}</span>
              </button>
            );
          })}
          <button
            onClick={() => setMobileMenuOpen(true)}
            aria-label={t('common.open_menu')}
            className={`flex flex-col items-center justify-center gap-1 min-w-0 px-1 active:scale-95 transition-transform ${
              plusActif ? 'text-primary dark:text-secondary' : 'text-muted-foreground'
            }`}
          >
            <span className={`flex items-center justify-center h-7 w-12 rounded-full ${plusActif ? 'bg-primary/10 dark:bg-secondary/20' : ''}`}>
              <Menu className="h-5 w-5" />
            </span>
            <span className={`text-[10px] leading-none ${plusActif ? 'font-bold' : 'font-medium'}`}>{t('dashboard.nav.more')}</span>
          </button>
        </div>
      </nav>

      {/* Bulle flottante JARVIS : accessible en permanence sur tous les onglets,
          sauf ceux où le widget complet est déjà affiché en ligne (page dédiée
          "Assistant JARVIS IA" et "Vue d'ensemble"), pour éviter deux widgets
          superposés au même endroit de l'écran. */}
      {plan?.acces_jarvis && activeTab !== 'jarvis' && activeTab !== 'overview' && <JarvisFloatingBubble />}
    </div>
  );
};

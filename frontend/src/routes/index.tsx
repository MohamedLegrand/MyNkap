import React, { useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useNavigate, useParams, useSearchParams, useLocation, Link } from 'react-router-dom';
import {
  Sun, Moon, Check,
  MessageSquare, TrendingUp, Shield, Database, Lock, Menu, X, Users, Globe,
  HelpCircle, Mail, Loader2, User, Wallet, Star, Smartphone,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { api } from '../services/api';
import { useAuthStore } from '../store';
import type { TokenResponse, Client, AvisPublic } from '../types';
import { OtpVerificationStep } from '../components/OtpVerificationStep';
import { GoogleSignInButton } from '../components/GoogleSignInButton';
import { LanguageSwitcher } from '../components/LanguageSwitcher';
import { Seo } from '../components/Seo';
import { StructuredData } from '../components/StructuredData';
import { useDarkMode } from '../hooks/useDarkMode';
import { PasswordInput } from '../components/PasswordInput';
import { TelephoneInput } from '../components/TelephoneInput';
import { Avatar } from '../components/Avatar';
import { FlyerPage } from '../pages/FlyerPage';
import { Helmet } from 'react-helmet-async';
import {
  DESCRIPTION_INDEX_GUIDES,
  GUIDES,
  TITRE_INDEX_GUIDES,
  donneesStructureesGuide,
  guideParSlug,
} from '../content/guides';
import { SITE_URL } from '../config/seo';

// Décode la charge utile d'un jeton d'identité Google (JWT) côté client,
// uniquement pour connaître l'e-mail (et, à l'inscription, le prénom/nom) à
// afficher ou pré-remplir — la vérification de signature qui fait foi reste
// faite par le backend (voir POST /auth/google).
const decoderProfilGoogle = (credential: string): { email: string; prenom: string; nom: string } => {
  try {
    const payload = JSON.parse(atob(credential.split('.')[1]));
    return {
      email: typeof payload.email === 'string' ? payload.email : '',
      prenom: typeof payload.given_name === 'string' ? payload.given_name : '',
      nom: typeof payload.family_name === 'string' ? payload.family_name : '',
    };
  } catch {
    return { email: '', prenom: '', nom: '' };
  }
};

// Bandeau de confiance défilant (section "Conçu pour la sécurité...") — la
// clé pointe vers landing.trust.<key>_title / _desc dans les fichiers de
// traduction (le composant n'a pas de hook useTranslation ici, il n'est
// jamais rendu directement).
const TRUST_PILLS: { icon: LucideIcon; key: string }[] = [
  { icon: Globe, key: 'xaf' },
  { icon: Users, key: 'mobile_money' },
  { icon: Database, key: 'zero_gap' },
  { icon: Lock, key: 'encrypted' },
  { icon: Shield, key: 'two_fa' },
  { icon: Check, key: 'immutable_history' },
  { icon: TrendingUp, key: 'realtime_wealth' },
];

// Bouton de bascule de thème
const ThemeToggle = ({ theme, toggleTheme }: { theme: string; toggleTheme: () => void }) => {
  const { t } = useTranslation();
  return (
    <button
      onClick={toggleTheme}
      aria-label={theme === 'light' ? t('common.enable_dark_mode') : t('common.enable_light_mode')}
      className="p-2 rounded-xl bg-muted hover:bg-accent text-foreground border border-border transition-colors duration-150"
      title={t('common.toggle_theme')}
    >
      {theme === 'light' ? <Moon className="h-5 w-5 text-muted-foreground" /> : <Sun className="h-5 w-5 text-secondary" />}
    </button>
  );
};

// En-tête partagé par la landing page et la page À propos
const SiteHeader = () => {
  const { t } = useTranslation();
  const { theme, toggleTheme } = useDarkMode();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <header className="sticky top-0 z-50 bg-background/80 backdrop-blur-md border-b border-border transition-colors duration-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Logo & Brand */}
        <Link to="/" className="flex items-center gap-3">
          <img src="/logo-mynkap.svg" alt="MyNkap Logo" className="h-14 w-20 rounded-xl object-contain bg-white p-1 shadow-xs border border-border" />
          <span className="text-2xl font-semibold tracking-tight text-primary">
            MyNkap
          </span>
        </Link>

        {/* Desktop Nav Links */}
        <nav className="hidden lg:flex items-center gap-8">
          <a href="/#ia" className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">{t('nav.ai')}</a>
          <a href="/#features" className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">{t('nav.features')}</a>
          <a href="/#budgets" className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">{t('nav.budgets')}</a>
          <a href="/#pricing" className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">{t('nav.pricing')}</a>
          <Link to="/guides" className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">{t('nav.guides')}</Link>
          <Link to="/a-propos" className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">{t('nav.about')}</Link>
          <Link to="/contact" className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">{t('nav.contact')}</Link>
        </nav>

        {/* CTA & Theme toggle */}
        <div className="hidden lg:flex items-center gap-4">
          <LanguageSwitcher />
          <ThemeToggle theme={theme} toggleTheme={toggleTheme} />
          <Link to="/login" className="text-sm font-semibold hover:text-primary transition-colors">
            {t('nav.login')}
          </Link>
          <Link
            to="/register"
            className="bg-primary hover:bg-primary/95 text-primary-foreground text-sm font-semibold py-2.5 px-5 rounded-xl transition shadow-xs"
          >
            {t('nav.register')}
          </Link>
        </div>

        {/* Mobile Menu Toggle */}
        <div className="flex items-center gap-4 lg:hidden">
          <LanguageSwitcher />
          <ThemeToggle theme={theme} toggleTheme={toggleTheme} />
          <button
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            aria-label={mobileMenuOpen ? t('common.close_menu') : t('common.open_menu')}
            aria-expanded={mobileMenuOpen}
            className="p-2 text-muted-foreground hover:text-foreground"
          >
            {mobileMenuOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
          </button>
        </div>
      </div>

      {/* Mobile Navigation Drawer */}
      {mobileMenuOpen && (
        <div className="lg:hidden border-t border-border bg-background px-4 pt-4 pb-6 space-y-3 transition-colors duration-200">
          <a href="/#ia" onClick={() => setMobileMenuOpen(false)} className="block py-2 text-base font-medium text-muted-foreground hover:text-foreground">{t('nav.ai')}</a>
          <a href="/#features" onClick={() => setMobileMenuOpen(false)} className="block py-2 text-base font-medium text-muted-foreground hover:text-foreground">{t('nav.features')}</a>
          <a href="/#budgets" onClick={() => setMobileMenuOpen(false)} className="block py-2 text-base font-medium text-muted-foreground hover:text-foreground">{t('nav.budgets')}</a>
          <a href="/#pricing" onClick={() => setMobileMenuOpen(false)} className="block py-2 text-base font-medium text-muted-foreground hover:text-foreground">{t('nav.pricing')}</a>
          <Link to="/guides" onClick={() => setMobileMenuOpen(false)} className="block py-2 text-base font-medium text-muted-foreground hover:text-foreground">{t('nav.guides')}</Link>
          <Link to="/a-propos" onClick={() => setMobileMenuOpen(false)} className="block py-2 text-base font-medium text-muted-foreground hover:text-foreground">{t('nav.about')}</Link>
          <Link to="/contact" onClick={() => setMobileMenuOpen(false)} className="block py-2 text-base font-medium text-muted-foreground hover:text-foreground">{t('nav.contact')}</Link>
          <div className="pt-4 border-t border-border flex flex-col gap-3">
            <Link to="/login" className="text-center py-2.5 font-semibold text-sm hover:text-primary transition-colors">
              {t('nav.login')}
            </Link>
            <Link to="/register" className="text-center bg-primary hover:bg-primary/95 text-primary-foreground text-sm font-semibold py-2.5 rounded-xl shadow-xs">
              {t('nav.register')}
            </Link>
          </div>
        </div>
      )}
    </header>
  );
};

// Numéros de contact WhatsApp (Cameroun, +237) — le premier reste celui
// utilisé pour les liens fonctionnels (bouton "Nous contacter", formulaire
// de contact) ; le second n'est affiché que comme contact supplémentaire
// dans le pied de page.
const WHATSAPP_NUMERO = '237677246900';
const WHATSAPP_LIEN = `https://wa.me/${WHATSAPP_NUMERO}`;
const WHATSAPP_NUMERO_2 = '237641212750';
const WHATSAPP_LIEN_2 = `https://wa.me/${WHATSAPP_NUMERO_2}`;

// Pied de page partagé par la landing page et la page À propos
const SiteFooter = () => {
  const { t } = useTranslation();
  return (
  <footer className="bg-background text-muted-foreground transition-colors duration-200 border-t border-border pt-16 pb-12">
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">

      <div className="grid grid-cols-1 md:grid-cols-12 gap-8 pb-12 border-b border-border">

        {/* Colonne 1: Marque & Description */}
        <div className="md:col-span-4 space-y-4">
          <div className="flex items-center gap-3">
            <img src="/logo-mynkap.svg" alt="MyNkap" className="h-12 w-[70px] rounded-xl object-contain bg-white p-1 border border-border shadow-xs" />
            <span className="text-xl font-semibold text-foreground">MyNkap</span>
          </div>
          <p className="text-xs text-muted-foreground leading-relaxed max-w-sm">
            {t('footer.description')}
          </p>

          {/* Réseaux sociaux — seul WhatsApp redirige réellement (canal de
              contact actif) ; les autres icônes sont volontairement
              statiques (pas de href, pas de survol) tant qu'aucun profil
              MyNkap réel n'existe derrière : mieux vaut aucune interaction
              qu'un lien mort ou "#". */}
          <div className="flex gap-4 pt-2 text-muted-foreground">
            <a href={WHATSAPP_LIEN} target="_blank" rel="noopener noreferrer" className="hover:text-primary transition-colors" title="WhatsApp">
              <svg className="h-5 w-5 fill-current" viewBox="0 0 24 24">
                <path d="M12.04 2C6.58 2 2.13 6.45 2.13 11.91c0 1.79.47 3.45 1.29 4.9L2 22l5.31-1.4c1.4.76 3.02 1.19 4.73 1.19h.01c5.46 0 9.9-4.45 9.9-9.9 0-2.65-1.03-5.14-2.9-7.01A9.816 9.816 0 0 0 12.04 2zm0 1.67c2.2 0 4.27.86 5.83 2.42a8.19 8.19 0 0 1 2.41 5.82c0 4.54-3.7 8.23-8.24 8.23-1.48 0-2.93-.39-4.19-1.15l-.3-.18-3.15.83.84-3.07-.2-.32a8.18 8.18 0 0 1-1.25-4.36c0-4.54 3.7-8.22 8.25-8.22zm-4.65 4.66c-.15 0-.4.06-.6.29-.21.24-.8.78-.8 1.9s.82 2.2.93 2.36c.11.15 1.62 2.55 3.98 3.47 1.97.77 2.37.62 2.8.58.43-.04 1.38-.56 1.58-1.11.19-.55.19-1.02.13-1.11-.05-.1-.2-.16-.42-.27-.22-.11-1.31-.65-1.51-.72-.2-.07-.35-.11-.5.11-.15.22-.57.72-.7.87-.13.15-.26.16-.48.05-.22-.11-.94-.35-1.79-1.11-.66-.59-1.11-1.32-1.24-1.54-.13-.22-.01-.34.1-.45.1-.1.22-.26.33-.39.11-.13.15-.22.22-.37.07-.15.04-.28-.02-.39-.06-.11-.5-1.21-.7-1.66-.18-.44-.37-.38-.5-.39-.13-.01-.28-.01-.43-.01z" />
              </svg>
            </a>
            <span title="Facebook" aria-hidden="true">
              <svg className="h-5 w-5 fill-current" viewBox="0 0 24 24">
                <path d="M22 12.06C22 6.5 17.52 2 12 2S2 6.5 2 12.06c0 5.02 3.66 9.18 8.44 9.94v-7.03H7.9v-2.91h2.54V9.85c0-2.5 1.49-3.89 3.77-3.89 1.09 0 2.24.2 2.24.2v2.46h-1.26c-1.24 0-1.63.77-1.63 1.56v1.88h2.78l-.44 2.91h-2.34V22c4.78-.76 8.44-4.92 8.44-9.94z" />
              </svg>
            </span>
            <span title="GitHub" aria-hidden="true">
              <svg className="h-5 w-5 fill-current" viewBox="0 0 24 24">
                <path d="M12 2A10 10 0 0 0 2 12c0 4.42 2.87 8.17 6.84 9.5.5.08.66-.23.66-.5v-1.69c-2.77.6-3.36-1.34-3.36-1.34-.46-1.16-1.11-1.47-1.11-1.47-.9-.62.07-.6.07-.6 1 .07 1.53 1.03 1.53 1.03.9 1.52 2.34 1.07 2.91.83.09-.65.35-1.09.63-1.34-2.22-.25-4.55-1.11-4.55-4.92 0-1.11.38-2 1.03-2.71-.1-.25-.45-1.29.1-2.64 0 0 .84-.27 2.75 1.02.79-.22 1.65-.33 2.5-.33.85 0 1.71.11 2.5.33 1.91-1.29 2.75-1.02 2.75-1.02.55 1.35.2 2.39.1 2.64.65.71 1.03 1.6 1.03 2.71 0 3.82-2.34 4.66-4.57 4.91.36.31.69.92.69 1.85V21c0 .27.16.59.67.5C19.14 20.16 22 16.42 22 12A10 10 0 0 0 12 2z" />
              </svg>
            </span>
            <span title="LinkedIn" aria-hidden="true">
              <svg className="h-5 w-5 fill-current" viewBox="0 0 24 24">
                <path d="M19 0h-14c-2.761 0-5 2.239-5 5v14c0 2.761 2.239 5 5 5h14c2.762 0 5-2.239 5-5v-14c0-2.761-2.238-5-5-5zm-11 19h-3v-11h3v11zm-1.5-12.268c-.966 0-1.75-.79-1.75-1.764s.784-1.764 1.75-1.764 1.75.79 1.75 1.764-.783 1.764-1.75 1.764zm13.5 12.268h-3v-5.604c0-3.368-4-3.113-4 0v5.604h-3v-11h3v1.765c1.396-2.586 7-2.777 7 2.476v6.759z" />
              </svg>
            </span>
          </div>
        </div>

        {/* Colonne 2: Produit */}
        <div className="md:col-span-2 space-y-4">
          <h4 className="text-sm font-semibold text-foreground">{t('footer.product_title')}</h4>
          <ul className="space-y-2 text-xs">
            <li><a href="/#features" className="hover:text-foreground transition-colors">{t('nav.features')}</a></li>
            <li><a href="/#ia" className="hover:text-foreground transition-colors">{t('nav.ai')}</a></li>
            <li><a href="/#pricing" className="hover:text-foreground transition-colors">{t('nav.pricing')}</a></li>
            <li><a href="#" className="hover:text-foreground transition-colors">{t('footer.updates')}</a></li>
          </ul>
        </div>

        {/* Colonne 3: Ressources */}
        <div className="md:col-span-2 space-y-4">
          <h4 className="text-sm font-semibold text-foreground">{t('footer.resources_title')}</h4>
          <ul className="space-y-2 text-xs">
            <li><Link to="/a-propos" className="hover:text-foreground transition-colors">{t('nav.about')}</Link></li>
            <li><Link to="/contact" className="hover:text-foreground transition-colors">{t('nav.contact')}</Link></li>
            <li><a href="/#about" className="hover:text-foreground transition-colors">{t('footer.accounting_principles')}</a></li>
            <li><Link to="/guides" className="hover:text-foreground transition-colors">{t('nav.guides')}</Link></li>
          </ul>
        </div>

        {/* Colonne 4: Support & Localisation */}
        <div className="md:col-span-4 space-y-4">
          <h4 className="text-sm font-semibold text-foreground">{t('footer.support_title')}</h4>
          <ul className="space-y-2.5 text-xs">
            <li className="flex items-center gap-2">
              <Mail className="h-4 w-4 text-primary" />
              <a href="mailto:legrandmohamed67@gmail.com" className="hover:text-foreground transition-colors">legrandmohamed67@gmail.com</a>
            </li>
            <li className="flex items-center gap-2">
              <svg className="h-4 w-4 text-forest-500 shrink-0" viewBox="0 0 24 24" fill="currentColor">
                <path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.872.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347M12.05 21.785h-.004a9.87 9.87 0 0 1-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 0 1-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 0 1 2.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884M20.52 3.449C18.24 1.245 15.24 0 12.05 0 5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.304-1.654a11.888 11.888 0 0 0 5.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 0 0-3.463-8.452" />
              </svg>
              <a
                href={WHATSAPP_LIEN}
                target="_blank"
                rel="noopener noreferrer"
                className="hover:text-foreground transition-colors"
              >
                +237 677 246 900 (WhatsApp)
              </a>
            </li>
            <li className="flex items-center gap-2">
              <svg className="h-4 w-4 text-forest-500 shrink-0" viewBox="0 0 24 24" fill="currentColor">
                <path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.872.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347M12.05 21.785h-.004a9.87 9.87 0 0 1-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 0 1-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 0 1 2.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884M20.52 3.449C18.24 1.245 15.24 0 12.05 0 5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.304-1.654a11.888 11.888 0 0 0 5.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 0 0-3.463-8.452" />
              </svg>
              <a
                href={WHATSAPP_LIEN_2}
                target="_blank"
                rel="noopener noreferrer"
                className="hover:text-foreground transition-colors"
              >
                +237 641 212 750 (WhatsApp)
              </a>
            </li>
            <li className="flex items-center gap-2">
              <HelpCircle className="h-4 w-4 text-secondary" />
              <span className="text-muted-foreground">{t('footer.location')}</span>
            </li>
          </ul>
        </div>

      </div>

      {/* Bottom Bar: Copyright et Avertissement */}
      <div className="pt-8 flex flex-col md:flex-row justify-between items-center gap-6">
        <div className="text-left space-y-2 max-w-2xl">
          <p className="text-[11px] text-muted-foreground leading-relaxed">
            <strong>{t('footer.legal_disclaimer_label')}</strong> {t('footer.legal_disclaimer')}
          </p>
          <p className="text-xs">
            {t('footer.copyright', { annee: new Date().getFullYear() })}
          </p>
        </div>

        <div className="flex flex-wrap gap-x-4 gap-y-2 text-xs font-semibold whitespace-nowrap justify-center md:justify-end">
          <Link to="/confidentialite" className="hover:text-foreground transition-colors">{t('footer.privacy')}</Link>
          <Link to="/conditions-utilisation" className="hover:text-foreground transition-colors">{t('footer.terms')}</Link>
          <Link to="/conditions-vente" className="hover:text-foreground transition-colors">{t('footer.terms_of_sale')}</Link>
          <Link to="/mentions-legales" className="hover:text-foreground transition-colors">{t('footer.legal_notice')}</Link>
        </div>
      </div>

    </div>
  </footer>
  );
};

type PhaseDemoIA = 'question' | 'reflexion' | 'reponse' | 'pause';

// Démo animée de l'assistant IA (section "Intelligence Artificielle") : la
// question puis la réponse s'affichent lettre par lettre, en boucle continue,
// pour simuler une vraie conversation en train de s'écrire.
const AiChatDemo = () => {
  const { t } = useTranslation();
  const demoQuestion = t('landing.ia.demo_question');
  const demoReponse = t('landing.ia.demo_answer');
  const [phase, setPhase] = useState<PhaseDemoIA>('question');
  const [question, setQuestion] = useState('');
  const [reponse, setReponse] = useState('');

  useEffect(() => {
    let annule = false;
    let idTimeout: ReturnType<typeof setTimeout>;

    const attendre = (ms: number) =>
      new Promise<void>((resolve) => {
        idTimeout = setTimeout(resolve, ms);
      });

    const ecrireProgressivement = async (texte: string, onChange: (valeur: string) => void, vitesseMs: number) => {
      for (let i = 1; i <= texte.length; i++) {
        if (annule) return;
        onChange(texte.slice(0, i));
        await attendre(vitesseMs);
      }
    };

    const boucle = async () => {
      while (!annule) {
        setQuestion('');
        setReponse('');
        setPhase('question');
        await ecrireProgressivement(demoQuestion, setQuestion, 35);
        if (annule) return;

        await attendre(600);
        if (annule) return;
        setPhase('reflexion');
        await attendre(1100);
        if (annule) return;

        setPhase('reponse');
        await ecrireProgressivement(demoReponse, setReponse, 18);
        if (annule) return;

        setPhase('pause');
        await attendre(4500);
      }
    };

    boucle();
    return () => {
      annule = true;
      clearTimeout(idTimeout);
    };
  }, [demoQuestion, demoReponse]);

  return (
    <div className="w-full max-w-sm bg-card rounded-2xl shadow-xl border border-border p-6 space-y-4 text-left">
      <div className="flex items-center gap-2 border-b border-border pb-3">
        <img src="/ia.jpg" alt={t('landing.ia.demo_title')} className="w-10 h-10 rounded-full object-cover" />
        <div>
          <h4 className="font-semibold text-sm">{t('landing.ia.demo_title')}</h4>
          <span className="text-xs text-green-500 flex items-center gap-1">
            <span className="w-1.5 h-1.5 bg-green-500 rounded-full"></span>
            {t('landing.ia.demo_online')}
          </span>
        </div>
      </div>

      <div className="space-y-3 h-[240px] overflow-y-auto pr-1 text-xs">
        {question && (
          <div className="flex flex-col items-end">
            <div className="bg-secondary text-secondary-foreground p-3 rounded-2xl rounded-tr-none max-w-[85%]">
              "{question}
              {phase === 'question' && <span className="animate-pulse">▌</span>}"
            </div>
            <span className="text-[11px] text-muted-foreground mt-1">{t('landing.ia.demo_you')}</span>
          </div>
        )}

        {phase === 'reflexion' && (
          <div className="flex flex-col items-start">
            <div className="bg-muted p-3 rounded-2xl rounded-tl-none border border-border flex gap-1.5">
              <span className="w-1.5 h-1.5 bg-muted-foreground/60 rounded-full animate-bounce [animation-delay:0ms]" />
              <span className="w-1.5 h-1.5 bg-muted-foreground/60 rounded-full animate-bounce [animation-delay:150ms]" />
              <span className="w-1.5 h-1.5 bg-muted-foreground/60 rounded-full animate-bounce [animation-delay:300ms]" />
            </div>
          </div>
        )}

        {reponse && (
          <div className="flex flex-col items-start">
            <div className="bg-muted p-3 rounded-2xl rounded-tl-none max-w-[85%] border border-border leading-relaxed">
              "{reponse}
              {phase === 'reponse' && <span className="animate-pulse">▌</span>}"
            </div>
            <span className="text-[11px] text-muted-foreground mt-1">{t('landing.ia.demo_assistant')}</span>
          </div>
        )}
      </div>

      <div className="border-t border-border pt-3">
        <div className="flex gap-2 bg-muted p-2 rounded-xl border border-border">
          <input
            disabled
            placeholder={t('landing.ia.demo_placeholder')}
            className="bg-transparent border-none text-xs flex-1 outline-hidden text-muted-foreground"
          />
          <button className="bg-primary text-primary-foreground p-1.5 rounded-lg" aria-label={t('landing.ia.demo_send')}>
            <MessageSquare className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
};

// Avis clients publiés (soumis par de vrais utilisateurs depuis
// l'application, modérés côté admin avant publication — voir
// admin.service.moderer_avis_admin). N'affiche rien tant qu'aucun avis
// n'est publié : jamais d'état vide visible publiquement sur une landing
// page, plutôt que de laisser paraître un contenu manquant.
const AvisPublicsSection = () => {
  const { t, i18n } = useTranslation();
  const [avis, setAvis] = useState<AvisPublic[]>([]);

  useEffect(() => {
    api.request<AvisPublic[]>('/avis/publics').then(setAvis).catch(() => {});
  }, []);

  if (avis.length === 0) return null;

  return (
    <section className="py-20 md:py-28 bg-background transition-colors duration-200 border-t border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-2xl mx-auto text-center space-y-4 mb-12">
          <h2 className="text-3xl sm:text-4xl font-semibold tracking-tight">
            {t('landing.avis.title')}
          </h2>
          <p className="text-base text-muted-foreground leading-relaxed">
            {t('landing.avis.subtitle')}
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {avis.map((a, idx) => (
            <div key={idx} className="bg-card p-6 rounded-2xl border border-border shadow-xs text-left space-y-3">
              <div className="flex items-center gap-0.5">
                {[1, 2, 3, 4, 5].map((n) => (
                  <Star key={n} className={`h-4 w-4 ${n <= a.note ? 'fill-secondary text-secondary' : 'text-muted-foreground/30'}`} />
                ))}
              </div>
              <p className="text-sm text-foreground leading-relaxed">"{a.commentaire}"</p>
              <div className="flex items-center gap-2.5 pt-1">
                <Avatar src={a.avatar} nom={a.auteur} className="h-8 w-8" />
                <p className="text-xs font-semibold text-muted-foreground">{a.auteur}</p>
                <span className="ml-auto text-[11px] text-muted-foreground/70 whitespace-nowrap">
                  {new Date(a.date_creation).toLocaleDateString(i18n.language, { day: 'numeric', month: 'long', year: 'numeric' })}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};

const LandingPage = () => {
  const { t } = useTranslation();
  return (
    <div className="min-h-screen bg-background text-foreground transition-colors duration-200 font-sans selection:bg-primary/20 scroll-smooth">
      <Seo
        title={t('seo.landing_title')}
        description={t('seo.landing_description')}
        keywords={t('seo.landing_keywords')}
        path="/"
      />
      <StructuredData />
      {/* 1. Header (Navigation) */}
      <SiteHeader />

      {/* Accueil : texte seul, centré */}
      <section className="pt-16 pb-20 md:pt-24 md:pb-28">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-semibold tracking-tight leading-[1.1] text-balance">
            {t('landing.hero.title')}
          </h1>
          <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl mx-auto">
            {t('landing.hero.subtitle')}
          </p>
          <div className="flex flex-wrap justify-center items-center gap-3 pt-2">
            <Link
              to="/register"
              className="bg-primary hover:bg-primary/90 text-primary-foreground font-medium py-3 px-6 rounded-xl transition-colors"
            >
              {t('landing.hero.cta_primary')}
            </Link>
            <a
              href="#ia"
              className="bg-card hover:bg-muted text-foreground border border-border font-medium py-3 px-6 rounded-xl transition-colors"
            >
              {t('landing.hero.cta_secondary')}
            </a>
          </div>
        </div>
      </section>

      {/* Bandeau qui défile : XAF, Mobile Money et les garanties de MyNkap */}
      <section className="py-10 bg-muted border-y border-border overflow-hidden">
        <p className="text-center text-sm text-muted-foreground mb-6 px-4">{t('landing.trust.tagline')}</p>
        <div className="relative w-full marquee-fade">
          <div className="flex w-max animate-marquee">
            {[...TRUST_PILLS, ...TRUST_PILLS].map((pill, idx) => (
              <div key={idx} className="flex items-center gap-3 pr-10 shrink-0" aria-hidden={idx >= TRUST_PILLS.length}>
                <pill.icon className="h-5 w-5 text-primary shrink-0" />
                <div className="text-left leading-tight">
                  <span className="block text-sm font-semibold text-foreground whitespace-nowrap">{t(`landing.trust.${pill.key}_title`)}</span>
                  <span className="block text-xs text-muted-foreground whitespace-nowrap">{t(`landing.trust.${pill.key}_desc`)}</span>
                </div>
                <span className="text-border pl-7 select-none">•</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 4. Feature Section 1: AI Assistant */}
      <section id="ia" className="py-20 md:py-28 bg-background transition-colors duration-200 scroll-mt-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">

            {/* Left Column (Interactive AI Conversation Box) */}
            <div className="lg:col-span-5 flex justify-center order-last lg:order-first">
              <AiChatDemo />
            </div>

            {/* Right Column (Content) */}
            <div className="lg:col-span-7 space-y-6 text-left">
              <h2 className="text-3xl sm:text-4xl font-semibold tracking-tight">
                {t('landing.ia.title_part1')} {t('landing.ia.title_highlight')}
              </h2>
              <p className="text-base text-muted-foreground leading-relaxed">
                {t('landing.ia.description')}
              </p>

              <ul className="space-y-3.5">
                {[
                  t('landing.ia.point1'),
                  t('landing.ia.point2'),
                  t('landing.ia.point3'),
                  t('landing.ia.point4'),
                ].map((item, idx) => (
                  <li key={idx} className="flex items-start gap-3 text-sm">
                    <span className="mt-2 h-1.5 w-1.5 rounded-sm bg-primary shrink-0" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>

          </div>
        </div>
      </section>

      {/* 5. Feature Section 2: Cards and Accounts */}
      <section id="features" className="py-20 md:py-28 bg-muted transition-colors duration-200 border-t border-border scroll-mt-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col items-center justify-center text-center max-w-3xl mx-auto space-y-6">
            <h2 className="text-3xl sm:text-4xl font-semibold tracking-tight">
              {t('landing.features.title_part1')} {t('landing.features.title_highlight')} {t('landing.features.title_part2')}
            </h2>
            <p className="text-base text-muted-foreground leading-relaxed">
              {t('landing.features.description')}
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 pt-4 w-full text-left">
              <div className="p-5 bg-card rounded-2xl border border-border shadow-xs">
                <div className="text-primary font-semibold text-lg mb-2">{t('landing.features.mobile_money_title')}</div>
                <p className="text-xs text-muted-foreground">{t('landing.features.mobile_money_desc')}</p>
              </div>
              <div className="p-5 bg-card rounded-2xl border border-border shadow-xs">
                <div className="text-secondary font-semibold text-lg mb-2">{t('landing.features.savings_title')}</div>
                <p className="text-xs text-muted-foreground">{t('landing.features.savings_desc')}</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 5ter. Web et mobile : l'application Android ajoute les opérations depuis les SMS. */}
      <section id="mobile" className="py-20 md:py-28 bg-background transition-colors duration-200 border-t border-border scroll-mt-16">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
          <div className="text-center max-w-3xl mx-auto space-y-4">
            <h2 className="text-3xl sm:text-4xl font-semibold tracking-tight">{t('landing.plateformes.title')}</h2>
            <p className="text-base text-muted-foreground leading-relaxed">{t('landing.plateformes.description')}</p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
            <div className="p-6 bg-card rounded-2xl border border-border shadow-xs space-y-2">
              <div className="flex items-center gap-2 text-primary font-semibold text-lg">
                <Globe className="w-5 h-5" />
                {t('landing.plateformes.web_title')}
              </div>
              <p className="text-sm text-muted-foreground">{t('landing.plateformes.web_desc')}</p>
            </div>
            <div className="p-6 bg-card rounded-2xl border border-primary/40 shadow-xs space-y-2">
              <div className="flex items-center gap-2 text-primary font-semibold text-lg">
                <Smartphone className="w-5 h-5" />
                {t('landing.plateformes.mobile_title')}
              </div>
              <p className="text-sm text-muted-foreground">{t('landing.plateformes.mobile_desc')}</p>
            </div>
          </div>

          <div className="rounded-2xl border border-border bg-muted p-6 md:p-8 space-y-5">
            <h3 className="text-xl font-semibold">{t('landing.plateformes.how_title')}</h3>
            <ol className="space-y-3">
              {['step1', 'step2', 'step3', 'step4'].map((cle, idx) => (
                <li key={cle} className="flex items-start gap-3 text-sm">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground">
                    {idx + 1}
                  </span>
                  <span className="pt-0.5">{t(`landing.plateformes.${cle}`)}</span>
                </li>
              ))}
            </ol>
            <p className="text-sm">{t('landing.plateformes.sources')}</p>
            <p className="flex items-start gap-2 text-xs text-muted-foreground">
              <Lock className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{t('landing.plateformes.privacy')}</span>
            </p>
            <Link to="/guide/ajout-automatique-depenses-sms" className="inline-block text-sm font-medium text-primary hover:underline">
              {t('landing.plateformes.guide_link')}
            </Link>
          </div>
        </div>
      </section>

      {/* 5bis. Feature Section: Budgets & objectifs d'épargne */}
      <section id="budgets" className="py-20 md:py-28 bg-background transition-colors duration-200 border-t border-border scroll-mt-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">

            {/* Left Column (Content) */}
            <div className="lg:col-span-7 space-y-6 text-left order-last lg:order-first">
              <h2 className="text-3xl sm:text-4xl font-semibold tracking-tight">
                {t('landing.budgets.title_part1')} {t('landing.budgets.title_highlight')} {t('landing.budgets.title_part2')}
              </h2>
              <p className="text-base text-muted-foreground leading-relaxed">
                {t('landing.budgets.description')}
              </p>

              <ul className="space-y-3.5">
                {[
                  t('landing.budgets.point1'),
                  t('landing.budgets.point2'),
                  t('landing.budgets.point3'),
                  t('landing.budgets.point4'),
                ].map((item, idx) => (
                  <li key={idx} className="flex items-start gap-3 text-sm">
                    <span className="mt-2 h-1.5 w-1.5 rounded-sm bg-secondary shrink-0" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>

            {/* Right Column (Visuel statique des budgets) */}
            <div className="lg:col-span-5 flex justify-center">
              <div className="w-full max-w-sm bg-card rounded-2xl border border-border shadow-xl p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Wallet className="h-5 w-5 text-secondary" />
                    <span className="font-semibold text-sm">{t('landing.budgets.card_name')}</span>
                  </div>
                  <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-primary/10 text-primary">{t('landing.budgets.card_badge')}</span>
                </div>
                <div className="space-y-3">
                  {[
                    { cle: 'food', pct: 62, couleur: 'bg-forest-500' },
                    { cle: 'transport', pct: 88, couleur: 'bg-secondary' },
                    { cle: 'leisure', pct: 100, couleur: 'bg-destructive' },
                  ].map((b) => (
                    <div key={b.cle} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-foreground">{t(`landing.budgets.cat_${b.cle}`)}</span>
                        <span className="text-muted-foreground">{b.pct} %</span>
                      </div>
                      <div className="h-2 rounded-full bg-muted overflow-hidden">
                        <div className={`h-full rounded-full ${b.couleur}`} style={{ width: `${b.pct}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
                <div className="p-3 rounded-xl bg-secondary/5 border border-secondary/20 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <TrendingUp className="h-4 w-4 text-secondary" />
                    <span className="text-xs font-semibold">{t('landing.budgets.card_goal')}</span>
                  </div>
                  <span className="text-xs font-semibold text-secondary">65 %</span>
                </div>
              </div>
            </div>

          </div>
        </div>
      </section>

      {/* 6. Feature Section 3: Accounting Rigor (About Section) */}
      <section id="about" className="py-20 md:py-28 bg-background transition-colors duration-200 scroll-mt-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-12">
          <div className="max-w-2xl mx-auto space-y-4">
            <h2 className="text-3xl sm:text-4xl font-semibold tracking-tight">
              {t('landing.rigor.title')}
            </h2>
            <p className="text-base text-muted-foreground leading-relaxed">
              {t('landing.rigor.subtitle')}
            </p>
          </div>

          <dl className="grid grid-cols-1 md:grid-cols-3 gap-8 md:gap-12 text-left border-t border-border pt-10">
            {(['immutability', 'networth', 'atomic'] as const).map((cle) => (
              <div key={cle} className="space-y-2">
                <dt className="text-lg font-semibold">{t(`landing.rigor.${cle}_title`)}</dt>
                <dd className="text-sm text-muted-foreground leading-relaxed">{t(`landing.rigor.${cle}_desc`)}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      {/* 6bis. Avis clients (rien ne s'affiche tant qu'aucun avis n'est publié) */}
      <AvisPublicsSection />

      {/* 7. Pricing Section */}
      <section id="pricing" className="py-20 md:py-28 bg-muted transition-colors duration-200 border-t border-border scroll-mt-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-12">
          <div className="max-w-2xl mx-auto space-y-4">
            <h2 className="text-3xl sm:text-4xl font-semibold tracking-tight">
              {t('landing.pricing.title')}
            </h2>
            <p className="text-base text-muted-foreground leading-relaxed">
              {t('landing.pricing.subtitle')}
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8 items-stretch">
            {/* Plan Gratuit */}
            <div className="bg-card p-8 rounded-2xl border border-border shadow-xs flex flex-col justify-between text-left relative">
              <div className="space-y-4">
                <h3 className="text-xl font-semibold">{t('landing.pricing.free.name')}</h3>
                <div className="text-3xl font-semibold text-primary">{t('landing.pricing.free.price')}</div>
                <p className="text-xs text-muted-foreground">{t('landing.pricing.free.desc')}</p>
                <hr className="border-border" />
                <ul className="space-y-3 text-xs">
                  <li className="flex items-center gap-2"><Check className="w-4 h-4 text-primary" /> {t('landing.pricing.free.feature1')}</li>
                  <li className="flex items-center gap-2"><Check className="w-4 h-4 text-primary" /> {t('landing.pricing.free.feature2')}</li>
                  <li className="flex items-center gap-2"><Check className="w-4 h-4 text-primary" /> {t('landing.pricing.free.feature3')}</li>
                  <li className="flex items-center gap-2"><Check className="w-4 h-4 text-primary" /> {t('landing.pricing.free.feature4')}</li>
                  <li className="flex items-center gap-2 text-muted-foreground/60"><Check className="w-4 h-4 text-muted-foreground/40" /> {t('landing.pricing.free.feature5')}</li>
                  <li className="flex items-center gap-2 text-muted-foreground/60"><Check className="w-4 h-4 text-muted-foreground/40" /> {t('landing.pricing.free.feature6')}</li>
                </ul>
              </div>
              <Link to="/register" className="mt-8 block text-center bg-muted hover:bg-accent border border-border text-foreground font-semibold py-2.5 rounded-xl transition text-xs">
                {t('landing.pricing.free.cta')}
              </Link>
            </div>

            {/* Plan Essentiel */}
            <div className="bg-card p-8 rounded-2xl border border-border shadow-xs flex flex-col justify-between text-left relative">
              <div className="space-y-4">
                <h3 className="text-xl font-semibold">{t('landing.pricing.essential.name')}</h3>
                <div className="text-3xl font-semibold text-primary">{t('landing.pricing.essential.price')} <span className="text-xs font-normal text-muted-foreground">{t('landing.pricing.essential.price_suffix')}</span></div>
                <p className="text-xs text-muted-foreground">{t('landing.pricing.essential.desc')}</p>
                <hr className="border-border" />
                <ul className="space-y-3 text-xs">
                  <li className="flex items-center gap-2"><Check className="w-4 h-4 text-primary" /> {t('landing.pricing.essential.feature1')}</li>
                  <li className="flex items-center gap-2"><Check className="w-4 h-4 text-primary" /> {t('landing.pricing.essential.feature2')}</li>
                  <li className="flex items-center gap-2"><Check className="w-4 h-4 text-primary" /> {t('landing.pricing.essential.feature3')}</li>
                  <li className="flex items-center gap-2"><Check className="w-4 h-4 text-primary" /> {t('landing.pricing.essential.feature4')}</li>
                </ul>
              </div>
              <Link to="/register" className="mt-8 block text-center bg-muted hover:bg-accent border border-border text-foreground font-semibold py-2.5 rounded-xl transition text-xs">
                {t('landing.pricing.essential.cta')}
              </Link>
            </div>

            {/* Plan Premium */}
            <div className="bg-card p-8 rounded-2xl border-2 border-primary shadow-md flex flex-col justify-between text-left relative transform md:-translate-y-2">
              <div className="absolute -top-4 left-1/2 -translate-x-1/2 bg-primary text-primary-foreground text-[11px] font-semibold px-3.5 py-1 rounded-full">
                {t('landing.pricing.recommended')}
              </div>
              <div className="space-y-4">
                <h3 className="text-xl font-semibold">{t('landing.pricing.premium.name')}</h3>
                <div className="text-3xl font-semibold text-primary">{t('landing.pricing.premium.price')} <span className="text-xs font-normal text-muted-foreground">{t('landing.pricing.premium.price_suffix')}</span></div>
                <p className="text-xs text-muted-foreground">{t('landing.pricing.premium.desc')}</p>
                <hr className="border-border" />
                <ul className="space-y-3 text-xs">
                  <li className="flex items-center gap-2"><Check className="w-4 h-4 text-primary" /> {t('landing.pricing.premium.feature1')}</li>
                  <li className="flex items-center gap-2"><Check className="w-4 h-4 text-primary" /> {t('landing.pricing.premium.feature2')}</li>
                  <li className="flex items-center gap-2"><Check className="w-4 h-4 text-primary" /> {t('landing.pricing.premium.feature3')}</li>
                  <li className="flex items-center gap-2"><Check className="w-4 h-4 text-primary" /> {t('landing.pricing.premium.feature4')}</li>
                </ul>
              </div>
              <Link to="/register" className="mt-8 block text-center bg-primary hover:bg-primary/95 text-primary-foreground font-semibold py-2.5 rounded-xl transition text-xs shadow-xs">
                {t('landing.pricing.premium.cta')}
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* 8. CTA de rappel — le seul autre appel à l'action fort est tout en
          haut dans le hero ; celui-ci capte les visiteurs qui ont lu
          jusqu'aux tarifs sans être remontés cliquer. */}
      <section className="py-16 md:py-20">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="bg-primary rounded-2xl px-6 py-12 md:py-16 text-center space-y-6">
            <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-primary-foreground">
              {t('landing.final_cta.title')}
            </h2>
            <p className="text-sm md:text-base text-primary-foreground/80 max-w-xl mx-auto">
              {t('landing.final_cta.subtitle')}
            </p>
            <Link
              to="/register"
              className="inline-block bg-primary-foreground text-primary font-semibold py-3.5 px-8 rounded-xl transition shadow-md hover:opacity-90"
            >
              {t('landing.final_cta.button')}
            </Link>
          </div>
        </div>
      </section>

      {/* 9. Guides : liens internes vers les articles (référencement). */}
      <section className="py-16 md:py-20 border-t border-border">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
          <div className="space-y-2">
            <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight">{t('guides.home_title')}</h2>
            <p className="text-sm text-muted-foreground max-w-2xl">{t('guides.home_subtitle')}</p>
          </div>
          <ul className="grid gap-x-8 gap-y-3 sm:grid-cols-2">
            {GUIDES.map((guide) => (
              <li key={guide.slug}>
                <Link to={`/guide/${guide.slug}`} className="text-sm font-medium text-primary hover:underline">
                  {guide.titre}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* 10. Footer */}
      <SiteFooter />
    </div>
  );
};

const AboutPage = () => {
  const { t } = useTranslation();
  return (
    <div className="min-h-screen bg-background text-foreground transition-colors duration-200 font-sans selection:bg-primary/20 scroll-smooth">
      <Seo title={t('seo.about_title')} description={t('seo.about_description')} path="/a-propos" />
      <SiteHeader />

      {/* Hero */}
      <section className="relative pt-16 pb-16 md:pt-20 md:pb-20 overflow-hidden">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
          <div className="inline-flex items-center px-3 py-1.5 rounded-full bg-primary/10 border border-primary/20 text-primary text-xs font-semibold">
            <span>{t('about_page.badge')}</span>
          </div>
          <h1 className="text-4xl sm:text-5xl font-semibold tracking-tight leading-tight">
            {t('about_page.title_part1')} {t('about_page.title_highlight')}
          </h1>
          <p className="text-lg text-muted-foreground leading-relaxed max-w-2xl mx-auto">
            {t('about_page.subtitle')}
          </p>
        </div>
      </section>

      {/* Le fondateur */}
      <section className="py-16 md:py-20 border-t border-border">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 grid grid-cols-1 md:grid-cols-12 gap-10 md:gap-14 items-center">
          <div className="md:col-span-5 flex justify-center">
            <figure className="w-full max-w-xs space-y-3">
              <div className="aspect-3/4 overflow-hidden rounded-2xl border border-border shadow-xl bg-muted">
                <img
                  src="/fondateur.jpg"
                  alt={t('about_page.founder_photo_alt')}
                  loading="lazy"
                  className="h-full w-full object-cover object-top"
                />
              </div>
              <figcaption className="text-center leading-tight">
                <span className="block text-base font-semibold">{t('about_page.founder_name')}</span>
                <span className="block text-xs font-semibold text-primary mt-1">{t('about_page.founder_role')}</span>
              </figcaption>
            </figure>
          </div>
          <div className="md:col-span-7 space-y-5 text-left">
            <div className="inline-flex items-center px-3 py-1.5 rounded-full bg-primary/10 border border-primary/20 text-primary text-xs font-semibold">
              <span>{t('about_page.founder_badge')}</span>
            </div>
            <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight">{t('about_page.founder_title')}</h2>
            <p className="text-base text-muted-foreground leading-relaxed">{t('about_page.founder_p1')}</p>
            <p className="text-base text-muted-foreground leading-relaxed">{t('about_page.founder_p2')}</p>
            <p className="text-base text-muted-foreground leading-relaxed">{t('about_page.founder_p3')}</p>
            <ul className="space-y-3 pt-1">
              {[1, 2, 3].map((n) => (
                <li key={n} className="flex items-start gap-3 text-sm">
                  <span className="mt-2 h-1.5 w-1.5 rounded-sm bg-primary shrink-0" />
                  <span>
                    <strong className="text-foreground">{t(`about_page.founder_step${n}_title`)}</strong>
                    <span className="text-muted-foreground"> : {t(`about_page.founder_step${n}_desc`)}</span>
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* Notre objectif */}
      <section className="py-16 md:py-20 bg-muted border-t border-border">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 grid grid-cols-1 md:grid-cols-2 gap-12 items-center">
          <div className="space-y-4">
            <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight">{t('about_page.goal_title')}</h2>
            <p className="text-base text-muted-foreground leading-relaxed">
              {t('about_page.goal_p1')}
            </p>
            <p className="text-base text-muted-foreground leading-relaxed">
              {t('about_page.goal_p2')}
            </p>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div className="bg-card p-5 rounded-2xl border border-border shadow-xs space-y-1.5">
              <Wallet className="h-6 w-6 text-primary" />
              <h3 className="text-sm font-semibold">{t('about_page.card1_title')}</h3>
              <p className="text-xs text-muted-foreground">{t('about_page.card1_desc')}</p>
            </div>
            <div className="bg-card p-5 rounded-2xl border border-border shadow-xs space-y-1.5">
              <TrendingUp className="h-6 w-6 text-secondary" />
              <h3 className="text-sm font-semibold">{t('about_page.card2_title')}</h3>
              <p className="text-xs text-muted-foreground">{t('about_page.card2_desc')}</p>
            </div>
            <div className="bg-card p-5 rounded-2xl border border-border shadow-xs space-y-1.5">
              <img src="/ia.jpg" alt="" className="h-8 w-8 rounded-full object-cover" />
              <h3 className="text-sm font-semibold">{t('about_page.card3_title')}</h3>
              <p className="text-xs text-muted-foreground">{t('about_page.card3_desc')}</p>
            </div>
            <div className="bg-card p-5 rounded-2xl border border-border shadow-xs space-y-1.5">
              <Shield className="h-6 w-6 text-secondary" />
              <h3 className="text-sm font-semibold">{t('about_page.card4_title')}</h3>
              <p className="text-xs text-muted-foreground">{t('about_page.card4_desc')}</p>
            </div>
          </div>
        </div>
      </section>

      {/* Pour qui */}
      <section className="py-16 md:py-20 border-t border-border">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
          <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight">{t('about_page.who_title')}</h2>
          <p className="text-base text-muted-foreground leading-relaxed max-w-2xl mx-auto">
            {t('about_page.who_subtitle')}
          </p>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            {[t('about_page.profile1'), t('about_page.profile2'), t('about_page.profile3'), t('about_page.profile4')].map((profil) => (
              <span key={profil} className="px-4 py-2 rounded-full bg-muted border border-border text-sm font-semibold">
                {profil}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* Contact */}
      <section className="py-16 md:py-20 bg-muted border-t border-border">
        <div className="max-w-2xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
          <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight">{t('about_page.question_title')}</h2>
          <p className="text-base text-muted-foreground leading-relaxed">
            {t('about_page.question_subtitle')}
          </p>
          <a
            href={WHATSAPP_LIEN}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-2.5 bg-forest-500 hover:bg-forest-600 text-white font-semibold py-3 px-6 rounded-xl transition shadow-md"
          >
            <svg className="h-5 w-5" viewBox="0 0 24 24" fill="currentColor">
              <path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.872.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347M12.05 21.785h-.004a9.87 9.87 0 0 1-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 0 1-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 0 1 2.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884M20.52 3.449C18.24 1.245 15.24 0 12.05 0 5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.304-1.654a11.888 11.888 0 0 0 5.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 0 0-3.463-8.452" />
            </svg>
            <span>{t('about_page.whatsapp_cta')}</span>
          </a>
        </div>
      </section>

      <SiteFooter />
    </div>
  );
};

const ContactPage = () => {
  const { t } = useTranslation();
  const [nom, setNom] = useState('');
  const [email, setEmail] = useState('');
  const [message, setMessage] = useState('');
  const [estEnvoye, setEstEnvoye] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    // MyNkap n'a pas de service d'envoi d'e-mail pour ce formulaire : le
    // message est transmis directement via WhatsApp (numéro de contact),
    // pré-rempli pour que l'utilisateur n'ait plus qu'à appuyer sur envoyer.
    const texte = `Nouveau message depuis le site MyNkap :\n\nNom : ${nom}\nEmail : ${email}\n\nMessage :\n${message}`;
    window.open(`${WHATSAPP_LIEN}?text=${encodeURIComponent(texte)}`, '_blank', 'noopener,noreferrer');
    setEstEnvoye(true);
  };

  return (
    <div className="min-h-screen bg-background text-foreground transition-colors duration-200 font-sans selection:bg-primary/20 scroll-smooth">
      <Seo title={t('seo.contact_title')} description={t('seo.contact_description')} path="/contact" />
      <SiteHeader />

      <section className="relative pt-16 pb-16 md:pt-20 md:pb-20 overflow-hidden">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-primary/10 border border-primary/20 text-primary text-xs font-semibold">
            <MessageSquare className="h-4 w-4" />
            <span>{t('nav.contact')}</span>
          </div>
          <h1 className="text-4xl sm:text-5xl font-semibold tracking-tight leading-tight">
            {t('contact_page.title_part1')} {t('contact_page.title_highlight')}
          </h1>
          <p className="text-lg text-muted-foreground leading-relaxed max-w-xl mx-auto">
            {t('contact_page.subtitle')}
          </p>
        </div>
      </section>

      <section className="pb-20 md:pb-28">
        <div className="max-w-xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="bg-card p-8 rounded-2xl border border-border shadow-lg">
            {estEnvoye ? (
              <div className="text-center space-y-4 py-6">
                <div className="mx-auto w-14 h-14 rounded-full bg-forest-500/10 text-forest-600 dark:text-forest-400 flex items-center justify-center">
                  <Check className="h-7 w-7" />
                </div>
                <h2 className="text-xl font-semibold">{t('contact_page.opening_title')}</h2>
                <p className="text-sm text-muted-foreground">
                  {t('contact_page.opening_desc')}
                </p>
                <button
                  onClick={() => { setEstEnvoye(false); setNom(''); setEmail(''); setMessage(''); }}
                  className="text-sm font-semibold text-primary hover:underline"
                >
                  {t('contact_page.send_another')}
                </button>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="space-y-4">
                <div className="space-y-1.5">
                  <label htmlFor="contact_nom" className="text-sm font-medium">{t('contact_page.full_name')}</label>
                  <div className="relative">
                    <User className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                    <input
                      id="contact_nom"
                      type="text"
                      required
                      value={nom}
                      onChange={(e) => setNom(e.target.value)}
                      placeholder={t('contact_page.full_name_placeholder')}
                      className="w-full bg-background border border-border rounded-xl pl-10 pr-3.5 py-2.5 text-sm focus:outline-hidden focus:ring-2 focus:ring-primary"
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="contact_email" className="text-sm font-medium">{t('contact_page.email')}</label>
                  <div className="relative">
                    <Mail className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                    <input
                      id="contact_email"
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="vous@exemple.com"
                      className="w-full bg-background border border-border rounded-xl pl-10 pr-3.5 py-2.5 text-sm focus:outline-hidden focus:ring-2 focus:ring-primary"
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="contact_message" className="text-sm font-medium">{t('contact_page.message')}</label>
                  <textarea
                    id="contact_message"
                    required
                    rows={5}
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder={t('contact_page.message_placeholder')}
                    className="w-full bg-background border border-border rounded-xl px-3.5 py-2.5 text-sm resize-none focus:outline-hidden focus:ring-2 focus:ring-primary"
                  />
                </div>

                <button
                  type="submit"
                  className="w-full bg-primary hover:bg-primary/90 text-primary-foreground font-semibold py-3 rounded-xl transition shadow-md flex items-center justify-center gap-2"
                >
                  <svg className="h-4 w-4" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.872.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347M12.05 21.785h-.004a9.87 9.87 0 0 1-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 0 1-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 0 1 2.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884M20.52 3.449C18.24 1.245 15.24 0 12.05 0 5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.304-1.654a11.888 11.888 0 0 0 5.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 0 0-3.463-8.452" />
                  </svg>
                  <span>{t('contact_page.send_via_whatsapp')}</span>
                </button>
              </form>
            )}
          </div>

          <p className="text-center text-xs text-muted-foreground mt-6">
            {t('contact_page.prefer_email')}{' '}
            <a href="mailto:support@mynkap.com" className="font-semibold text-primary hover:underline">support@mynkap.com</a>
          </p>
        </div>
      </section>

      <SiteFooter />
    </div>
  );
};

// --- Guides (référencement) ---
// Articles publics lus depuis content/guides.ts, en français. Le build écrit
// aussi leur texte en HTML statique (voir vite.config.ts).

const ArticleGuide = ({ slug }: { slug: string }) => {
  const { t, i18n } = useTranslation();
  const guide = guideParSlug(slug);
  if (!guide) return <Navigate to="/guides" replace />;
  const liees = guide.liees.map(guideParSlug).filter((g) => g !== undefined);
  return (
    <div className="min-h-screen bg-background text-foreground transition-colors duration-200 font-sans">
      <Seo title={guide.titreSeo} description={guide.description} path={`/guide/${guide.slug}`} />
      <Helmet>
        <script type="application/ld+json">{JSON.stringify(donneesStructureesGuide(guide, SITE_URL))}</script>
      </Helmet>
      <SiteHeader />
      <article className="py-12 md:py-16">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
          <nav className="text-xs text-muted-foreground" aria-label={t('guides.breadcrumb')}>
            <Link to="/" className="hover:text-foreground">MyNkap</Link> / <Link to="/guides" className="hover:text-foreground">{t('nav.guides')}</Link>
          </nav>
          {i18n.language === 'en' && <p className="text-xs text-muted-foreground">{t('guides.french_only')}</p>}
          <header className="space-y-4">
            <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight leading-tight">{guide.titre}</h1>
            <p className="text-base text-muted-foreground leading-relaxed">{guide.intro}</p>
          </header>
          {guide.sections.map((section) => (
            <section key={section.titre} className="space-y-3">
              <h2 className="text-xl font-semibold">{section.titre}</h2>
              {section.paragraphes.map((p) => (
                <p key={p} className="text-[15px] leading-relaxed text-foreground/90">{p}</p>
              ))}
              {section.liste && (
                <ul className="list-disc pl-5 space-y-1.5 text-[15px] leading-relaxed text-foreground/90">
                  {section.liste.map((item) => <li key={item}>{item}</li>)}
                </ul>
              )}
            </section>
          ))}
          <section className="space-y-4 border-t border-border pt-8">
            <h2 className="text-xl font-semibold">{t('guides.faq_title')}</h2>
            {guide.faq.map((q) => (
              <div key={q.question} className="space-y-1">
                <h3 className="text-[15px] font-semibold">{q.question}</h3>
                <p className="text-[15px] leading-relaxed text-muted-foreground">{q.reponse}</p>
              </div>
            ))}
          </section>
          <section className="rounded-2xl border border-border bg-muted px-6 py-6 space-y-3">
            <p className="text-sm font-semibold">{t('guides.cta_title')}</p>
            <p className="text-sm text-muted-foreground">{t('guides.cta_text')}</p>
            <Link to="/register" className="inline-block bg-primary text-primary-foreground text-sm font-semibold py-2.5 px-5 rounded-xl hover:bg-primary/95">
              {t('guides.cta_button')}
            </Link>
          </section>
          {liees.length > 0 && (
            <section className="space-y-3">
              <h2 className="text-lg font-semibold">{t('guides.read_also')}</h2>
              <ul className="space-y-2">
                {liees.map((g) => (
                  <li key={g.slug}>
                    <Link to={`/guide/${g.slug}`} className="text-sm font-medium text-primary hover:underline">{g.titre}</Link>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </article>
      <SiteFooter />
    </div>
  );
};

const GuidePage = () => {
  const { slug = '' } = useParams();
  return <ArticleGuide key={slug} slug={slug} />;
};

const GuidesIndexPage = () => {
  const { t, i18n } = useTranslation();
  return (
    <div className="min-h-screen bg-background text-foreground transition-colors duration-200 font-sans">
      <Seo title={`${TITRE_INDEX_GUIDES} | MyNkap`} description={DESCRIPTION_INDEX_GUIDES} path="/guides" />
      <SiteHeader />
      <section className="py-12 md:py-16">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
          <header className="space-y-3">
            <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight">{TITRE_INDEX_GUIDES}</h1>
            <p className="text-base text-muted-foreground leading-relaxed">{DESCRIPTION_INDEX_GUIDES}</p>
            {i18n.language === 'en' && <p className="text-xs text-muted-foreground">{t('guides.french_only')}</p>}
          </header>
          <ul className="divide-y divide-border border-y border-border">
            {GUIDES.map((guide) => (
              <li key={guide.slug} className="py-5 space-y-1.5">
                <h2 className="text-lg font-semibold">
                  <Link to={`/guide/${guide.slug}`} className="hover:text-primary">{guide.titre}</Link>
                </h2>
                <p className="text-sm text-muted-foreground leading-relaxed">{guide.description}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>
      <SiteFooter />
    </div>
  );
};

// --- Pages légales (confidentialité, CGU, mentions légales, CGV) ---
// Structure commune : Seo + SiteHeader + un article en prose (titre, date de
// mise à jour, sections numérotées lues depuis les fichiers de traduction)
// + SiteFooter, même squelette que AboutPage/ContactPage ci-dessus.

const LegalSection = ({ title, body }: { title: string; body: string }) => (
  <div className="space-y-2">
    <h2 className="text-lg font-semibold text-foreground">{title}</h2>
    <p className="text-sm text-muted-foreground leading-relaxed">{body}</p>
  </div>
);

const LegalPageShell = ({
  seoTitle,
  seoDescription,
  path,
  title,
  intro,
  sections,
}: {
  seoTitle: string;
  seoDescription: string;
  path: string;
  title: string;
  intro: string;
  sections: { title: string; body: string }[];
}) => {
  const { t } = useTranslation();
  return (
    <div className="min-h-screen bg-background text-foreground transition-colors duration-200 font-sans selection:bg-primary/20 scroll-smooth">
      <Seo title={seoTitle} description={seoDescription} path={path} />
      <SiteHeader />

      <section className="py-16 md:py-20">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
          <div className="space-y-2 text-center">
            <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight">{title}</h1>
            <p className="text-xs text-muted-foreground">
              {t('legal_page.updated_label')} {t('legal_page.updated_date')}
            </p>
          </div>

          <div className="p-4 rounded-xl bg-secondary/10 border border-secondary/20 text-xs text-secondary leading-relaxed">
            {t('legal_page.draft_notice')}
          </div>

          <p className="text-sm text-muted-foreground leading-relaxed">{intro}</p>

          <div className="space-y-8">
            {sections.map((section) => (
              <LegalSection key={section.title} title={section.title} body={section.body} />
            ))}
          </div>
        </div>
      </section>

      <SiteFooter />
    </div>
  );
};

const PrivacyPolicyPage = () => {
  const { t } = useTranslation();
  const sections = Array.from({ length: 12 }, (_, i) => i + 1).map((n) => ({
    title: t(`privacy_page.s${n}_title`),
    body: t(`privacy_page.s${n}_body`),
  }));
  return (
    <LegalPageShell
      seoTitle={t('seo.privacy_title')}
      seoDescription={t('seo.privacy_description')}
      path="/confidentialite"
      title={t('privacy_page.title')}
      intro={t('privacy_page.intro')}
      sections={sections}
    />
  );
};

const TermsOfServicePage = () => {
  const { t } = useTranslation();
  const sections = Array.from({ length: 13 }, (_, i) => i + 1).map((n) => ({
    title: t(`terms_page.s${n}_title`),
    body: t(`terms_page.s${n}_body`),
  }));
  return (
    <LegalPageShell
      seoTitle={t('seo.terms_title')}
      seoDescription={t('seo.terms_description')}
      path="/conditions-utilisation"
      title={t('terms_page.title')}
      intro={t('terms_page.intro')}
      sections={sections}
    />
  );
};

const LegalNoticePage = () => {
  const { t } = useTranslation();
  const sections = Array.from({ length: 4 }, (_, i) => i + 1).map((n) => ({
    title: t(`legal_notice_page.s${n}_title`),
    body: t(`legal_notice_page.s${n}_body`),
  }));
  return (
    <LegalPageShell
      seoTitle={t('seo.legal_notice_title')}
      seoDescription={t('seo.legal_notice_description')}
      path="/mentions-legales"
      title={t('legal_notice_page.title')}
      intro={t('legal_notice_page.intro')}
      sections={sections}
    />
  );
};

const TermsOfSalePage = () => {
  const { t } = useTranslation();
  const sections = Array.from({ length: 10 }, (_, i) => i + 1).map((n) => ({
    title: t(`terms_of_sale_page.s${n}_title`),
    body: t(`terms_of_sale_page.s${n}_body`),
  }));
  return (
    <LegalPageShell
      seoTitle={t('seo.terms_of_sale_title')}
      seoDescription={t('seo.terms_of_sale_description')}
      path="/conditions-vente"
      title={t('terms_of_sale_page.title')}
      intro={t('terms_of_sale_page.intro')}
      sections={sections}
    />
  );
};

// Mise en page partagée par les pages Connexion et Inscription
const AuthLayout = ({
  title,
  subtitle,
  maxWidthClassName = 'max-w-md',
  children,
}: {
  title: string;
  subtitle: string;
  maxWidthClassName?: string;
  children: React.ReactNode;
}) => {
  const { t } = useTranslation();
  const { theme, toggleTheme } = useDarkMode();

  return (
    <div className="min-h-screen flex flex-col items-center justify-center p-6 bg-background text-foreground transition-colors duration-200">
      <div className="absolute top-6 right-6 flex items-center gap-2">
        <LanguageSwitcher />
        <ThemeToggle theme={theme} toggleTheme={toggleTheme} />
      </div>

      <div className={`w-full ${maxWidthClassName}`}>
        <div className="bg-card p-8 rounded-2xl shadow-lg border border-border">
          <Link to="/" className="flex flex-col items-center gap-3 mb-6">
            <img src="/logo-mynkap.svg" alt="MyNkap" className="h-16 w-24 rounded-2xl object-contain bg-white p-1.5 shadow-md border border-border" />
            <span className="text-xl font-semibold tracking-tight text-primary">
              MyNkap
            </span>
          </Link>

          <h2 className="text-2xl font-semibold mb-2 text-center">{title}</h2>
          <p className="text-muted-foreground text-center mb-6 text-sm">{subtitle}</p>
          {children}
        </div>

        <Link to="/" className="block text-center text-sm text-muted-foreground hover:text-foreground font-medium mt-6">
          ← {t('auth.back_to_home')}
        </Link>
      </div>
    </div>
  );
};

const baseInputClassName =
  'w-full py-2.5 rounded-xl border border-border bg-background text-foreground focus:outline-hidden focus:ring-2 focus:ring-primary/40';
const inputClassName = `${baseInputClassName} pl-11 pr-4`;

// Champ de formulaire avec icône, pour un rendu plus professionnel sur les pages d'authentification
const IconInput = ({
  icon: Icon,
  className,
  ...props
}: { icon: LucideIcon } & React.InputHTMLAttributes<HTMLInputElement>) => (
  <div className="relative">
    <Icon className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground pointer-events-none" />
    <input {...props} className={className ?? inputClassName} />
  </div>
);

const LoginPage = () => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const setSession = useAuthStore((state) => state.setSession);
  const setClient = useAuthStore((state) => state.setClient);

  const [email, setEmail] = useState('');
  const [motDePasse, setMotDePasse] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  // Double authentification des administrateurs : après le mot de passe,
  // le backend envoie un code par e-mail (réponse 202) à saisir ici.
  const [codeAdminDemande, setCodeAdminDemande] = useState(false);
  const [codeAdmin, setCodeAdmin] = useState('');
  // Affichée une seule fois après une inscription tout juste vérifiée
  // (voir RegisterPage.handleVerifyCode) — plus de double authentification
  // par OTP à la connexion, la vérification n'a lieu qu'à l'inscription.
  const compteVientDetreVerifie = searchParams.get('compte_verifie') === '1';

  const ouvrirLaSession = (tokens: TokenResponse) => {
    const isAdminUser = tokens.user_type === 'administrateur';
    setSession({ accessToken: tokens.access_token, refreshToken: tokens.refresh_token }, isAdminUser);
    return isAdminUser;
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      const reponse = await api.request<TokenResponse | { double_authentification: true }>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, mot_de_passe: motDePasse }),
      });
      if ('double_authentification' in reponse) {
        setCodeAdminDemande(true);
        return;
      }
      const tokens = reponse;
      const isAdminUser = ouvrirLaSession(tokens);

      if (!isAdminUser) {
        // /auth/me n'existe que pour les clients (403 pour un administrateur).
        const moi = await api.request<Client>('/auth/me');
        setClient(moi);
      }

      navigate(isAdminUser ? '/admin' : '/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.login_error_generic'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSubmitCodeAdmin = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      const tokens = await api.request<TokenResponse>('/auth/admin/verifier-code', {
        method: 'POST',
        body: JSON.stringify({ email, code: codeAdmin.trim() }),
      });
      ouvrirLaSession(tokens);
      navigate('/admin');
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.login_error_generic'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleGoogleCredential = async (credential: string) => {
    setError(null);
    setIsSubmitting(true);
    try {
      const tokens = await api.request<TokenResponse>('/auth/google', {
        method: 'POST',
        body: JSON.stringify({ id_token: credential }),
      });
      const isAdminUser = ouvrirLaSession(tokens);

      if (!isAdminUser) {
        const moi = await api.request<Client>('/auth/me');
        setClient(moi);
      }

      navigate(isAdminUser ? '/admin' : '/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.google_login_error'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <Seo title={t('seo.login_title')} description={t('seo.login_description')} path="/login" />
      {codeAdminDemande ? (
      <AuthLayout title={t('auth.admin_code_title')} subtitle={t('auth.admin_code_subtitle', { email })}>
        <form onSubmit={handleSubmitCodeAdmin} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="code_admin" className="text-sm font-medium">{t('auth.admin_code_label')}</label>
            <input
              id="code_admin"
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9]{6}"
              maxLength={6}
              required
              autoFocus
              value={codeAdmin}
              onChange={(e) => setCodeAdmin(e.target.value.replace(/\D/g, ''))}
              className="w-full rounded-xl border border-border bg-background px-4 py-3 text-center text-2xl tracking-[0.5em] font-semibold"
              placeholder="000000"
            />
          </div>
          {error && <p className="text-sm text-destructive text-center">{error}</p>}
          <button
            type="submit"
            disabled={isSubmitting || codeAdmin.length !== 6}
            className="w-full bg-primary hover:bg-primary/90 disabled:opacity-60 disabled:cursor-not-allowed text-primary-foreground font-semibold py-3 rounded-xl transition shadow-md flex items-center justify-center gap-2"
          >
            {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
            {t('auth.admin_code_button')}
          </button>
          <button
            type="button"
            onClick={() => { setCodeAdminDemande(false); setCodeAdmin(''); setError(null); }}
            className="w-full text-sm text-secondary hover:underline font-medium"
          >
            {t('auth.admin_code_back')}
          </button>
        </form>
      </AuthLayout>
      ) : (
      <AuthLayout title={t('auth.login_title')} subtitle={t('auth.login_subtitle')}>
        <form onSubmit={handleSubmit} className="space-y-4">
          {compteVientDetreVerifie && (
            <div className="flex items-center gap-2 p-3 rounded-xl bg-secondary/10 border border-secondary/20 text-sm text-secondary font-medium">
              <Check className="h-4 w-4 shrink-0" />
              <span>{t('auth.account_created')}</span>
            </div>
          )}
          <div className="space-y-1.5">
            <label htmlFor="email" className="text-sm font-medium">{t('auth.email')}</label>
            <IconInput
              icon={Mail}
              id="email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="vous@gmail.com"
            />
          </div>
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label htmlFor="mot_de_passe" className="text-sm font-medium">{t('auth.password')}</label>
              <Link to="/forgot-password" className="text-xs text-secondary hover:underline font-medium">
                {t('auth.forgot_password')}
              </Link>
            </div>
            <PasswordInput
              id="mot_de_passe"
              required
              minLength={6}
              autoComplete="current-password"
              value={motDePasse}
              onChange={(e) => setMotDePasse(e.target.value)}
              placeholder="••••••••"
            />
          </div>

          {error && <p className="text-sm text-destructive text-center">{error}</p>}

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full bg-primary hover:bg-primary/90 disabled:opacity-60 disabled:cursor-not-allowed text-primary-foreground font-semibold py-3 rounded-xl transition shadow-md flex items-center justify-center gap-2"
          >
            {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
            {isSubmitting ? t('auth.checking_credentials') : t('auth.login_button')}
          </button>

          <p className="text-center text-sm text-muted-foreground pt-1">
            {t('auth.no_account')}{' '}
            <Link to="/register" className="text-secondary hover:underline font-medium">{t('auth.create_account')}</Link>
          </p>

          <div className="flex items-center gap-3 pt-1">
            <div className="flex-1 h-px bg-border" />
            <span className="text-xs text-muted-foreground">{t('auth.or')}</span>
            <div className="flex-1 h-px bg-border" />
          </div>

          <GoogleSignInButton onCredential={handleGoogleCredential} />
        </form>
      </AuthLayout>
      )}
    </>
  );
};

import { ClientDashboard } from '../pages/ClientDashboard';
import { AdminDashboard } from '../pages/AdminDashboard';

// Garde de route réservé aux clients authentifiés
const RequireClientAuth = ({ children }: { children: React.ReactElement }) => {
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  return isAuthenticated ? children : <Navigate to="/login" replace />;
};

// Garde de route réservé aux administrateurs (Superadmin / Modérateur / Support)
const RequireAdminAuth = ({ children }: { children: React.ReactElement }) => {
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const isAdmin = useAuthStore((state) => state.isAdmin);

  if (!isAuthenticated || !isAdmin) {
    return <Navigate to="/login?admin=1" replace />;
  }
  return children;
};

// Remonte en haut de page à chaque changement de route — React Router ne le
// fait jamais automatiquement (contrairement à une navigation classique du
// navigateur), sinon une page s'ouvre là où la précédente avait été
// scrollée. Ne dépend que du pathname (pas du hash) : une ancre sur la même
// page (ex: /#pricing depuis la landing page) doit garder son propre
// comportement de défilement vers la section, pas remonter en haut.
const ScrollToTop = () => {
  const { pathname } = useLocation();

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  return null;
};

export const AppRoutes: React.FC = () => {
  return (
    <BrowserRouter>
      <ScrollToTop />
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/a-propos" element={<AboutPage />} />
        <Route path="/guides" element={<GuidesIndexPage />} />
        <Route path="/guide/:slug" element={<GuidePage />} />
        <Route path="/contact" element={<ContactPage />} />
        <Route path="/confidentialite" element={<PrivacyPolicyPage />} />
        <Route path="/conditions-utilisation" element={<TermsOfServicePage />} />
        <Route path="/mentions-legales" element={<LegalNoticePage />} />
        <Route path="/conditions-vente" element={<TermsOfSalePage />} />
        <Route path="/flyer" element={<FlyerPage />} />
        <Route path="/flyer-avant-apres" element={<FlyerPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/retour" element={<RetourInactivitePage />} />
        <Route
          path="/dashboard"
          element={
            <RequireClientAuth>
              <ClientDashboard />
            </RequireClientAuth>
          }
        />
        <Route
          path="/admin"
          element={
            <RequireAdminAuth>
              <AdminDashboard />
            </RequireAdminAuth>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
};

const RegisterPage = () => {
  const { t } = useTranslation();
  const navigate = useNavigate();

  const [step, setStep] = useState<1 | 2>(1);
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [motDePasse, setMotDePasse] = useState('');
  const [confirmMotDePasse, setConfirmMotDePasse] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [prerempliParGoogle, setPrerempliParGoogle] = useState(false);

  const handleGoogleCredential = (credential: string) => {
    // Google ne fournit pas de numéro de téléphone (requis pour le Mobile
    // Money) : on ne peut pas créer le compte à la volée. On se contente de
    // pré-remplir le formulaire — le mot de passe et le téléphone restent à
    // saisir avant de soumettre /auth/register normalement.
    const profil = decoderProfilGoogle(credential);
    setError(null);
    setPrerempliParGoogle(true);
    if (profil.email) setEmail(profil.email);
    if (profil.prenom) setFirstName(profil.prenom);
    if (profil.nom) setLastName(profil.nom);
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);

    if (motDePasse !== confirmMotDePasse) {
      setError(t('auth.password_mismatch'));
      return;
    }

    setIsSubmitting(true);
    try {
      // Le compte n'est pas encore créé : /auth/register ne fait que
      // démarrer une inscription en attente et envoyer un code à 6
      // chiffres par e-mail. C'est sa validation (handleVerifyCode
      // ci-dessous) qui crée réellement le compte, une fois l'adresse
      // confirmée joignable.
      await api.request('/auth/register', {
        method: 'POST',
        body: JSON.stringify({
          email,
          mot_de_passe: motDePasse,
          first_name: firstName,
          last_name: lastName,
          phone,
        }),
      });
      setStep(2);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.generic_error'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleVerifyCode = async (code: string): Promise<string | null> => {
    try {
      // /auth/verify-otp ne renvoie plus de jetons : il confirme seulement
      // l'e-mail. Le client se connecte ensuite normalement sur /login
      // (plus de double authentification par OTP à la connexion).
      await api.request('/auth/verify-otp', {
        method: 'POST',
        body: JSON.stringify({ email, code }),
      });

      navigate('/login?compte_verifie=1');
      return null;
    } catch (err) {
      return err instanceof Error ? err.message : t('auth.invalid_otp');
    }
  };

  const handleResend = async (): Promise<string | null> => {
    try {
      // Réutilise /auth/register plutôt qu'un endpoint dédié : l'e-mail
      // existe déjà (voir la vérification côté serveur), la requête ne
      // fait donc que régénérer et renvoyer un nouveau code.
      await api.request('/auth/register', {
        method: 'POST',
        body: JSON.stringify({
          email,
          mot_de_passe: motDePasse,
          first_name: firstName,
          last_name: lastName,
          phone,
        }),
      });
      return null;
    } catch (err) {
      return err instanceof Error ? err.message : t('auth.resend_error');
    }
  };

  return (
    <>
      <Seo title={t('seo.register_title')} description={t('seo.register_description')} path="/register" />
      <AuthLayout
        title={step === 1 ? t('auth.register_title') : t('auth.otp_title')}
        subtitle={step === 1 ? t('auth.register_subtitle') : t('auth.otp_subtitle')}
        maxWidthClassName="max-w-lg"
      >
      {step === 2 ? (
        <OtpVerificationStep
          email={email}
          onVerifyCode={handleVerifyCode}
          onResend={handleResend}
          onBackToLogin={() => setStep(1)}
        />
      ) : (
      <form onSubmit={handleSubmit} className="space-y-4">
        <GoogleSignInButton onCredential={handleGoogleCredential} />
        {prerempliParGoogle && (
          <div className="flex items-center gap-2 p-3 rounded-xl bg-secondary/10 border border-secondary/20 text-sm text-secondary font-medium">
            <Check className="h-4 w-4 shrink-0" />
            <span>{t('auth.google_prefilled')}</span>
          </div>
        )}

        <div className="flex items-center gap-3">
          <div className="flex-1 h-px bg-border" />
          <span className="text-xs text-muted-foreground">{t('auth.or_fill_form')}</span>
          <div className="flex-1 h-px bg-border" />
        </div>

        {/* Nom/prénom empilés (pas côte à côte) : un champ sur deux colonnes
            laisse trop peu de place pour un nom ou prénom long, courant
            dans la zone CEMAC — la saisie devient inconfortable/tronquée. */}
        <div className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="first_name" className="text-sm font-medium">{t('auth.first_name')}</label>
            <IconInput
              icon={User}
              id="first_name"
              type="text"
              required
              autoComplete="given-name"
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
              placeholder="Mohamed"
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="last_name" className="text-sm font-medium">{t('auth.last_name')}</label>
            <IconInput
              icon={User}
              id="last_name"
              type="text"
              required
              autoComplete="family-name"
              value={lastName}
              onChange={(e) => setLastName(e.target.value)}
              placeholder="Legrand"
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="email" className="text-sm font-medium">{t('auth.email')}</label>
          <IconInput
            icon={Mail}
            id="email"
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="vous@gmail.com"
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor="phone" className="text-sm font-medium">{t('auth.phone')}</label>
          <TelephoneInput id="phone" required value={phone} onChange={setPhone} />
        </div>

        {/* Empilés (jamais côte à côte) : un mot de passe long a besoin de
            toute la largeur du formulaire, sans quoi le texte se retrouve
            à l'étroit contre le bouton œil. */}
        <div className="space-y-1.5">
          <label htmlFor="mot_de_passe" className="text-sm font-medium">{t('auth.password')}</label>
          <PasswordInput
            id="mot_de_passe"
            required
            minLength={8}
            autoComplete="new-password"
            value={motDePasse}
            onChange={(e) => setMotDePasse(e.target.value)}
            placeholder="••••••••"
          />
        </div>
        <div className="space-y-1.5">
          <label htmlFor="confirm_mot_de_passe" className="text-sm font-medium">{t('auth.confirm_password')}</label>
          <PasswordInput
            id="confirm_mot_de_passe"
            required
            minLength={8}
            autoComplete="new-password"
            value={confirmMotDePasse}
            onChange={(e) => setConfirmMotDePasse(e.target.value)}
            placeholder="••••••••"
          />
        </div>

        {error && <p className="text-sm text-destructive text-center">{error}</p>}

        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full bg-primary hover:bg-primary/90 disabled:opacity-60 disabled:cursor-not-allowed text-primary-foreground font-semibold py-3 rounded-xl transition shadow-md flex items-center justify-center gap-2"
        >
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
          {isSubmitting ? t('auth.creating_account') : t('auth.create_account_button')}
        </button>

        <p className="text-center text-sm text-muted-foreground pt-1">
          {t('auth.already_account')}{' '}
          <Link to="/login" className="text-secondary hover:underline font-medium">{t('auth.login_button')}</Link>
        </p>
      </form>
      )}
      </AuthLayout>
    </>
  );
};

const ForgotPasswordPage = () => {
  const { t } = useTranslation();
  const [email, setEmail] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isSubmitted, setIsSubmitted] = useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      await api.request('/auth/forgot-password', {
        method: 'POST',
        body: JSON.stringify({ email }),
      });
      setIsSubmitted(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.generic_error'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <Seo title={t('seo.forgot_password_title')} description={t('seo.forgot_password_description')} path="/forgot-password" noindex />
      <AuthLayout
        title={t('auth.forgot_password_title')}
        subtitle={t('auth.forgot_password_subtitle')}
      >
      {isSubmitted ? (
        <div className="text-center space-y-4">
          <div className="mx-auto w-12 h-12 rounded-full bg-primary/10 text-primary flex items-center justify-center">
            <Check className="h-6 w-6" />
          </div>
          <p className="text-sm text-muted-foreground">
            {t('auth.forgot_password_sent_part1')} <span className="font-medium text-foreground">{email}</span>{t('auth.forgot_password_sent_part2')}
          </p>
          <Link to="/login" className="block text-sm text-secondary hover:underline font-medium">
            {t('auth.back_to_login')}
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="email" className="text-sm font-medium">{t('auth.email')}</label>
            <IconInput
              icon={Mail}
              id="email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="vous@gmail.com"
            />
          </div>

          {error && <p className="text-sm text-destructive text-center">{error}</p>}

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full bg-primary hover:bg-primary/90 disabled:opacity-60 disabled:cursor-not-allowed text-primary-foreground font-semibold py-3 rounded-xl transition shadow-md flex items-center justify-center gap-2"
          >
            {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
            {isSubmitting ? t('auth.sending') : t('auth.send_reset_link')}
          </button>

          <p className="text-center text-sm text-muted-foreground pt-1">
            <Link to="/login" className="text-secondary hover:underline font-medium">{t('auth.back_to_login')}</Link>
          </p>
        </form>
      )}
      </AuthLayout>
    </>
  );
};

const ResetPasswordPage = () => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') ?? '';

  const [nouveauMotDePasse, setNouveauMotDePasse] = useState('');
  const [confirmMotDePasse, setConfirmMotDePasse] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isSuccess, setIsSuccess] = useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);

    if (nouveauMotDePasse !== confirmMotDePasse) {
      setError(t('auth.password_mismatch'));
      return;
    }

    setIsSubmitting(true);
    try {
      await api.request('/auth/reset-password', {
        method: 'POST',
        body: JSON.stringify({ token, nouveau_mot_de_passe: nouveauMotDePasse }),
      });
      setIsSuccess(true);
      setTimeout(() => navigate('/login'), 2000);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.generic_error'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <Seo title={t('seo.reset_password_title')} description={t('seo.reset_password_description')} path="/reset-password" noindex />
      <AuthLayout title={t('auth.reset_password_title')} subtitle={t('auth.reset_password_subtitle')}>
      {!token ? (
        <p className="text-sm text-destructive text-center">
          {t('auth.invalid_reset_link_part1')}{' '}
          <Link to="/forgot-password" className="text-secondary hover:underline font-medium">{t('auth.invalid_reset_link_cta')}</Link>.
        </p>
      ) : isSuccess ? (
        <div className="text-center space-y-4">
          <div className="mx-auto w-12 h-12 rounded-full bg-primary/10 text-primary flex items-center justify-center">
            <Check className="h-6 w-6" />
          </div>
          <p className="text-sm text-muted-foreground">
            {t('auth.reset_success')}
          </p>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="nouveau_mot_de_passe" className="text-sm font-medium">{t('auth.new_password')}</label>
            <PasswordInput
              id="nouveau_mot_de_passe"
              required
              minLength={8}
              autoComplete="new-password"
              value={nouveauMotDePasse}
              onChange={(e) => setNouveauMotDePasse(e.target.value)}
              placeholder="••••••••"
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="confirm_mot_de_passe" className="text-sm font-medium">{t('auth.confirm_password')}</label>
            <PasswordInput
              id="confirm_mot_de_passe"
              required
              minLength={8}
              autoComplete="new-password"
              value={confirmMotDePasse}
              onChange={(e) => setConfirmMotDePasse(e.target.value)}
              placeholder="••••••••"
            />
          </div>

          {error && <p className="text-sm text-destructive text-center">{error}</p>}

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full bg-primary hover:bg-primary/90 disabled:opacity-60 disabled:cursor-not-allowed text-primary-foreground font-semibold py-3 rounded-xl transition shadow-md flex items-center justify-center gap-2"
          >
            {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
            {isSubmitting ? t('auth.resetting') : t('auth.reset_password_button')}
          </button>
        </form>
      )}
      </AuthLayout>
    </>
  );
};

// Profil d'usage calculé par le backend (relances.service.determiner_profil) :
// les questions, la phrase d'accroche et le champ libre en dépendent.
type ProfilInactivite = 'JAMAIS_COMMENCE' | 'ARRETE_TOT' | 'ARRETE_APRES_USAGE';

interface QuestionnaireInfos {
  prenom: string;
  profil: ProfilInactivite;
  raisons: string[];
  nb_operations: number;
  date_inscription: string;
  derniere_activite: string | null;
  deja_repondu: boolean;
  relances_desactivees: boolean;
}

/**
 * Questionnaire « pourquoi n'utilisez-vous pas MyNkap ? », ouvert depuis
 * l'e-mail de relance d'inactivité — sans connexion : le jeton du lien
 * identifie la relance. `?stop=1` (lien de désinscription de l'e-mail)
 * affiche un bouton de confirmation plutôt que de désinscrire à
 * l'ouverture : certains clients mail ouvrent les liens tout seuls pour
 * les analyser.
 */
const RetourInactivitePage = () => {
  const { t, i18n } = useTranslation();
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') ?? '';
  const modeStop = searchParams.get('stop') === '1';

  const [infos, setInfos] = useState<QuestionnaireInfos | null>(null);
  const [lienInvalide, setLienInvalide] = useState(!token);
  const [raisons, setRaisons] = useState<string[]>([]);
  const [commentaire, setCommentaire] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [termine, setTermine] = useState(false);

  useEffect(() => {
    if (!token) return;
    api
      .request<QuestionnaireInfos>('/retours-inactivite/questionnaire', {
        method: 'POST',
        body: JSON.stringify({ token }),
      })
      .then(setInfos)
      .catch(() => setLienInvalide(true));
  }, [token]);

  const basculerRaison = (code: string) => {
    setRaisons((prev) => (prev.includes(code) ? prev.filter((r) => r !== code) : [...prev, code]));
  };

  const envoyer = async (event: React.FormEvent) => {
    event.preventDefault();
    if (raisons.length === 0) {
      setError(t('retour.choose_one'));
      return;
    }
    setError(null);
    setIsSubmitting(true);
    try {
      await api.request('/retours-inactivite/reponse', {
        method: 'POST',
        body: JSON.stringify({ token, raisons, commentaire: commentaire.trim() || null, canal: 'web' }),
      });
      setTermine(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.generic_error'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const seDesinscrire = async () => {
    setError(null);
    setIsSubmitting(true);
    try {
      await api.request('/retours-inactivite/desinscription', {
        method: 'POST',
        body: JSON.stringify({ token }),
      });
      setTermine(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.generic_error'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const lienAppli = (
    <Link
      to="/login"
      className="block w-full text-center bg-primary hover:bg-primary/90 text-primary-foreground font-semibold py-3 rounded-xl transition shadow-md"
    >
      {t('retour.open_app')}
    </Link>
  );

  const contenu = () => {
    if (lienInvalide) {
      return <p className="text-sm text-destructive text-center">{t('retour.invalid')}</p>;
    }
    if (!infos) {
      return (
        <p className="flex items-center justify-center gap-2 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" />
          {t('retour.loading')}
        </p>
      );
    }

    if (modeStop) {
      if (termine || infos.relances_desactivees) {
        return <p className="text-sm text-muted-foreground text-center">{t('retour.stop_done')}</p>;
      }
      return (
        <div className="space-y-4 text-center">
          <p className="text-sm text-muted-foreground">{t('retour.stop_text')}</p>
          {error && <p className="text-sm text-destructive">{error}</p>}
          <button
            type="button"
            onClick={seDesinscrire}
            disabled={isSubmitting}
            className="w-full bg-primary hover:bg-primary/90 disabled:opacity-60 text-primary-foreground font-semibold py-3 rounded-xl transition shadow-md flex items-center justify-center gap-2"
          >
            {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
            {t('retour.stop_confirm')}
          </button>
        </div>
      );
    }

    if (termine || infos.deja_repondu) {
      return (
        <div className="text-center space-y-4">
          <div className="mx-auto w-12 h-12 rounded-full bg-primary/10 text-primary flex items-center justify-center">
            <Check className="h-6 w-6" />
          </div>
          {termine ? (
            <>
              <p className="font-semibold">{t('retour.thanks_title')}</p>
              <p className="text-sm text-muted-foreground">{t('retour.thanks_text')}</p>
            </>
          ) : (
            <p className="text-sm text-muted-foreground">{t('retour.already')}</p>
          )}
          {lienAppli}
        </div>
      );
    }

    return (
      <form onSubmit={envoyer} className="space-y-4">
        <fieldset className="space-y-2">
          {infos.raisons.map((code) => (
            <label
              key={code}
              className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-colors ${
                raisons.includes(code) ? 'border-primary bg-primary/5' : 'border-border hover:bg-muted/40'
              }`}
            >
              <input
                type="checkbox"
                className="mt-0.5 h-4 w-4 accent-primary"
                checked={raisons.includes(code)}
                onChange={() => basculerRaison(code)}
              />
              <span className="text-sm">{t(`retour.raisons.${code}`)}</span>
            </label>
          ))}
        </fieldset>

        <div className="space-y-1.5">
          <label htmlFor="commentaire_retour" className="text-sm font-medium">{t(`retour.profils.${infos.profil}.comment_label`)}</label>
          <textarea
            id="commentaire_retour"
            rows={3}
            maxLength={1000}
            value={commentaire}
            onChange={(e) => setCommentaire(e.target.value)}
            placeholder={t(`retour.profils.${infos.profil}.comment_placeholder`)}
            className="w-full rounded-xl border border-border bg-background p-3 text-sm focus:outline-none focus:ring-2 focus:ring-primary/40"
          />
        </div>

        {error && <p className="text-sm text-destructive text-center">{error}</p>}

        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full bg-primary hover:bg-primary/90 disabled:opacity-60 disabled:cursor-not-allowed text-primary-foreground font-semibold py-3 rounded-xl transition shadow-md flex items-center justify-center gap-2"
        >
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
          {isSubmitting ? t('retour.sending') : t('retour.submit')}
        </button>
      </form>
    );
  };

  const formaterDate = (iso: string | null) =>
    iso ? new Date(iso).toLocaleDateString(i18n.language === 'en' ? 'en-GB' : 'fr-FR') : '';

  const sousTitre = () => {
    if (modeStop) return '';
    if (!infos) return t('retour.subtitle_generic');
    return t(`retour.profils.${infos.profil}.subtitle`, {
      prenom: infos.prenom,
      count: infos.nb_operations,
      date: formaterDate(infos.profil === 'JAMAIS_COMMENCE' ? infos.date_inscription : infos.derniere_activite),
    });
  };

  return (
    <>
      <Seo title={t('retour.seo_title')} description={t('retour.seo_description')} path="/retour" noindex />
      <AuthLayout
        title={modeStop ? t('retour.stop_title') : t('retour.title')}
        subtitle={sousTitre()}
        maxWidthClassName="max-w-lg"
      >
        {contenu()}
      </AuthLayout>
    </>
  );
};

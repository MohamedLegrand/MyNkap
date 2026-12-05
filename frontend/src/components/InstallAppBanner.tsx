import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Download, Share, X } from 'lucide-react';

// Bandeau « Installer l'application » (PWA), affiché uniquement sur petit
// écran (< 768 px, même seuil que le passage desktop/mobile du tableau de
// bord) et seulement si l'app n'est pas déjà installée.
// - Android / Chrome : bouton qui ouvre la boîte d'installation native
//   (événement beforeinstallprompt).
// - iPhone / iPad (Safari) : pas d'API d'installation, on explique le geste
//   « Partager → Sur l'écran d'accueil ».
// Un refus est mémorisé 14 jours (stockage local, facultatif : si le
// navigateur le bloque, le bandeau réapparaît simplement à la visite suivante).

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
}

const CLE_REFUS = 'mynkap_pwa_refus';
const DUREE_REFUS_MS = 14 * 86_400_000;
const REQUETE_MOBILE = '(max-width: 767px)';

const estInstallee = (): boolean =>
  window.matchMedia('(display-mode: standalone)').matches ||
  (navigator as Navigator & { standalone?: boolean }).standalone === true;

const estIos = (): boolean =>
  /iphone|ipad|ipod/i.test(navigator.userAgent) ||
  (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);

const refusRecent = (): boolean => {
  try {
    const valeur = Number(localStorage.getItem(CLE_REFUS));
    return !!valeur && Date.now() - valeur < DUREE_REFUS_MS;
  } catch {
    return false;
  }
};

export const InstallAppBanner: React.FC = () => {
  const { t } = useTranslation();
  const [evenement, setEvenement] = useState<BeforeInstallPromptEvent | null>(null);
  const [mobile, setMobile] = useState(() => window.matchMedia(REQUETE_MOBILE).matches);
  const [masque, setMasque] = useState(() => estInstallee() || refusRecent());
  const ios = estIos();

  useEffect(() => {
    const media = window.matchMedia(REQUETE_MOBILE);
    const surChangement = () => setMobile(media.matches);
    const surInvite = (e: Event) => {
      e.preventDefault();
      setEvenement(e as BeforeInstallPromptEvent);
    };
    const surInstallation = () => setMasque(true);

    media.addEventListener('change', surChangement);
    window.addEventListener('beforeinstallprompt', surInvite);
    window.addEventListener('appinstalled', surInstallation);
    return () => {
      media.removeEventListener('change', surChangement);
      window.removeEventListener('beforeinstallprompt', surInvite);
      window.removeEventListener('appinstalled', surInstallation);
    };
  }, []);

  if (masque || !mobile || (!evenement && !ios)) return null;

  const fermer = () => {
    try {
      localStorage.setItem(CLE_REFUS, String(Date.now()));
    } catch {
      /* stockage indisponible : refus non mémorisé */
    }
    setMasque(true);
  };

  const installer = async () => {
    if (!evenement) return;
    await evenement.prompt();
    const { outcome } = await evenement.userChoice;
    setEvenement(null);
    if (outcome === 'accepted') setMasque(true);
  };

  return (
    <div className="md:hidden flex items-center gap-3 px-4 py-3 bg-primary text-primary-foreground" role="region" aria-label={t('pwa.title')}>
      <img src="/icons/icon-192.png" alt="" className="h-10 w-10 rounded-xl shrink-0 bg-white" />
      <div className="flex-1 min-w-0">
        <p className="text-sm font-semibold leading-tight">{t('pwa.title')}</p>
        <p className="text-xs opacity-90 leading-snug">
          {evenement ? (
            t('pwa.subtitle')
          ) : (
            <>
              {t('pwa.ios_hint_before')} <Share className="inline h-3.5 w-3.5 -mt-0.5" aria-label={t('pwa.share')} />{' '}
              {t('pwa.ios_hint_after')}
            </>
          )}
        </p>
      </div>
      {evenement && (
        <button
          onClick={installer}
          className="shrink-0 flex items-center gap-1.5 px-3 py-2 rounded-xl bg-primary-foreground text-primary text-xs font-semibold active:scale-95 transition-transform"
        >
          <Download className="h-4 w-4" />
          {t('pwa.install')}
        </button>
      )}
      <button onClick={fermer} aria-label={t('common.close')} className="shrink-0 p-1.5 rounded-lg opacity-80 hover:opacity-100">
        <X className="h-4 w-4" />
      </button>
    </div>
  );
};

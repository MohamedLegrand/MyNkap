import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { HelmetProvider } from 'react-helmet-async'
import './assets/fonts/satoshi/satoshi.css'
import './index.css'
import './i18n'
import App from './App.tsx'

// Service worker (PWA) : uniquement en production — en dev, il mettrait en
// cache les fichiers servis par Vite et masquerait les modifications.
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  });
}

// Balises SEO écrites au build pour les robots sans JavaScript (voir
// vite.config.ts) : react-helmet-async pose celles de la page affichée,
// on retire les premières pour éviter les doublons.
document.querySelectorAll('[data-prerender]').forEach((el) => el.remove());

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <HelmetProvider>
      <App />
    </HelmetProvider>
  </StrictMode>,
)

/// <reference types="vitest/config" />
import { readFileSync } from 'node:fs'
import { defineConfig, loadEnv, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'
import {
  OG_IMAGE,
  OG_IMAGE_HAUTEUR,
  OG_IMAGE_LARGEUR,
  PAGES_PUBLIQUES,
  SITE_URL,
  donneesStructurees,
} from './src/config/seo.ts'
import {
  DATE_GUIDES,
  DESCRIPTION_INDEX_GUIDES,
  GUIDES,
  TITRE_INDEX_GUIDES,
  donneesStructureesGuide,
  type Guide,
} from './src/content/guides.ts'

// Date de dernière modification des pages hors guides, pour le sitemap.
const DATE_SITEMAP = '2026-12-09'

const echapper = (texte: string) =>
  texte.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

// Pages HTML pré-remplies par route publique (SEO).
//
// Le site est une application React : sans ce plugin, chaque URL renvoie le
// même index.html vide, et le titre, la description et l'aperçu de partage
// n'apparaissent qu'après exécution du JavaScript. WhatsApp, Facebook,
// LinkedIn et en partie Bing ne l'exécutent pas. On écrit donc, au build,
// dist/<route>.html avec ses balises en français (langue par défaut)
// et un court contenu <noscript> qui reprend le titre, la description et les
// liens vers les autres pages. Les balises portent data-prerender : main.tsx
// les retire au démarrage, puis react-helmet-async pose celles de la page
// affichée (dans la langue choisie), sans doublon.
//
// Fichiers à plat (a-propos.html), jamais de dossier a-propos/index.html :
// nginx redirige les dossiers vers l'adresse avec « / » final, et cette
// redirection sort aujourd'hui sur le port 8443. Nginx doit essayer
// $uri.html (try_files $uri $uri.html /index.html) pour servir ces pages.
//
// index.html sert aussi de page de secours pour toutes les routes de
// l'application (/dashboard, ou /a-propos tant que nginx ne sert pas
// $uri.html) : il ne porte donc ni lien canonique ni og:url, qui
// désigneraient la page d'accueil depuis n'importe quelle adresse.
interface PageStatique {
  path: string
  titre: string
  description: string
  noindex?: boolean
  motsCles?: string
  jsonLd?: object
  // HTML placé dans <div id="root"> : lu par les robots, remplacé par React.
  corps?: string
  dateModif?: string
}

const jsonLdHtml = (donnees: object) =>
  `<script data-prerender type="application/ld+json">${JSON.stringify(donnees).replace(/</g, '\\u003c')}</script>`

// Article complet en HTML simple (mise en forme minimale en ligne : la
// page n'est visible ainsi qu'une fraction de seconde, avant React).
function corpsGuide(guide: Guide): string {
  const p = (texte: string) => `<p>${echapper(texte)}</p>`
  const sections = guide.sections
    .map(
      (s) =>
        `<h2>${echapper(s.titre)}</h2>${s.paragraphes.map(p).join('')}` +
        (s.liste ? `<ul>${s.liste.map((i) => `<li>${echapper(i)}</li>`).join('')}</ul>` : ''),
    )
    .join('')
  const faq = guide.faq.map((q) => `<h3>${echapper(q.question)}</h3>${p(q.reponse)}`).join('')
  const liees = guide.liees
    .map((slug) => GUIDES.find((g) => g.slug === slug))
    .filter((g): g is Guide => g !== undefined)
    .map((g) => `<li><a href="/guide/${g.slug}">${echapper(g.titre)}</a></li>`)
    .join('')
  return (
    `<article style="max-width:720px;margin:0 auto;padding:32px 16px;font-family:system-ui,sans-serif;line-height:1.6">` +
    `<nav><a href="/">MyNkap</a> / <a href="/guides">Guides</a></nav>` +
    `<h1>${echapper(guide.titre)}</h1>${p(guide.intro)}${sections}` +
    `<h2>Questions fréquentes</h2>${faq}` +
    `<p><a href="/register">Créer mon compte MyNkap gratuit</a></p>` +
    `<h2>À lire aussi</h2><ul>${liees}</ul></article>`
  )
}

function corpsIndexGuides(): string {
  const items = GUIDES.map(
    (g) => `<li><h2><a href="/guide/${g.slug}">${echapper(g.titre)}</a></h2><p>${echapper(g.description)}</p></li>`,
  ).join('')
  return (
    `<main style="max-width:720px;margin:0 auto;padding:32px 16px;font-family:system-ui,sans-serif;line-height:1.6">` +
    `<h1>${echapper(TITRE_INDEX_GUIDES)}</h1><p>${echapper(DESCRIPTION_INDEX_GUIDES)}</p><ul>${items}</ul></main>`
  )
}

function pagesPreRemplies(): Plugin {
  const fr = JSON.parse(readFileSync(new URL('./src/locales/fr.json', import.meta.url), 'utf-8'))
  const traduire = (cle: string): string =>
    cle.split('.').reduce((noeud, partie) => noeud?.[partie], fr) ?? cle

  const pages: PageStatique[] = [
    ...PAGES_PUBLIQUES.map((p) => ({
      path: p.path,
      titre: traduire(p.titre),
      description: traduire(p.description),
      noindex: p.noindex,
      ...(p.path === '/' && {
        motsCles: traduire('seo.landing_keywords'),
        jsonLd: donneesStructurees(traduire('seo.landing_description')),
      }),
    })),
    {
      path: '/guides',
      titre: `${TITRE_INDEX_GUIDES} | MyNkap`,
      description: DESCRIPTION_INDEX_GUIDES,
      corps: corpsIndexGuides(),
      dateModif: DATE_GUIDES,
    },
    ...GUIDES.map((g) => ({
      path: `/guide/${g.slug}`,
      titre: g.titreSeo,
      description: g.description,
      jsonLd: donneesStructureesGuide(g, SITE_URL),
      corps: corpsGuide(g),
      dateModif: g.publie,
    })),
  ]

  const liens = pages
    .filter((p) => !p.noindex && !p.path.startsWith('/guide/'))
    .map((p) => `<a href="${p.path}">${echapper(p.titre.split(' | ')[0])}</a>`)
    .join(' · ')

  return {
    name: 'mynkap-pages-pre-remplies',
    apply: 'build',
    enforce: 'post',
    generateBundle(_, bundle) {
      const index = bundle['index.html']
      if (!index || index.type !== 'asset') return
      const gabarit = String(index.source)
      // Remplacé par la version pré-remplie de la page d'accueil, ci-dessous.
      delete bundle['index.html']

      for (const page of pages) {
        const titre = echapper(page.titre)
        const description = echapper(page.description)
        const url = `${SITE_URL}${page.path}`
        const accueil = page.path === '/'
        const balises = [
          `<title data-prerender>${titre}</title>`,
          `<meta data-prerender name="description" content="${description}" />`,
          page.motsCles && `<meta data-prerender name="keywords" content="${echapper(page.motsCles)}" />`,
          !accueil && `<link data-prerender rel="canonical" href="${url}" />`,
          page.noindex && `<meta data-prerender name="robots" content="noindex, follow" />`,
          `<meta data-prerender property="og:type" content="${page.path.startsWith('/guide/') ? 'article' : 'website'}" />`,
          `<meta data-prerender property="og:site_name" content="MyNkap" />`,
          `<meta data-prerender property="og:title" content="${titre}" />`,
          `<meta data-prerender property="og:description" content="${description}" />`,
          !accueil && `<meta data-prerender property="og:url" content="${url}" />`,
          `<meta data-prerender property="og:image" content="${OG_IMAGE}" />`,
          `<meta data-prerender property="og:image:width" content="${OG_IMAGE_LARGEUR}" />`,
          `<meta data-prerender property="og:image:height" content="${OG_IMAGE_HAUTEUR}" />`,
          `<meta data-prerender property="og:image:alt" content="MyNkap" />`,
          `<meta data-prerender property="og:locale" content="fr_FR" />`,
          `<meta data-prerender property="og:locale:alternate" content="en_US" />`,
          `<meta data-prerender name="twitter:card" content="summary_large_image" />`,
          `<meta data-prerender name="twitter:title" content="${titre}" />`,
          `<meta data-prerender name="twitter:description" content="${description}" />`,
          `<meta data-prerender name="twitter:image" content="${OG_IMAGE}" />`,
          page.jsonLd && jsonLdHtml(page.jsonLd),
        ]
          .filter(Boolean)
          .join('\n    ')

        const racine = page.corps
          ? `<div id="root">${page.corps}</div>`
          : `<div id="root"></div>\n    <noscript data-prerender><h1>${titre}</h1><p>${description}</p>` +
            `<p>MyNkap fonctionne avec JavaScript activé.</p><nav>${liens}</nav></noscript>`

        const html = gabarit
          .replace(/<title>[\s\S]*?<\/title>/, balises)
          .replace('<div id="root"></div>', racine)

        this.emitFile({
          type: 'asset',
          fileName: accueil ? 'index.html' : `${page.path.slice(1)}.html`,
          source: html,
        })
      }

      // Sitemap généré à partir des mêmes pages : un nouveau guide y entre seul.
      const urls = pages
        .filter((p) => !p.noindex)
        .map(
          (p) =>
            `  <url>\n    <loc>${SITE_URL}${p.path}</loc>\n    <lastmod>${p.dateModif ?? DATE_SITEMAP}</lastmod>\n  </url>`,
        )
        .join('\n')
      this.emitFile({
        type: 'asset',
        fileName: 'sitemap.xml',
        source: `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`,
      })
    },
  }
}

// Politique de sécurité du contenu (CSP), ajoutée au build seulement (le
// serveur de développement de Vite injecte des scripts en ligne). Même si
// une faille XSS apparaissait, le navigateur refuserait tout script qui ne
// vient pas de MyNkap ou de Google Sign-In, et tout envoi de données vers
// un autre domaine que l'API : c'est ce qui protège les jetons de session,
// y compris ceux du tableau de bord admin.
function politiqueDeSecurite(): Plugin {
  let origineApi = ''
  return {
    name: 'politique-de-securite',
    apply: 'build',
    configResolved(config) {
      try {
        const env = loadEnv(config.mode, config.envDir || process.cwd(), 'VITE_')
        // Même valeur par défaut que src/config/index.ts (API_URL).
        origineApi = new URL(env.VITE_API_URL || process.env.VITE_API_URL || 'http://localhost:8000/api/v1').origin
      } catch {
        origineApi = ''
      }
    },
    transformIndexHtml(html) {
      const google = 'https://accounts.google.com/gsi/'
      const directives = [
        "default-src 'self'",
        `script-src 'self' ${google}client`,
        `style-src 'self' 'unsafe-inline' ${google}style`,
        "img-src 'self' data: blob: https:",
        "font-src 'self' data:",
        `connect-src 'self' ${origineApi} ${google}`.replace(/\s+/g, ' '),
        `frame-src 'self' ${google}`,
        "media-src 'self' data: blob:",
        "worker-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
      ]
      return html.replace(
        '<meta charset="UTF-8" />',
        `<meta charset="UTF-8" />\n    <meta http-equiv="Content-Security-Policy" content="${directives.join('; ')}" />`,
      )
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), politiqueDeSecurite(), pagesPreRemplies()],
  server: {
    // Port dédié et fixe pour MyNkap : évite le repli automatique de Vite
    // vers un port voisin (5174, 5175...) quand un autre projet occupe déjà
    // 5173 sur la même machine — ce repli silencieux désynchronisait CORS_ORIGINS
    // (backend) et les origines autorisées Google au fil des lancements.
    port: 5175,
    strictPort: true,
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
    globals: true,
  },
})

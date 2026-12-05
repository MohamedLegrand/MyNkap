// Données SEO partagées par l'application (components/Seo.tsx,
// components/StructuredData.tsx) et par le build (vite.config.ts, qui écrit
// une page HTML par route publique avec ses balises déjà en place).
// Aucun import ici : vite.config.ts charge ce fichier sous Node.

export const SITE_URL = 'https://my-nkap.com';
export const OG_IMAGE = `${SITE_URL}/og-image.png`;
export const OG_IMAGE_LARGEUR = 1200;
export const OG_IMAGE_HAUTEUR = 630;
export const LOGO_URL = `${SITE_URL}/logo-mynkap.png`;

// Prix publics mensuels en XAF. À tenir à jour avec la table plans du
// backend (GET /api/v1/plans) et la section tarifs des fichiers de langue.
export const PLANS_PUBLICS = [
  { nom: 'Gratuit', prixMensuel: 0, prixAnnuel: 0 },
  { nom: 'Essentiel', prixMensuel: 2500, prixAnnuel: 25000 },
  { nom: 'Premium', prixMensuel: 5000, prixAnnuel: 50000 },
];

// Routes publiques qui reçoivent une page HTML pré-remplie au build, avec
// les clés de traduction de leur titre et de leur description.
export interface PagePublique {
  path: string;
  titre: string;
  description: string;
  // Page utile aux visiteurs mais sans intérêt dans les résultats de recherche.
  noindex?: boolean;
}

export const PAGES_PUBLIQUES: PagePublique[] = [
  { path: '/', titre: 'seo.landing_title', description: 'seo.landing_description' },
  { path: '/a-propos', titre: 'seo.about_title', description: 'seo.about_description' },
  { path: '/contact', titre: 'seo.contact_title', description: 'seo.contact_description' },
  { path: '/register', titre: 'seo.register_title', description: 'seo.register_description' },
  { path: '/login', titre: 'seo.login_title', description: 'seo.login_description' },
  { path: '/confidentialite', titre: 'seo.privacy_title', description: 'seo.privacy_description' },
  { path: '/conditions-utilisation', titre: 'seo.terms_title', description: 'seo.terms_description' },
  { path: '/conditions-vente', titre: 'seo.terms_of_sale_title', description: 'seo.terms_of_sale_description' },
  { path: '/mentions-legales', titre: 'seo.legal_notice_title', description: 'seo.legal_notice_description' },
  { path: '/forgot-password', titre: 'seo.forgot_password_title', description: 'seo.forgot_password_description', noindex: true },
  { path: '/reset-password', titre: 'seo.reset_password_title', description: 'seo.reset_password_description', noindex: true },
];

// Données structurées schema.org de la page d'accueil. Pas d'aggregateRating
// inventé : Google pénalise les notes qui ne viennent pas d'avis réels.
export function donneesStructurees(description: string) {
  return {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'Organization',
        '@id': `${SITE_URL}/#organisation`,
        name: 'MyNkap',
        url: SITE_URL,
        logo: LOGO_URL,
        description,
        email: 'support@my-nkap.com',
        areaServed: ['CM', 'GA', 'CG', 'TD', 'CF', 'GQ'],
      },
      {
        '@type': 'WebSite',
        '@id': `${SITE_URL}/#site`,
        name: 'MyNkap',
        url: SITE_URL,
        inLanguage: ['fr', 'en'],
        publisher: { '@id': `${SITE_URL}/#organisation` },
      },
      {
        '@type': 'SoftwareApplication',
        name: 'MyNkap',
        applicationCategory: 'FinanceApplication',
        operatingSystem: 'Web',
        url: SITE_URL,
        description,
        inLanguage: ['fr', 'en'],
        publisher: { '@id': `${SITE_URL}/#organisation` },
        offers: PLANS_PUBLICS.map((plan) => ({
          '@type': 'Offer',
          name: plan.nom,
          price: String(plan.prixMensuel),
          priceCurrency: 'XAF',
          ...(plan.prixMensuel > 0 && {
            priceSpecification: {
              '@type': 'UnitPriceSpecification',
              price: String(plan.prixMensuel),
              priceCurrency: 'XAF',
              unitCode: 'MON',
              referenceQuantity: { '@type': 'QuantitativeValue', value: 1, unitCode: 'MON' },
            },
          }),
        })),
      },
    ],
  };
}

import React from 'react';
import { Helmet } from 'react-helmet-async';
import { useTranslation } from 'react-i18next';
import { OG_IMAGE, OG_IMAGE_HAUTEUR, OG_IMAGE_LARGEUR, SITE_URL } from '../config/seo';

interface SeoProps {
  title: string;
  description: string;
  // Chemin de la route (ex: '/', '/a-propos') — sert à construire l'URL
  // absolue exigée par og:url et le lien canonique.
  path: string;
  // Optionnel : Google ignore meta[name=keywords] pour le classement depuis
  // 2009 (les mots-clés visés doivent surtout apparaître dans le contenu
  // visible — titres, texte de la page), mais quelques moteurs/annuaires
  // en tiennent encore compte. Sans coût, réservé aux pages où avoir une
  // liste de termes a du sens (la landing, pas les pages de connexion...).
  keywords?: string;
  // Page utile aux visiteurs mais à garder hors des résultats de recherche
  // (mot de passe oublié, questionnaire de retour...).
  noindex?: boolean;
}


// Titre + description + Open Graph/Twitter Card par page (SEO) — remplace le
// <title>/<meta description> statiques et identiques sur toutes les routes
// qui vivaient dans index.html.
export const Seo: React.FC<SeoProps> = ({ title, description, path, keywords, noindex }) => {
  const { i18n } = useTranslation();
  const url = `${SITE_URL}${path}`;
  const locale = i18n.language === 'en' ? 'en_US' : 'fr_FR';
  const localeAlternate = i18n.language === 'en' ? 'fr_FR' : 'en_US';

  return (
    <Helmet>
      <title>{title}</title>
      <meta name="description" content={description} />
      {keywords && <meta name="keywords" content={keywords} />}
      <link rel="canonical" href={url} />
      {noindex && <meta name="robots" content="noindex, follow" />}

      <meta property="og:type" content="website" />
      <meta property="og:site_name" content="MyNkap" />
      <meta property="og:title" content={title} />
      <meta property="og:description" content={description} />
      <meta property="og:url" content={url} />
      <meta property="og:image" content={OG_IMAGE} />
      <meta property="og:image:width" content={String(OG_IMAGE_LARGEUR)} />
      <meta property="og:image:height" content={String(OG_IMAGE_HAUTEUR)} />
      <meta property="og:image:alt" content="MyNkap" />
      <meta property="og:locale" content={locale} />
      <meta property="og:locale:alternate" content={localeAlternate} />

      {/* og-image.png fait 1200x630 : le format grande image convient. */}
      <meta name="twitter:card" content="summary_large_image" />
      <meta name="twitter:title" content={title} />
      <meta name="twitter:description" content={description} />
      <meta name="twitter:image" content={OG_IMAGE} />
    </Helmet>
  );
};

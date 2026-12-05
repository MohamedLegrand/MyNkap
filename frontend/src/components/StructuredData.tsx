import React from 'react';
import { Helmet } from 'react-helmet-async';
import { useTranslation } from 'react-i18next';
import { donneesStructurees } from '../config/seo';

// Données structurées JSON-LD (schema.org), rendues sur la page d'accueil
// seulement. Le contenu vient de config/seo.ts, partagé avec le build qui
// les écrit aussi dans le HTML statique.
export const StructuredData: React.FC = () => {
  const { t } = useTranslation();
  return (
    <Helmet>
      <script type="application/ld+json">{JSON.stringify(donneesStructurees(t('seo.landing_description')))}</script>
    </Helmet>
  );
};

// Guides publics (/guide/<slug>, index sur /guides) : un article par question que les gens
// tapent dans Google sur la gestion de leur argent. Le texte est ici, en
// données simples, pour être rendu à la fois par React (pages/GuidePage)
// et en HTML statique par le build (vite.config.ts), lisible par les
// moteurs de recherche sans JavaScript.
// Aucun import : vite.config.ts charge ce fichier sous Node.

export interface SectionGuide {
  titre: string;
  paragraphes: string[];
  liste?: string[];
}

export interface Guide {
  slug: string;
  // Titre affiché (h1) et titre de l'onglet / de Google (60 caractères max).
  titre: string;
  titreSeo: string;
  description: string;
  intro: string;
  sections: SectionGuide[];
  faq: { question: string; reponse: string }[];
  liees: string[];
  publie: string;
}

export const DATE_GUIDES = '2026-12-09';

export const GUIDES: Guide[] = [
  {
    slug: 'comment-gerer-ses-finances-personnelles',
    titre: 'Comment gérer ses finances personnelles : la méthode en 6 étapes',
    titreSeo: 'Comment gérer ses finances personnelles en 6 étapes',
    description:
      "Gérer ses finances quand on est payé en FCFA : faire l'état des lieux, noter ses dépenses, fixer un budget, épargner, rembourser ses dettes et faire le point chaque mois.",
    intro:
      "Gérer ses finances, c'est savoir chaque mois combien entre, combien sort, et où part la différence. Il n'y a pas besoin d'être comptable : il faut une méthode simple et la tenir dans la durée. Voici celle que nous recommandons, pensée pour un salaire en FCFA, l'argent réparti entre Mobile Money, banque et espèces, et les dépenses de famille.",
    sections: [
      {
        titre: "1. Faire l'état des lieux",
        paragraphes: [
          "Commencez par écrire tout ce que vous avez aujourd'hui : le solde de chaque compte Orange Money ou MTN MoMo, de votre compte bancaire, l'argent liquide à la maison, ce qu'on vous doit et ce que vous devez. C'est votre point de départ.",
          "Beaucoup de gens découvrent à cette étape qu'ils ne savent pas combien ils ont réellement, parce que l'argent est éparpillé sur trois ou quatre supports. Les réunir sur une seule liste change déjà votre façon de dépenser.",
        ],
      },
      {
        titre: '2. Noter toutes ses dépenses pendant un mois',
        paragraphes: [
          "Pendant 30 jours, notez chaque dépense, même 200 FCFA de beignets ou un transfert à un proche. Classez-les par catégorie : alimentation, transport, logement, famille, communication, loisirs.",
          "C'est l'étape qui demande le plus de discipline, et celle qui rapporte le plus. À la fin du mois, vous saurez exactement où part votre argent, et ce sont rarement les postes que l'on croit.",
        ],
      },
      {
        titre: '3. Fixer un budget par catégorie',
        paragraphes: [
          "Avec un mois de dépenses sous les yeux, fixez un plafond pour chaque catégorie du mois suivant. Partez de ce que vous avez réellement dépensé, puis baissez les postes où vous voyez du gaspillage.",
          "Un repère utile est la règle 50/30/20 : 50 % du revenu pour les besoins (loyer, nourriture, transport), 30 % pour les envies, 20 % pour l'épargne et les dettes. Adaptez les proportions à votre situation : avec un petit revenu, les besoins prennent souvent plus de 50 %.",
        ],
      },
      {
        titre: "4. Épargner en premier, pas avec ce qui reste",
        paragraphes: [
          "Le jour où le salaire arrive, mettez de côté la somme prévue pour l'épargne avant toute autre dépense. Ce qui reste à la fin du mois est presque toujours zéro, donc épargner « le reste » ne marche pas.",
          "Gardez cette épargne sur un support séparé de votre argent courant, pour ne pas y toucher par réflexe.",
        ],
      },
      {
        titre: '5. Rembourser ses dettes avec un plan',
        paragraphes: [
          "Listez vos dettes avec le montant, la personne ou l'organisme, et la date prévue. Remboursez-en une à la fois en y consacrant tout ce que vous pouvez, en payant le minimum sur les autres. Notre guide sur le remboursement des dettes détaille les deux méthodes les plus utilisées.",
        ],
      },
      {
        titre: '6. Faire le point chaque mois',
        paragraphes: [
          "Une fois par mois, comparez ce que vous aviez prévu et ce que vous avez dépensé. Ajustez les plafonds qui ne sont pas réalistes, et notez ce qui a dérapé. C'est ce point mensuel qui transforme une bonne intention en habitude.",
        ],
      },
      {
        titre: 'Le faire avec MyNkap',
        paragraphes: [
          "MyNkap réunit vos comptes Orange Money, MTN MoMo, bancaires et vos espèces dans un même solde, en FCFA. Vous notez une dépense en quelques secondes, vous fixez un budget par catégorie, et l'application vous prévient à 80 % puis à 100 % du plafond. Elle vous alerte aussi quand, au rythme actuel, un compte risque d'être vide avant la fin du mois.",
        ],
      },
    ],
    faq: [
      {
        question: 'Par où commencer quand on n’a jamais géré son argent ?',
        reponse:
          "Par noter toutes ses dépenses pendant un mois, sans rien changer. Sans cette photo de départ, un budget est fait au hasard.",
      },
      {
        question: 'Combien faut-il épargner chaque mois ?',
        reponse:
          "Le repère courant est 10 à 20 % du revenu. Avec un petit revenu, commencez par une somme fixe que vous êtes sûr de tenir, même 5 000 FCFA, puis augmentez-la.",
      },
      {
        question: 'Faut-il un compte bancaire pour gérer ses finances ?',
        reponse:
          "Non. Un compte Mobile Money et de l'argent liquide suffisent, à condition de noter ce qui entre et ce qui sort sur chacun.",
      },
    ],
    liees: ['faire-un-budget-mensuel', 'epargner-avec-un-petit-salaire', 'intelligence-financiere'],
    publie: DATE_GUIDES,
  },
  {
    slug: 'intelligence-financiere',
    titre: "Intelligence financière : définition et 7 habitudes pour la développer",
    titreSeo: 'Intelligence financière : définition et 7 habitudes',
    description:
      "L'intelligence financière, c'est savoir gagner, dépenser, épargner et faire fructifier son argent en connaissance de cause. Définition simple et habitudes concrètes pour la développer.",
    intro:
      "L'intelligence financière est la capacité à prendre de bonnes décisions avec son argent : savoir ce que l'on gagne et ce que l'on dépense, distinguer un besoin d'une envie, épargner, éviter les dettes qui coûtent cher et faire travailler son argent. Elle ne dépend pas du niveau de revenu. Elle s'apprend, par des habitudes répétées.",
    sections: [
      {
        titre: "Ce que recouvre l'intelligence financière",
        paragraphes: [
          "On la décrit souvent en quatre volets : gagner (connaître et faire grandir ses sources de revenu), gérer (budget et suivi des dépenses), protéger (épargne de précaution, éviter les arnaques) et investir (placer une partie de son argent pour qu'il rapporte).",
          "Les trois premiers volets sont à la portée de tout le monde, dès le premier salaire. Le quatrième vient ensuite, quand les bases sont solides.",
        ],
      },
      {
        titre: '7 habitudes pour la développer',
        paragraphes: ['Ce sont des gestes simples, qui comptent surtout par leur régularité :'],
        liste: [
          "Noter chaque dépense le jour même, Mobile Money et espèces compris.",
          "Regarder chaque fin de mois où est parti l'argent, catégorie par catégorie.",
          "Payer son épargne en premier, le jour où le revenu arrive.",
          "Attendre 48 heures avant tout achat non prévu au-delà d'un certain montant.",
          "Garder un fonds d'urgence de trois à six mois de dépenses courantes.",
          "Ne jamais emprunter pour une dépense de consommation que l'on pourrait reporter.",
          "Se former : lire, poser des questions, comparer avant de placer son argent.",
        ],
      },
      {
        titre: "Les erreurs qui trahissent un manque d'intelligence financière",
        paragraphes: [
          "Dépenser tout le salaire dans la première semaine, prêter de l'argent sans trace écrite, cotiser à plusieurs tontines sans savoir ce que l'on doit et ce que l'on va recevoir, ou confier ses économies à une promesse de rendement trop beau pour être vrai.",
        ],
      },
      {
        titre: "L'intelligence financière et les outils",
        paragraphes: [
          "Un outil ne remplace pas les habitudes, mais il les rend plus faciles à tenir. MyNkap sert à cela : vous notez vos opérations, l'application calcule vos soldes, vos budgets et votre rythme de dépense, et vous signale quand une catégorie coûte nettement plus que d'habitude. Avec la formule Premium, un assistant répond à vos questions à partir de vos propres chiffres.",
        ],
      },
    ],
    faq: [
      {
        question: "Quelle est la définition de l'intelligence financière ?",
        reponse:
          "C'est la capacité à comprendre et gérer son argent : suivre ses revenus et ses dépenses, épargner, gérer ses dettes et investir en connaissance de cause.",
      },
      {
        question: "Comment développer son intelligence financière rapidement ?",
        reponse:
          "En notant toutes ses dépenses pendant un mois et en faisant le point à la fin. C'est l'exercice qui apprend le plus en peu de temps.",
      },
    ],
    liees: ['comment-gerer-ses-finances-personnelles', 'fonds-d-urgence', 'rembourser-ses-dettes'],
    publie: DATE_GUIDES,
  },
  {
    slug: 'faire-un-budget-mensuel',
    titre: 'Comment faire un budget mensuel quand on est payé en FCFA',
    titreSeo: 'Comment faire un budget mensuel (exemple en FCFA)',
    description:
      "Faire un budget mensuel pas à pas, avec un exemple chiffré pour un revenu de 150 000 FCFA : besoins, envies, épargne, et comment tenir le budget pendant le mois.",
    intro:
      "Un budget mensuel est un plan : avant que le mois commence, vous décidez combien vous dépenserez dans chaque catégorie. Il ne sert pas à se priver, il sert à choisir. Voici comment le construire, avec un exemple pour un revenu de 150 000 FCFA.",
    sections: [
      {
        titre: 'Étape 1 : partir du revenu réel',
        paragraphes: [
          "Prenez le montant qui arrive vraiment sur vos comptes chaque mois, pas le salaire brut. Si vos revenus varient (commerce, petits boulots), prenez le mois le plus faible des trois derniers : le budget sera tenable même un mauvais mois.",
        ],
      },
      {
        titre: 'Étape 2 : lister les dépenses fixes',
        paragraphes: [
          "Ce sont celles qui reviennent chaque mois pour le même montant : loyer, frais de scolarité étalés, abonnement internet, cotisation de tontine, remboursement d'une dette. Elles passent en premier.",
        ],
      },
      {
        titre: 'Étape 3 : répartir le reste',
        paragraphes: [
          "Exemple pour 150 000 FCFA de revenu mensuel :",
        ],
        liste: [
          'Loyer : 40 000 FCFA',
          'Alimentation : 35 000 FCFA',
          'Transport : 15 000 FCFA',
          'Communication et internet : 7 000 FCFA',
          'Famille et entraide : 13 000 FCFA',
          'Loisirs et sorties : 10 000 FCFA',
          'Épargne : 20 000 FCFA',
          'Imprévus : 10 000 FCFA',
        ],
      },
      {
        titre: 'Étape 4 : suivre le budget pendant le mois',
        paragraphes: [
          "Un budget écrit le 1er et oublié le 2 ne sert à rien. Notez vos dépenses au fil de l'eau et regardez où vous en êtes chaque semaine. Quand une catégorie approche de son plafond, vous le savez avant de le dépasser.",
          "Dans MyNkap, chaque dépense notée est déduite du budget de sa catégorie, et vous recevez une notification à 80 % puis à 100 %.",
        ],
      },
      {
        titre: 'Étape 5 : corriger le mois suivant',
        paragraphes: [
          "Le premier budget est rarement juste. Si l'alimentation dépasse chaque mois, le plafond était irréaliste : relevez-le et baissez une autre catégorie. Au bout de trois mois, le budget colle à votre vie réelle.",
        ],
      },
    ],
    faq: [
      {
        question: 'Quelle est la règle 50/30/20 ?',
        reponse:
          "50 % du revenu pour les besoins, 30 % pour les envies, 20 % pour l'épargne et le remboursement des dettes. C'est un repère, à adapter à son revenu.",
      },
      {
        question: 'Comment faire un budget avec un revenu irrégulier ?',
        reponse:
          "Construisez-le sur le mois le plus faible des derniers mois, et mettez de côté ce qui dépasse les bons mois pour compenser les mauvais.",
      },
    ],
    liees: ['comment-gerer-ses-finances-personnelles', 'suivre-ses-depenses-mobile-money', 'epargner-avec-un-petit-salaire'],
    publie: DATE_GUIDES,
  },
  {
    slug: 'epargner-avec-un-petit-salaire',
    titre: 'Comment épargner avec un petit salaire',
    titreSeo: 'Comment épargner avec un petit salaire : 8 méthodes',
    description:
      "Épargner quand le salaire suffit à peine : commencer petit, épargner en premier, séparer son épargne, utiliser la tontine avec méthode et fixer un objectif précis.",
    intro:
      "Avec un petit salaire, on pense souvent qu'épargner est impossible. Pourtant, ce qui compte au début n'est pas le montant, c'est l'habitude. 5 000 FCFA mis de côté chaque mois font 60 000 FCFA en un an, et surtout un réflexe qui grandira avec vos revenus.",
    sections: [
      {
        titre: '8 méthodes qui marchent avec un petit revenu',
        paragraphes: ['Choisissez-en deux ou trois et tenez-les plusieurs mois avant d’en ajouter :'],
        liste: [
          "Épargner le jour de la paie, avant toute dépense.",
          "Commencer par une somme fixe et petite, que vous êtes certain de tenir.",
          "Garder l'épargne sur un compte séparé de l'argent du quotidien.",
          "Se donner un objectif précis avec un montant et une date (rentrée scolaire, loyer d'avance, fonds d'urgence).",
          "Mettre de côté toute rentrée imprévue : prime, cadeau, remboursement.",
          "Arrondir : chaque fois qu'il reste de la monnaie en fin de semaine, la transférer sur l'épargne.",
          "Repérer une dépense répétée à réduire (taxis courts, crédit de communication, sorties) et épargner la différence.",
          "Participer à une tontine en sachant exactement ce que l'on verse et ce que l'on recevra.",
        ],
      },
      {
        titre: "Fixer un objectif d'épargne",
        paragraphes: [
          "Un objectif clair motive plus qu'une épargne « au cas où ». Divisez le montant visé par le nombre de mois disponibles : pour 120 000 FCFA dans dix mois, il faut 12 000 FCFA par mois.",
          "Dans MyNkap (formule Essentiel), vous créez un objectif d'épargne avec un montant et une date, vous l'alimentez quand vous voulez, et vous voyez la progression.",
        ],
      },
      {
        titre: 'Et si on ne peut vraiment rien mettre de côté ?',
        paragraphes: [
          "Alors la priorité est de savoir où part l'argent. Notez toutes vos dépenses pendant un mois : la plupart des gens trouvent entre 5 et 10 % de dépenses qu'ils réduiraient sans difficulté une fois qu'ils les voient écrites.",
        ],
      },
    ],
    faq: [
      {
        question: "Combien épargner avec 100 000 FCFA par mois ?",
        reponse:
          "Visez 5 000 à 10 000 FCFA au début, puis augmentez dès que le budget le permet. La régularité compte plus que le montant.",
      },
      {
        question: 'La tontine est-elle une bonne façon d’épargner ?',
        reponse:
          "Oui, si vous suivez vos cotisations et votre tour, et si le groupe est fiable. C'est une épargne forcée efficace, mais sans intérêts.",
      },
    ],
    liees: ['fonds-d-urgence', 'gerer-une-tontine', 'faire-un-budget-mensuel'],
    publie: DATE_GUIDES,
  },
  {
    slug: 'suivre-ses-depenses-mobile-money',
    titre: 'Suivre ses dépenses Orange Money et MTN MoMo',
    titreSeo: 'Suivre ses dépenses Orange Money et MTN MoMo',
    description:
      "Avec Mobile Money, l'argent part vite et sans trace claire. Comment suivre ses dépenses Orange Money et MTN MoMo, frais compris, et les regrouper avec la banque et les espèces.",
    intro:
      "Mobile Money a rendu les paiements faciles, et c'est justement le problème : un transfert ici, un paiement là, des frais de retrait, et en fin de mois on ne sait plus où est passé l'argent. Les historiques des opérateurs existent, mais ils ne disent pas à quoi a servi chaque opération.",
    sections: [
      {
        titre: 'Pourquoi les SMS et l’historique ne suffisent pas',
        paragraphes: [
          "L'historique Orange Money ou MTN MoMo indique un montant et un destinataire, pas une catégorie. Un transfert de 10 000 FCFA peut être un loyer partiel, un cadeau ou un remboursement. Et si vous avez deux opérateurs plus des espèces, il faut trois historiques pour voir la situation complète.",
        ],
      },
      {
        titre: 'La méthode',
        paragraphes: ['Trois règles suffisent :'],
        liste: [
          "Noter chaque opération avec sa catégorie au moment où vous la faites, pas en fin de semaine.",
          "Compter les frais de retrait et de transfert comme une dépense à part entière : sur un mois, ils pèsent.",
          "Traiter un transfert entre vos propres comptes (MoMo vers banque, retrait en espèces) comme un mouvement, pas comme une dépense.",
        ],
      },
      {
        titre: 'Réduire les frais Mobile Money',
        paragraphes: [
          "Regroupez les retraits plutôt que d'en faire plusieurs petits, payez directement depuis le compte quand le marchand l'accepte au lieu de retirer, et comparez les grilles de frais de vos opérateurs, qui changent régulièrement.",
        ],
      },
      {
        titre: 'Avec MyNkap',
        paragraphes: [
          "Vous créez un compte par support (Orange Money, MTN MoMo, banque, espèces), vous notez chaque dépense sur le bon compte, et MyNkap tient le solde de chacun et le total. Les transferts entre vos comptes sont enregistrés comme tels et ne faussent pas vos dépenses.",
          "Avec l'application Android, bientôt disponible, vous n'aurez même plus à noter : MyNkap lit les SMS de confirmation de vos opérations et les ajoute lui-même, dans la bonne catégorie.",
        ],
      },
    ],
    faq: [
      {
        question: 'Comment voir toutes mes dépenses Mobile Money du mois ?',
        reponse:
          "L'historique de l'opérateur donne les montants. Pour savoir à quoi ils ont servi, il faut noter la catégorie de chaque opération, dans un carnet ou une application de budget.",
      },
      {
        question: 'Faut-il compter les frais de retrait dans son budget ?',
        reponse: "Oui, dans une catégorie « frais », pour voir ce qu'ils coûtent sur le mois et les réduire.",
      },
    ],
    liees: ['ajout-automatique-depenses-sms', 'faire-un-budget-mensuel', 'application-pour-gerer-son-budget'],
    publie: DATE_GUIDES,
  },
  {
    slug: 'ajout-automatique-depenses-sms',
    titre: 'Noter ses dépenses Mobile Money automatiquement grâce aux SMS',
    titreSeo: 'Dépenses Mobile Money notées automatiquement par SMS',
    description:
      "Chaque opération Orange Money, MTN MoMo, Wave ou bancaire vous envoie un SMS. L'application Android MyNkap s'en sert pour noter la dépense, choisir la catégorie et mettre le solde à jour, sans saisie.",
    intro:
      "La principale raison pour laquelle on abandonne le suivi de son budget, c'est la saisie : noter chaque forfait, chaque transfert, chaque retrait finit par lasser. Pourtant, toutes ces opérations laissent déjà une trace, le SMS de confirmation de votre opérateur ou de votre banque. L'application Android MyNkap, bientôt disponible, lit ces SMS et fait la saisie à votre place.",
    sections: [
      {
        titre: 'Le principe, avec un exemple',
        paragraphes: [
          "Vous achetez un forfait internet de 500 FCFA avec MTN MoMo, et MTN vous envoie un SMS de confirmation. Quand vous ouvrez MyNkap, voici ce qui se passe :",
        ],
        liste: [
          "l'IA de MyNkap lit le SMS et comprend qu'il s'agit d'une dépense de 500 FCFA, payée depuis MTN MoMo, pour de l'internet ;",
          "les 500 FCFA sont retirés de votre compte MTN MoMo dans MyNkap ;",
          "la dépense est rangée dans la catégorie « Connexion internet » ; si vous n'avez pas encore cette catégorie, MyNkap la crée ;",
          "vous recevez une notification qui résume l'opération, pour vérifier d'un coup d'œil.",
        ],
      },
      {
        titre: 'Quelles opérations sont reconnues',
        paragraphes: [
          "Tout ce qui fait sortir ou entrer de l'argent et donne lieu à un SMS : forfaits internet et appels, achat de crédit, paiement chez un marchand, facture, transfert envoyé ou reçu, salaire, paiement par carte bancaire. Les sources sont Orange Money, MTN MoMo, Wave et les autres services Mobile Money, ainsi que les banques qui envoient des SMS.",
          "MyNkap choisit le compte d'après le service qui a envoyé le SMS : un paiement Wave va sur votre compte Wave, un paiement par carte sur votre compte bancaire. Si aucun de vos comptes ne correspond, rien n'est ajouté et MyNkap vous demande de créer le compte.",
        ],
      },
      {
        titre: 'Les retraits et les frais',
        paragraphes: [
          "Un retrait chez un agent n'est pas une dépense : votre argent passe du téléphone à votre poche. MyNkap l'enregistre donc comme un virement de votre compte Mobile Money vers votre compte Espèces, et crée ce compte si vous ne l'avez pas. Vos dépenses du mois restent justes, et quand vous dépensez ce liquide, vous le notez depuis le compte Espèces.",
          "Quand le SMS indique des frais, ils sont notés à part dans « Frais de transaction ». Sur un mois, vous voyez ce que vous coûtent vos retraits et transferts.",
        ],
      },
      {
        titre: 'Ce que MyNkap ne lit pas',
        paragraphes: [
          "Seuls les SMS envoyés par un service (sous un nom comme « OrangeMoney » ou un numéro court) et qui annoncent un montant sont transmis. Les messages de vos proches, envoyés depuis un numéro de téléphone, restent sur votre téléphone, comme les codes de confirmation. Le texte des SMS n'est pas conservé par MyNkap : seule l'opération qui en est tirée est enregistrée.",
          "Les publicités, les offres et les opérations échouées ou en attente sont ignorées. Un même SMS n'est jamais compté deux fois, et seuls les SMS reçus après l'activation sont pris en compte, pour ne pas doubler ce que vous aviez déjà noté.",
        ],
      },
      {
        titre: 'Web ou mobile ?',
        paragraphes: [
          "La version web de MyNkap est disponible dès maintenant sur my-nkap.com, depuis un ordinateur ou le navigateur d'un téléphone : vous y notez vos opérations vous-même. L'application Android, bientôt disponible, ajoute la lecture des SMS, ce qui en fait la version la plus pratique au quotidien. Sur iPhone, Apple ne permet à aucune application de lire les SMS : la saisie reste manuelle.",
        ],
      },
    ],
    faq: [
      {
        question: 'Existe-t-il une application qui note automatiquement les dépenses Mobile Money ?',
        reponse:
          "Oui. L'application Android MyNkap, bientôt disponible, lit les SMS de confirmation d'Orange Money, MTN MoMo, Wave et des banques, et ajoute chaque opération sur le bon compte et dans la bonne catégorie.",
      },
      {
        question: 'MyNkap lit-il tous mes SMS ?',
        reponse:
          "Non. Seuls les SMS de services qui annoncent un montant sont envoyés à MyNkap. Vos messages personnels et vos codes de confirmation ne quittent pas votre téléphone.",
      },
      {
        question: 'Que se passe-t-il pour un retrait chez un agent Mobile Money ?',
        reponse:
          "Le montant passe de votre compte Mobile Money à votre compte Espèces, sans être compté comme une dépense. Les frais de retrait sont notés à part.",
      },
      {
        question: "Est-ce que ça marche sur iPhone ?",
        reponse:
          "Non : iOS interdit aux applications de lire les SMS. Sur iPhone, vous utilisez MyNkap dans le navigateur et notez vos opérations vous-même.",
      },
    ],
    liees: ['suivre-ses-depenses-mobile-money', 'application-pour-gerer-son-budget', 'faire-un-budget-mensuel'],
    publie: '2026-12-20',
  },
  {
    slug: 'gerer-une-tontine',
    titre: 'Tontine : comment suivre ses cotisations et ce qu’on vous doit',
    titreSeo: 'Gérer une tontine : cotisations, tours et suivi',
    description:
      "Bien gérer sa participation à une tontine (njangi) : ce que l'on a versé, ce que l'on doit encore, quand vient son tour, et comment l'intégrer à son budget.",
    intro:
      "La tontine, ou njangi, reste une des façons d'épargner les plus répandues en Afrique centrale. Elle fonctionne sur la confiance et la régularité, mais quand on participe à deux ou trois groupes, il devient difficile de savoir ce que l'on a versé, ce que l'on doit et quand viendra son tour.",
    sections: [
      {
        titre: 'Ce qu’il faut noter pour chaque tontine',
        paragraphes: ['Pour chaque groupe, gardez une trace écrite de :'],
        liste: [
          'le montant de la cotisation et sa fréquence (hebdomadaire, mensuelle) ;',
          "l'ordre des tours et la date de votre tour ;",
          'chaque cotisation versée, avec la date ;',
          'les retards éventuels, les vôtres comme ceux des autres.',
        ],
      },
      {
        titre: 'Intégrer la tontine à son budget',
        paragraphes: [
          "La cotisation est une dépense fixe : elle passe dans le budget avant les dépenses variables. Le jour où vous recevez la cagnotte, décidez à l'avance de son usage. Sinon, elle part en dépenses courantes et l'effort de plusieurs mois disparaît en quelques jours.",
        ],
      },
      {
        titre: 'Les bonnes pratiques',
        paragraphes: [
          "Ne vous engagez pas sur plus de cotisations que votre budget ne peut tenir les mauvais mois. Préférez des groupes où les règles sont écrites. Et si vous organisez une tontine, tenez un registre partagé que chaque membre peut consulter.",
        ],
      },
      {
        titre: 'Suivre ses tontines dans MyNkap',
        paragraphes: [
          "Avec la formule Essentiel, MyNkap garde pour chaque tontine les membres, l'ordre des tours, les cotisations versées et celles qui manquent. Vos cotisations sont déduites de vos comptes comme n'importe quelle dépense, donc votre solde reste juste.",
        ],
      },
    ],
    faq: [
      {
        question: 'Comment fonctionne une tontine ?',
        reponse:
          "Chaque membre verse la même somme à chaque échéance, et à tour de rôle un membre reçoit la totalité. Chacun reçoit autant qu'il a versé sur un cycle complet.",
      },
      {
        question: 'La tontine rapporte-t-elle des intérêts ?',
        reponse:
          "Une tontine simple ne rapporte pas d'intérêts : elle permet de disposer d'une grosse somme plus tôt. Certaines tontines avec enchères ou caisse de prêt fonctionnent autrement.",
      },
    ],
    liees: ['epargner-avec-un-petit-salaire', 'faire-un-budget-mensuel', 'rembourser-ses-dettes'],
    publie: DATE_GUIDES,
  },
  {
    slug: 'rembourser-ses-dettes',
    titre: 'Rembourser ses dettes : méthode boule de neige ou avalanche',
    titreSeo: 'Rembourser ses dettes : boule de neige ou avalanche',
    description:
      "Sortir des dettes avec un plan : lister ce que l'on doit, choisir entre la méthode boule de neige et la méthode avalanche, et ne pas s'endetter à nouveau.",
    intro:
      "Les dettes pèsent sur le budget et sur le moral, qu'il s'agisse d'un crédit bancaire, d'une avance sur salaire ou d'argent emprunté à un proche. La bonne nouvelle : avec un plan écrit, on en sort plus vite qu'en remboursant au hasard.",
    sections: [
      {
        titre: 'Étape 1 : tout lister',
        paragraphes: [
          "Écrivez chaque dette : à qui, combien il reste, le taux s'il y en a un, et la date limite. N'oubliez pas les dettes familiales : elles ne coûtent pas d'intérêts, mais elles coûtent en relations quand elles traînent.",
        ],
      },
      {
        titre: 'Étape 2 : choisir une méthode',
        paragraphes: [
          "La méthode boule de neige rembourse d'abord la plus petite dette, en payant le minimum sur les autres. Chaque dette soldée libère de l'argent pour la suivante, et les premières victoires motivent.",
          "La méthode avalanche rembourse d'abord la dette au taux le plus élevé. Elle coûte moins cher au total, mais les premiers résultats sont plus longs à voir.",
          "Si vos dettes n'ont pas d'intérêts, la boule de neige est presque toujours le meilleur choix.",
        ],
      },
      {
        titre: 'Étape 3 : trouver de l’argent pour rembourser',
        paragraphes: [
          "Faites un budget, repérez deux ou trois catégories à réduire pendant la période de remboursement, et affectez chaque rentrée imprévue aux dettes. Gardez quand même une petite épargne d'urgence, sinon le prochain imprévu créera une nouvelle dette.",
        ],
      },
      {
        titre: 'Suivre ses dettes avec MyNkap',
        paragraphes: [
          "Avec la formule Essentiel, vous enregistrez ce que vous devez et ce qu'on vous doit, chaque remboursement partiel, et vous voyez le reste à payer. Les remboursements sont déduits de vos comptes, donc votre budget en tient compte.",
        ],
      },
    ],
    faq: [
      {
        question: 'Quelle dette rembourser en premier ?',
        reponse:
          "La plus petite si vous avez besoin de motivation (boule de neige), la plus chère en intérêts si vous voulez payer le moins possible au total (avalanche).",
      },
      {
        question: 'Faut-il épargner pendant qu’on rembourse ses dettes ?',
        reponse:
          "Oui, un petit montant pour les urgences. Sans cela, le moindre imprévu oblige à emprunter de nouveau.",
      },
    ],
    liees: ['faire-un-budget-mensuel', 'fonds-d-urgence', 'comment-gerer-ses-finances-personnelles'],
    publie: DATE_GUIDES,
  },
  {
    slug: 'fonds-d-urgence',
    titre: "Fonds d'urgence : combien mettre de côté et où le garder",
    titreSeo: "Fonds d'urgence : combien épargner et où le garder",
    description:
      "Le fonds d'urgence protège contre les imprévus (santé, perte de revenu, réparation). Combien il faut, comment le constituer petit à petit et où le garder en FCFA.",
    intro:
      "Un fonds d'urgence est une somme réservée aux vrais imprévus : maladie, perte d'emploi, réparation indispensable, décès dans la famille. C'est la première épargne à constituer, avant tout projet, parce qu'elle évite de s'endetter au premier coup dur.",
    sections: [
      {
        titre: 'Combien faut-il ?',
        paragraphes: [
          "Le repère habituel est de trois à six mois de dépenses indispensables : loyer, nourriture, transport, santé. Si vos dépenses essentielles sont de 100 000 FCFA par mois, visez 300 000 à 600 000 FCFA.",
          "Ce montant paraît énorme au début. Fixez un premier palier d'un mois de dépenses, puis avancez palier par palier.",
        ],
      },
      {
        titre: 'Comment le constituer',
        paragraphes: [
          "Créez un objectif d'épargne dédié, versez une somme fixe chaque mois le jour de la paie, et ajoutez-y les rentrées imprévues. Quand vous puisez dedans, la priorité suivante est de le reconstituer.",
        ],
      },
      {
        titre: 'Où le garder',
        paragraphes: [
          "L'argent doit être disponible rapidement, mais pas trop facile à dépenser. Un compte séparé de votre compte courant, ou un compte d'épargne bancaire, convient. Évitez de le garder sur le même compte Mobile Money que vos dépenses quotidiennes, et évitez les placements bloqués ou risqués.",
        ],
      },
      {
        titre: "Ce qui n'est pas une urgence",
        paragraphes: [
          "Une promotion, une fête prévue ou un nouveau téléphone ne sont pas des urgences. Pour ces dépenses, créez un objectif d'épargne séparé.",
        ],
      },
    ],
    faq: [
      {
        question: "Quel montant pour un fonds d'urgence ?",
        reponse: "Trois à six mois de dépenses indispensables. Commencez par un mois, puis augmentez.",
      },
      {
        question: "Faut-il rembourser ses dettes ou constituer un fonds d'urgence d'abord ?",
        reponse:
          "Constituez d'abord un petit fonds (un mois de dépenses), puis concentrez-vous sur les dettes, puis complétez le fonds.",
      },
    ],
    liees: ['epargner-avec-un-petit-salaire', 'rembourser-ses-dettes', 'intelligence-financiere'],
    publie: DATE_GUIDES,
  },
  {
    slug: 'application-pour-gerer-son-budget',
    titre: 'Quelle application pour gérer son budget au Cameroun ?',
    titreSeo: 'Application pour gérer son budget au Cameroun',
    description:
      "Les critères pour choisir une application de gestion de budget au Cameroun et en Afrique centrale : FCFA, Mobile Money, espèces, tontines, français et prix.",
    intro:
      "La plupart des applications de budget sont conçues pour l'Europe ou les États-Unis : elles se connectent à des banques qui n'existent pas ici, raisonnent en euros ou en dollars, et ignorent Mobile Money et les espèces. Avant d'en choisir une, vérifiez qu'elle colle à la façon dont l'argent circule vraiment chez vous.",
    sections: [
      {
        titre: 'Les critères qui comptent',
        paragraphes: ['Une application de budget utile en Afrique centrale doit :'],
        liste: [
          'compter en FCFA, sans centimes inutiles ;',
          'gérer plusieurs comptes Mobile Money (Orange Money, MTN MoMo), la banque et les espèces ;',
          'distinguer une dépense d’un transfert entre vos propres comptes ;',
          'permettre des budgets par catégorie, avec des alertes ;',
          'suivre les dettes, l’argent prêté et les tontines ;',
          'être en français, et fonctionner sur un téléphone avec une connexion moyenne ;',
          'avoir un prix payable en Mobile Money, ou une version gratuite utile.',
        ],
      },
      {
        titre: 'Ce que propose MyNkap',
        paragraphes: [
          "MyNkap a été conçu au Cameroun pour ces besoins. La formule gratuite couvre les comptes, les dépenses, les revenus et les budgets par catégorie. La formule Essentiel (2 500 FCFA par mois) ajoute l'épargne par objectifs, les dettes, les tontines et les opérations récurrentes. La formule Premium (5 000 FCFA par mois) ajoute l'analyse détaillée de vos dépenses et l'assistant qui répond à partir de vos chiffres. Le paiement se fait en Mobile Money.",
          "MyNkap existe en version web, disponible dès maintenant sur my-nkap.com, en français et en anglais. L'application Android, bientôt disponible, ajoute la saisie automatique : elle lit les SMS de confirmation d'Orange Money, MTN MoMo, Wave ou de votre banque et enregistre chaque opération à votre place.",
        ],
      },
      {
        titre: 'Carnet, tableur ou application ?',
        paragraphes: [
          "Un carnet marche si vous êtes très régulier, mais il ne calcule rien. Un tableur calcule, mais il est pénible à remplir sur un téléphone. Une application fait les calculs, garde l'historique et vous prévient quand un budget dérape. Le meilleur outil reste celui que vous utiliserez tous les jours.",
        ],
      },
    ],
    faq: [
      {
        question: 'Existe-t-il une application de budget gratuite en FCFA ?',
        reponse:
          "Oui. La formule gratuite de MyNkap permet de suivre ses comptes Mobile Money, bancaires et espèces et de fixer des budgets par catégorie, en FCFA.",
      },
      {
        question: 'Peut-on suivre Orange Money et MTN MoMo dans la même application ?',
        reponse: 'Oui, dans MyNkap chaque support est un compte, et le total est calculé automatiquement.',
      },
    ],
    liees: ['ajout-automatique-depenses-sms', 'suivre-ses-depenses-mobile-money', 'gerer-une-tontine'],
    publie: DATE_GUIDES,
  },
];

export const guideParSlug = (slug: string) => GUIDES.find((g) => g.slug === slug);

export const TITRE_INDEX_GUIDES = 'Guides pour gérer ses finances personnelles';
export const DESCRIPTION_INDEX_GUIDES =
  "Des guides concrets pour gérer son argent en FCFA : budget mensuel, épargne avec un petit salaire, Mobile Money, tontines, dettes, fonds d'urgence et intelligence financière.";

// Données structurées d'un guide : article, fil d'Ariane et questions.
export function donneesStructureesGuide(guide: Guide, siteUrl: string) {
  const url = `${siteUrl}/guide/${guide.slug}`;
  return {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'Article',
        headline: guide.titre,
        description: guide.description,
        inLanguage: 'fr',
        datePublished: guide.publie,
        dateModified: guide.publie,
        mainEntityOfPage: url,
        image: `${siteUrl}/og-image.png`,
        author: { '@type': 'Organization', name: 'MyNkap', url: siteUrl },
        publisher: { '@id': `${siteUrl}/#organisation` },
      },
      {
        '@type': 'BreadcrumbList',
        itemListElement: [
          { '@type': 'ListItem', position: 1, name: 'Accueil', item: siteUrl },
          { '@type': 'ListItem', position: 2, name: 'Guides', item: `${siteUrl}/guides` },
          { '@type': 'ListItem', position: 3, name: guide.titre, item: url },
        ],
      },
      {
        '@type': 'FAQPage',
        mainEntity: guide.faq.map((q) => ({
          '@type': 'Question',
          name: q.question,
          acceptedAnswer: { '@type': 'Answer', text: q.reponse },
        })),
      },
    ],
  };
}

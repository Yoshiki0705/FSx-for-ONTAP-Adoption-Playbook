# Guide de navigation

---

## Conclusion

Il y a trois points d'entrée. **S'il s'agit de votre première visite, commencez par [Partir de votre environnement](#partir-de-votre-environnement)** : choisissez la ligne correspondant à votre configuration et elle vous donne un ordre de lecture.

Sinon, entrez par `playbooks/` lorsque votre question est « à quelle phase en suis-je », et par `domains/` lorsqu'elle est « je dois me documenter sur ce sujet ». Les deux chemins mènent aux mêmes notes. Si plusieurs options sont sur la table et que vous n'arrivez pas à trancher, commencez par `reference/decision-trees/`.

---

## Par où commencer

```mermaid
graph TD
    Q{Que cherchez-vous} --> A[Decider s il faut migrer]
    Q --> B[Savoir comment mener une phase]
    Q --> C[Etudier un point technique]
    Q --> D[Comparer avec d autres options]
    Q --> E[Lire une situation similaire]

    A --> A1[reference/decision-trees/]
    B --> B1[playbooks/01-assess … 06-optimize]
    C --> C1[domains/]
    D --> D1[reference/comparison/]
    E --> E1[case-studies/]
```

---

## Partir de votre environnement

Les branches ci-dessus partent de « que voulez-vous savoir ». Utilisez plutôt ce tableau pour partir de **« compte tenu de ma configuration, que dois-je lire »**. La colonne de gauche décrit votre environnement ; le reste donne un ordre de lecture.

| Votre environnement | À lire d'abord | À lire ensuite |
|---|---|---|
| La source est ONTAP (sur site ou autre cloud) | [Arbre de décision des méthodes de migration](../ja/reference/decision-trees/migration-method.md) (日本語) | [Évaluation](../en/playbooks/01-assess/) → [Conception](../en/playbooks/02-design/) (English) |
| La source est un serveur de fichiers Windows (SMB, conservation des ACL NTFS exigée) | [Arbre de décision des méthodes de migration](../ja/reference/decision-trees/migration-method.md) (日本語) | [Multiprotocole et identité](../en/domains/multiprotocol-identity/) (English) |
| La source est un NAS non ONTAP | [Arbre de décision des méthodes de migration](../ja/reference/decision-trees/migration-method.md) (日本語) | [Évaluation](../en/playbooks/01-assess/) (English) |
| NFS et SMB sur les mêmes données | [Le style de sécurité détermine le modèle de permissions](../en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) (English) | [Sécurité et gouvernance](../en/domains/security-governance/) (English) |
| **Servir en NFS un volume déjà utilisé en SMB** | [Ajouter NFS à un volume déjà servi en SMB ne demande aucun clone](../en/domains/multiprotocol-identity/notes/adding-a-protocol-does-not-need-a-clone.md) (English) | [Le style de sécurité détermine le modèle de permissions](../en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) (English) |
| **Vérifier les permissions côté NFS, ou expliquer un refus** | [La vue des permissions côté NFS ne correspond pas au résultat appliqué](../en/domains/multiprotocol-identity/notes/nfs-side-view-does-not-explain-ntfs-denials.md) (English) | [Le style de sécurité détermine le modèle de permissions](../en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) (English) |
| L'intégration Active Directory est un prérequis | [Multiprotocole et identité](../en/domains/multiprotocol-identity/) (English) | [Conception](../en/playbooks/02-design/) (English) |
| Concevoir la gestion des utilisateurs SMB et l'audit | [Arbre de décision — identité SMB et audit](../en/reference/decision-trees/smb-identity-and-audit.md) (English) | [Multiprotocole et identité](../en/domains/multiprotocol-identity/) (English) |
| SMB a cessé d'être servi sans prévenir | [Un SVM incapable de servir SMB](../en/domains/multiprotocol-identity/notes/smb-service-lost-on-cifs-server-delete.md) (English) | [Arbre de décision — identité SMB et audit](../en/reference/decision-trees/smb-identity-and-audit.md) (English) |
| Activer les journaux d'audit / inventorier les utilisateurs locaux | [L'épuisement de la destination interrompt l'accès](../en/domains/security-governance/notes/audit-log-space-and-client-access.md) (English) | [Aucun attribut de dernière connexion](../en/domains/multiprotocol-identity/notes/local-user-inventory-without-last-logon.md) (English) |
| Nouveau déploiement, rien à migrer | [Conception](../en/playbooks/02-design/) (English) | [Construction](../en/playbooks/04-build/) → [Exploitation](../en/playbooks/05-operate/) (English) |
| **Hésitation entre Amazon EFS et FSx for ONTAP** | [Arbre de décision — quel stockage de fichiers AWS](../ja/reference/decision-trees/file-storage-selection.md) (日本語) | [Comparaison des options de stockage de fichiers](../ja/reference/comparison/file-storage-options.md) (日本語) |
| **Servir du bloc en iSCSI ou NVMe-oF** | [Arbre de décision — protocole bloc et disposition](../ja/reference/decision-trees/block-protocol-and-layout.md) (日本語) | [Stockage bloc](../en/domains/block-storage/) (English) |
| **Hésitation entre le bloc et Amazon EBS** | [Comparaison des options de stockage bloc](../ja/reference/comparison/block-storage-options.md) (日本語) | [Ce qui fait changer la conception avec du bloc partagé](../en/domains/block-storage/notes/when-shared-block-changes-the-design.md) (English) |
| **Comparer le coût avec un parc Amazon EBS existant** | [Ce qui fait qu'Amazon EBS cesse d'être moins cher](../en/domains/block-storage/notes/when-ebs-stops-being-the-cheaper-answer.md) (English) | [Démarrage rapide du stockage bloc](../en/domains/block-storage/quickstart.md) (English) |
| **Analyser des données sur un LUN via des fichiers ou l'API S3 sans toucher à la production** | [Le contenu d'un LUN n'apparaît pas sur les protocoles de fichiers](../en/domains/block-storage/notes/lun-contents-do-not-reach-file-protocols.md) (English) | [Comparaison des voies pour porter du bloc vers des fichiers](../ja/reference/comparison/block-to-file-routes.md) (日本語) |
| **Déplacer un volume vers un autre SVM, ou vérifier si un FlexClone peut l'être** | [`volume rehost` change le SVM propriétaire, pas le contenu](../en/domains/block-storage/notes/volume-rehost-changes-ownership-not-contents.md) (English) | [Comparaison des voies pour porter du bloc vers des fichiers](../ja/reference/comparison/block-to-file-routes.md) (日本語) |
| **Un débit mesuré plus faible que prévu** | [Déterminer ce qu'une valeur de débit a réellement mesuré](../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) | [Comparaison des leviers de débit](../ja/reference/comparison/throughput-levers.md) (日本語) |
| Déjà en production, réglage des performances | [Performance](../en/domains/performance/) (English) | [Optimisation](../en/playbooks/06-optimize/) (English) |
| Déjà en production, révision des coûts | [Coût](../en/domains/cost/) (English) | [Optimisation](../en/playbooks/06-optimize/) (English) |
| **Dimensionner la capacité SSD et le taux de hiérarchisation d'une migration quand la source ne peut pas exécuter l'Inactive Data Reporting (IDR)** | [Sur FSx for ONTAP, l'IDR ne rend compte que des volumes en politique none, et estimation sans IDR côté source](../ja/playbooks/01-assess/notes/tiering-ratio-sizing-without-source-idr.md) (日本語) | [Comparaison des politiques de hiérarchisation](../ja/reference/comparison/tiering-policies.md) (日本語) |
| **Décider comment mettre en place la supervision** | [Arbre de décision — voie de supervision](../ja/reference/decision-trees/observability-route.md) (日本語) | [Observabilité](../en/domains/observability/) (English) |
| **Savoir quoi décider en partant de son secteur d'activité** | [Carte des ressources par secteur — ordre de lecture](../ja/reference/industry-resource-map.md#業種から入ったときの読む順序) (日本語) | [Index par secteur](../ja/reference/industry-resource-map.md#業種別索引) (日本語) |
| **Choisir les notes à lire d'abord en partant de sa charge de travail** | [Carte d'entrée par charge de travail](../en/reference/workload-entry-map.md) (English) | [Points d'entrée par charge de travail](../en/reference/workload-entry-map.md#entry-points-by-workload) (English) |
| **Combiner un produit déjà en place avec FSx for ONTAP** | [Carte des solutions ISV et SaaS par problème](../en/reference/isv-solution-map.md) (English) | [Candidats n'ayant pas atteint le critère d'inclusion](../en/reference/isv-solution-map.md#candidates-that-did-not-meet-the-bar) (English) |
| Vérifier qu'une conception n'atteint pas une limite | [Limites et quotas](../ja/reference/limits/) | [Conception](../en/playbooks/02-design/) (English) |
| Accéder aux données via l'API S3 ou depuis une plateforme d'analyse | [Prérequis de FSx for ONTAP S3 AP](../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語) | [Rédiger la politique de point d'accès](../en/domains/security-governance/notes/access-point-authorization-layers.md) (English) |
| **Exploiter des archives sans suivre où sont conservées les données archivées ni quelles ressources les portent (archiveless)** | [Note sur les usages et intégrations : le processus d'archivage](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語), [Propriétaire, ACL et audit des fichiers ingérés : le processus d'ingestion](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) | [archive-verify-delete (code réutilisable)](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) |
| **Déplacer les fichiers peu consultés vers les classes S3 Glacier et les retirer du volume** | [Usages et intégrations pour le déplacement vers S3 Glacier](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) | [Comparaison des mécanismes de déplacement vers les classes d'archivage](../ja/reference/comparison/archive-tiering-library-options.md) (日本語) |
| **Importer des données S3 dans un volume et vérifier quelles permissions les fichiers reçoivent du répertoire de destination** | [Propriétaire, ACL et audit des fichiers importés](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) (English) | [Usages et intégrations pour le déplacement vers S3 Glacier](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) |
| Héberger des données d'entraînement IA/ML et les brancher par expérience | [Contraintes sur les versions de jeux de données et les branches d'expérience](../ja/domains/data-utilization/notes/dataset-versions-and-experiment-branches.md) (日本語) | [Les trois choses à borner en distribuant des branches](../ja/domains/security-governance/notes/self-service-without-storage-admin.md) (日本語) |

Deux choses à savoir sur les liens ci-dessus.

| Marquage | À quoi s'attendre |
|---|---|
| **(日本語)** / **(English)** | Pas de version française. Le contenu approfondi n'existe qu'en japonais et en anglais. Les URL, les commandes et les termes produit restent indépendants de la langue |
| Liens `reference/`, sans marquage | Rédigés en fichiers bilingues : le japonais et l'anglais partagent les mêmes tableaux, ils sont donc lisibles tels quels |

Les demandes de traduction sont bienvenues via une [Issue](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues).

**Quelle que soit la ligne, n'appliquez pas directement en production ce que vous lisez ici.** Vérifiez le niveau `evidence` de chaque note et suivez la procédure [Avant l'adoption en production](evidence-policy.md#avant-ladoption-en-production).

---

## Axe cycle de vie — `playbooks/`

Le point d'entrée qui suit l'avancement du projet. La sortie de chaque phase est l'entrée de la suivante. Les liens mènent à la version anglaise.

| # | Module | Sortie principale | À lire ensuite |
|---|---|---|---|
| 01 | [Évaluation](../en/playbooks/01-assess/) | Inventaire actuel, liste des contraintes | 02 Conception |
| 02 | [Conception](../en/playbooks/02-design/) | Décisions de configuration, éléments irréversibles arrêtés | 03 Migration |
| 03 | [Migration](../en/playbooks/03-migrate/) | Plan de migration, procédure de basculement, procédure de retour arrière | 04 Construction |
| 04 | [Construction](../en/playbooks/04-build/) | Infrastructure as code, automatisation, vérification après construction | 05 Exploitation |
| 05 | [Exploitation](../en/playbooks/05-operate/) | Conception de la supervision, runbooks | 06 Optimisation |
| 06 | [Optimisation](../en/playbooks/06-optimize/) | Résultats d'amélioration des performances et des coûts | — |

---

## Axe thématique — `domains/`

Le point d'entrée qui part d'un sujet. Référencé à toutes les phases du cycle de vie. Les liens mènent à la version anglaise.

| Module | Question type |
|---|---|
| [Protection des données](../en/domains/data-protection/) | Comment concevoir la politique Snapshot / peut-on réellement restaurer |
| [Valorisation des données](../en/domains/data-utilization/) | L'analytique et l'IA peuvent-elles s'en servir sans multiplier les copies |
| [Sécurité et gouvernance](../en/domains/security-governance/) | Comment concevoir le chiffrement, l'audit et les permissions |
| [Performance](../en/domains/performance/) | Où le débit se décide et où il est partagé |
| [Coût](../en/domains/cost/) | Pourquoi les estimations et les mesures divergent |
| [Multiprotocole et identité](../en/domains/multiprotocol-identity/) | Pourquoi les permissions diffèrent entre NFS et SMB |
| [Stockage bloc](../en/domains/block-storage/) | Ce qui est déjà décidé avant de choisir iSCSI ou NVMe-oF |
| [Observabilité](../en/domains/observability/) | Par quelle voie superviser et où les données peuvent résider |

---

## Référence transversale — `reference/`

Rédigée en fichiers bilingues japonais et anglais.

| Répertoire | Quand l'utiliser |
|---|---|
| [Arbres de décision](../ja/reference/decision-trees/) | Plusieurs options existent et il faut en choisir une |
| [Matrices de comparaison](../ja/reference/comparison/) | Il faut poser les compromis face aux autres options |
| [Limites et quotas](../ja/reference/limits/) | Il faut confirmer qu'une conception n'atteindra pas une limite |
| [Glossaire](../ja/reference/glossary/) | Il faut la définition d'un terme ONTAP ou AWS |

## Animation d'ateliers — `workshop-studio/`

| Répertoire | Quand l'utiliser |
|---|---|
| [`workshop-studio/`](../ja/workshop-studio/) | Durées mesurées et sélection des modules pour tenir un atelier public AWS Workshop Studio dans le temps réellement disponible (日本語) |

---

## Études de cas — `case-studies/`

[Case Studies](../en/case-studies/) rassemble les constats issus du support technique de terrain sous forme de **leçons généralisées**. Aucun nom d'entreprise ou d'organisation, aucun identifiant réel, aucune configuration permettant d'identifier une organisation n'y figure.

Chaque étude de cas suit cette forme.

| Section | Contenu |
|---|---|
| Situation | Secteur et ordre de grandeur uniquement (par ex. industrie manufacturière / plusieurs centaines de To) |
| Problème | Ce qui n'allait pas |
| Options envisagées | Les alternatives écartées, et pourquoi |
| Décision | Ce qui a été choisi et sur quel raisonnement |
| Résultat | Ce qui s'est réellement passé, y compris les écarts par rapport aux attentes |
| Leçon généralisable | La part transposable à d'autres environnements |

---

## Comment lire le niveau de confiance

Le frontmatter de chaque note porte un niveau `evidence`. **Ne citez pas une note sans l'avoir vérifié.**

| Niveau | En une ligne |
|---|---|
| `verified` | Reproduit par l'auteur dans l'environnement indiqué |
| `documented` | Figure dans la documentation officielle |
| `field-observation` | Observé une fois, non reproduit. Non généralisable |
| `hypothesis` | Attente raisonnée, non testée |

Voir la [politique de classification des connaissances](evidence-policy.md) pour le détail.

---

## Idées fausses courantes

| Idée fausse | Réalité |
|---|---|
| `playbooks/` et `domains/` contiennent des informations différentes | Ils référencent les mêmes notes selon deux axes. Ce n'est pas une duplication mais plusieurs chemins d'accès |
| Les chiffres s'appliquent directement à votre environnement | Un chiffre va de pair avec son environnement de mesure. Des conditions différentes exigent une revérification |
| Les études de cas donnent des configurations concrètes | Elles sont volontairement abstraites. Rien qui puisse identifier une organisation n'y figure |
| Les valeurs limites sont toujours à jour | Les entrées de `reference/limits/` portent une date de vérification. Revérifiez tout ce qui porte une date ancienne |

---

## Documents liés

- [Politique de classification des connaissances](evidence-policy.md)
- [CONTRIBUTING.md](../../CONTRIBUTING.md) — conventions de rédaction
- [AGENTS.md](../../AGENTS.md) — conventions pour les agents d'IA
- [llms.txt](../../llms.txt) — carte du dépôt pour les LLM

---

<!-- lang-switcher:start -->
🌐 [日本語](../ja/navigation.md) | [English](../en/navigation.md) | [한국어](../ko/navigation.md) | [简体中文](../zh-CN/navigation.md) | [繁體中文](../zh-TW/navigation.md) | [Français](navigation.md) | [Deutsch](../de/navigation.md) | [Español](../es/navigation.md) | [🏠 Accueil du dépôt](README.md)
<!-- lang-switcher:end -->

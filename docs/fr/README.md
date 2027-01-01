# Amazon FSx for NetApp ONTAP — Adoption Playbook

Un recueil de connaissances pour décider s'il faut adopter FSx for ONTAP, et comment le configurer, y migrer et l'exploiter. Chaque constat indique l'environnement de mesure et son niveau de preuve ([politique de preuves](evidence-policy.md)).

## Public visé

- Architectes qui décident si et comment adopter FSx for ONTAP
- Responsables de mise en œuvre qui planifient migration, construction et mise en production
- Responsables d'exploitation qui gèrent performance, protection, sécurité et coûts après le lancement

## Hors périmètre

Ce dépôt ne remplace pas les travaux ou décisions suivants :

- Élaboration ou négociation de contrats
- Interprétation des licences
- Devis tarifaires ou estimations formelles
- Procédures de migration depuis des services SaaS de partage de fichiers
- Décisions d'adoption ou d'achat propres à un environnement
- Décisions juridiques, réglementaires ou de conformité finales

Ce dépôt couvre des éléments de décision fondés sur des sources publiques, ainsi que des observations et des points de vue de conception du constructeur. Les observations et les points de vue sont écrits séparément des faits documentés.

## État des traductions

![docs](https://img.shields.io/badge/docs-lint%20passing-brightgreen) ![i18n](https://img.shields.io/badge/i18n-Tier%201%3A%208%20languages-blue) ![license](https://img.shields.io/badge/license-MIT-blue) ![region](https://img.shields.io/badge/verified-ap--northeast--1-blue)

Les guides de premier accès Tier 1 sont disponibles en huit langues. Les hubs de modules Tier 2 sont disponibles en japonais et en English. Le corps des `notes/` et `checklists/` est principalement en japonais, avec certaines traductions en English. La version japonaise fait référence pour l'exactitude technique.

## Vérifications avant production

- [Revue avant production](../ja/playbooks/04-build/checklists/pre-production-review.md) (日本語) — réglages irréversibles et contrôles à exercer avant le lancement
- [Le chiffrement au repos est automatique ; les conditions du chiffrement en transit dépendent de la méthode](../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md) (日本語) — limites de responsabilité pour le chiffrement en transit et l'audit

## Démarrer

| Ce que vous voulez faire | Guide | Durée |
|---|---|---|
| Décider si FSx for ONTAP convient à la charge | [Choisir un stockage de fichiers AWS](../ja/reference/decision-trees/file-storage-selection.md) (日本語) | 10 min |
| Comprendre comment parcourir ce dépôt | [Guide de navigation](navigation.md) | 3 min |
| Comprendre les niveaux de confiance | [Politique de niveaux de preuve](evidence-policy.md) | 5 min |

<details>
<summary><strong>Autres points d'entrée</strong></summary>

| Situation | Point d'entrée |
|---|---|
| Choisir une méthode de migration | [Arbre de décision de migration](../ja/reference/decision-trees/migration-method.md) (日本語) |
| Vérifier limites et quotas | [Limites et quotas](../ja/reference/limits/) |
| Comparer les compromis | [Matrices de comparaison](../ja/reference/comparison/) (日本語) |
| Partir d'un secteur | [Carte des ressources par secteur](../ja/reference/industry-resource-map.md#業種から入ったときの読む順序) (日本語) |
| Partir d'une charge de travail | [Carte d'entrée par charge de travail](../en/reference/workload-entry-map.md) (English) |
| Trouver quel dépôt et quel document contiennent une mesure de performance | [Carte des mesures de performance](../en/reference/performance-evidence-map.md) (English) |
| Contribuer | [CONTRIBUTING.md](../../CONTRIBUTING.md) |

</details>

> **Comment lire** : l'arbre de décision du stockage de fichiers permet d'arrêter la lecture dès que FSx for ONTAP ne convient pas.
> Le README de chaque module liste les questions auxquelles il répond et les notes correspondantes. Les questions sans réponse sont marquées `_未追加_` (« pas encore ajouté » en japonais).

<details>
<summary><strong>Parcours par symptôme et contenu disponible</strong></summary>

### Entrer par un symptôme

**Pour quand le point de départ est ce qui se passe plutôt que ce que l'on veut faire.** Consultez [l'index des arbres de décision](../ja/reference/decision-trees/) (日本語) et [l'index des comparaisons](../ja/reference/comparison/) (日本語).

| Ce qui se passe | Où aller |
|---|---|
| **La facture dépasse les prévisions** | [cost-higher-than-expected.md](../ja/reference/decision-trees/cost-higher-than-expected.md) (日本語) — La première bifurcation : facturé sur le provisionné ou sur le consommé |
| **Le débit ne suit pas** | [measured-throughput-triage.md](../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) — Lequel des quatre plafonds a été atteint |
| **Un changement est nécessaire, l'ordre reste flou** | [what-to-change-and-in-what-order.md](../ja/reference/decision-trees/what-to-change-and-in-what-order.md) (日本語) — Par réversibilité, pas par effet attendu |
| **Le modèle a réussi et la configuration reste incomplète** | [where-a-setting-is-created.md](../ja/reference/decision-trees/where-a-setting-is-created.md) (日本語) — Ce que l'API AWS crée et ce qui n'existe que côté ONTAP |
| **Une requête via un point d'accès S3 est refusée** | [access-point-authorization.md](../ja/reference/decision-trees/access-point-authorization.md) (日本語) — Remonter du symptôme à la couche qui a refusé |
| **Trop de moyens pour restreindre l'accès** | [access-restriction-options.md](../ja/reference/comparison/access-restriction-options.md) (日本語) — Ils ne se situent pas dans une seule couche |
| **Une valeur d'inventaire inutilisable pour décider** | [inventory-sources.md](../ja/reference/comparison/inventory-sources.md) (日本語) — Une liste bâtie sur la configuration ne correspond pas au réel |
| **Pas de décision sur l'accès à la configuration ONTAP** | [ontap-configuration-routes.md](../ja/reference/comparison/ontap-configuration-routes.md) (日本語) — Toute route sort de la gestion par modèle |
| **Je veux réduire l'utilisation du volume (déplacer les fichiers rarement consultés vers les classes de stockage S3 Glacier)** | [Archiveless : usages et intégrations du déplacement de fichiers vers les classes de stockage S3 Glacier](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語). Pour l'ingestion depuis S3, voir [propriétaire, ACL et audit des fichiers ingérés](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) (English). Les fichiers retirés ne s'ouvrent plus à leur chemin d'origine : cela ne convient qu'aux données qui peuvent attendre une restauration |

---

### Disponible aujourd'hui

Chaque document traite un seul sujet par fichier et porte toujours **ses sources primaires** ainsi qu'**une procédure de vérification dans votre propre environnement**.
Le corps du texte est pour l'instant en japonais. La liste complète figure dans le README de chaque module, en regard des questions correspondantes — [cycle de vie](../ja/playbooks/) / [thèmes](../ja/domains/) / [référence](../ja/reference/).

</details>

---

<details>
<summary><strong>🗺️ Navigation à deux axes (cliquer pour déplier)</strong></summary>

### Axe cycle de vie — `playbooks/`

L'entrée à privilégier quand la question est « à quelle phase en suis-je ? ».

| # | Module | Question traitée |
|---|---|---|
| 01 | [`01-assess/`](../en/playbooks/01-assess/) | Ce qui existe sur le NAS actuel, et ce qui contraindra la migration |
| 02 | [`02-design/`](../en/playbooks/02-design/) | Quelle configuration, capacité, débit et méthode de protection retenir |
| 03 | [`03-migrate/`](../en/playbooks/03-migrate/) | Quelle méthode employer, comment basculer, comment revenir en arrière |
| 04 | [`04-build/`](../en/playbooks/04-build/) | Comment structurer l'IaC, l'automatisation et des builds reproductibles |
| 05 | [`05-operate/`](../en/playbooks/05-operate/) | Comment mener supervision, capacité, réponse aux incidents et gestion du changement |
| 06 | [`06-optimize/`](../en/playbooks/06-optimize/) | Jusqu'où pousser l'optimisation de la performance et du coût |

### Axe thématique — `domains/`

L'entrée à privilégier quand la question est « je dois creuser ce sujet précis ». Référencé à toutes les phases du cycle de vie.

| Module | Question traitée |
|---|---|
| [`data-protection/`](../en/domains/data-protection/) | Snapshot / SnapMirror / SnapLock / sauvegarde et préparation aux rançongiciels |
| [`data-utilization/`](../en/domains/data-utilization/) | Analytique, IA/RAG, accès via l'API S3 |
| [`security-governance/`](../en/domains/security-governance/) | Chiffrement, audit, conception des droits, approche des charges réglementées |
| [`performance/`](../en/domains/performance/) | Dimensionnement du débit, latence, cache, bande passante partagée |
| [`cost/`](../en/domains/cost/) | Capacité, tiering, et l'écart entre estimations et mesures |
| [`multiprotocol-identity/`](../en/domains/multiprotocol-identity/) | Coexistence NFS / SMB, intégration Active Directory, mappage d'identités |
| [`block-storage/`](../en/domains/block-storage/) | iSCSI / NVMe-oF, disposition des LUN, multipathing, comptage de la capacité |
| [`observability/`](../en/domains/observability/) | Choix de la voie de supervision, Harvest / Prometheus, résidence des données |
| [`client-access/`](../en/domains/client-access/) | Accès depuis un poste Windows, WSL2 ou Mac : voie d'accès, montage, identifiants sur le poste |

### Référence transversale — `reference/`

| Répertoire | Contenu |
|---|---|
| [`decision-trees/`](../ja/reference/decision-trees/) | Organigrammes de choix (méthode de migration, protection, protocole) |
| [`comparison/`](../ja/reference/comparison/) | Matrices de comparaison (compromis énoncés de façon symétrique) |
| [`limits/`](../ja/reference/limits/) | Limites et quotas, avec source et date de vérification |
| [`glossary/`](../ja/reference/glossary/) | Terminologie ONTAP et AWS |

### Animation d'ateliers — `workshop-studio/`

| Répertoire | Contenu |
|---|---|
| [`workshop-studio/`](../ja/workshop-studio/) | Durées mesurées et sélection des modules pour tenir un atelier public AWS Workshop Studio dans le temps réellement disponible (日本語) |

</details>

<details>
<summary><strong>📁 Structure commune des modules (comment étendre)</strong></summary>

Chaque module sous `playbooks/` et `domains/` possède la **même structure interne**. Pour ajouter un module, copiez `_template/`.

```text
docs/<lang>/{playbooks,domains}/<module>/
├── README.md          # Hub du module
├── notes/             # Plus petite unité de connaissance. 1 fichier = 1 sujet
│   └── <slug>.md      # Frontmatter YAML obligatoire
└── checklists/        # Listes de contrôle pour le terrain
    └── <slug>.md
```

Chaque fichier de `notes/` porte ses métadonnées dans un frontmatter YAML, afin que les agents d'IA et les robots d'indexation puissent l'interpréter comme une structure et non comme de la prose.

```yaml
---
title: Diagnostiquer un débit insuffisant lors de la synchronisation initiale SnapMirror
lifecycle: [migrate]          # Étiquette sur l'axe playbooks
domains: [performance]        # Étiquette sur l'axe domains
evidence: verified            # verified | documented | field-observation | hypothesis
verified_on: 2026-08-06       # Obligatoire si evidence: verified
ontap_version: 9.17.1P7D1     # Version lors de la vérification (le cas échéant)
region: ap-northeast-1        # Région de vérification (le cas échéant)
lang: fr
---
```

Les quatre niveaux d'`evidence` permettent au lecteur de juger jusqu'où une note peut être utilisée. Voir la [politique de niveaux de preuve](evidence-policy.md).

</details>

<details>
<summary><strong>📚 Traitement des cas d'usage (politique d'anonymisation)</strong></summary>

`case-studies/` contient des constats issus du support technique sur le terrain, mais **aucune information non publique, sans exception**.

| Non inclus | Écrit à la place |
|---|---|
| Noms d'entreprise, d'organisation, de service | Secteur et ordre de grandeur (ex. industrie manufacturière / plusieurs centaines de To) |
| Noms d'hôtes, IP, identifiants de compte réels | Valeurs fictives (`10.0.x.x`, `123456789012`) |
| Schémas d'architecture tels quels | Configuration abstraite au niveau que le propos exige |
| Noms de personnes ou de relecteurs | Références par rôle (ex. « du point de vue de l'exploitation du stockage ») |
| Numéros de dossier de support, identifiants de tickets internes | « Confirmé auprès de l'éditeur (suivi en cours) » |

Les cas d'usage sont rédigés comme des **enseignements généralisés** : quel était le problème, comment la décision a été prise, quel a été le résultat. Le modèle se trouve dans [`case-studies/_template/`](../ja/case-studies/_template/). Les contrôles avant publication sont automatisés par `make audit`.

</details>

<details>
<summary><strong>🌐 Politique de localisation (8 langues)</strong></summary>

Pour concilier coût de traduction et fraîcheur du contenu, celui-ci est réparti en **trois niveaux**.

| Niveau | Périmètre | Langues |
|---|---|---|
| Tier 1 | `README` racine, guides principaux sous `docs/<lang>/` | Les 8 langues |
| Tier 2 | `README` de chaque module | 日本語 + English |
| Tier 3 | Fichiers de `notes/`, `checklists/` | 日本語 (English facultatif) |

Langues prises en charge : 日本語 / English / 한국어 / 简体中文 / 繁體中文 / Français / Deutsch / Español

Pour le Tier 1, la CI vérifie que **la structure et le nombre de sections concordent entre les langues** (`make i18n-check`). Jamais traduits : chemins de fichiers, commandes, URL de badges, identifiants d'ancres, noms de produits et termes techniques (ONTAP, SnapMirror, FlexCache, SnapLock, S3 Access Point, etc.).

</details>

<details>
<summary><strong>🤖 Pour les agents d'IA et les robots d'indexation</strong></summary>

Ce dépôt suppose des lecteurs humains autant que des lecteurs machines.

| Fichier | Rôle |
|---|---|
| [`llms.txt`](../../llms.txt) | Carte du dépôt destinée aux LLM (convention [llmstxt.org](https://llmstxt.org/)) |
| [`AGENTS.md`](../../AGENTS.md) | Conventions, interdits et étapes de vérification pour les agents de codage |
| Frontmatter des `notes/*.md` | Métadonnées lisibles par machine (cycle de vie / thème / niveau de preuve / date de vérification) |
| [`reference/limits/`](../ja/reference/limits/) | Limites structurées avec source et date de vérification |

**Avertissement pour toute citation** : les notes marquées `evidence: hypothesis` ou `field-observation` ne sont pas des faits vérifiés. Vérifiez toujours le champ `evidence` du frontmatter.

</details>

<details>
<summary><strong>🔧 Contribution et vérification locale</strong></summary>

```bash
make help          # Lister les cibles disponibles
make lint          # Lint Markdown + validation du schéma de frontmatter
make i18n-check    # Contrôle de parité entre langues pour le Tier 1
make audit         # Contrôles avant publication (nommage / neutralité / données personnelles / identifiants internes)
make links         # Contrôle des liens rompus
make all           # Tout ce qui précède
```

Les Issues et Pull Requests sont bienvenues. Voir [CONTRIBUTING.md](../../CONTRIBUTING.md) pour les conventions de rédaction et la [politique de niveaux de preuve](evidence-policy.md) pour les critères de classement.

</details>

---

## Dépôts liés

Ce dépôt est le **Hub** ; les dépôts du tableau ci-dessous sont des **Spokes** (dépôts liés). **Le Hub consigne quelle configuration choisir, ce qui est irréversible et dans quelles conditions chaque valeur a été mesurée. Un Spoke contient les modèles, les scripts, les mesures brutes et les étapes de déploiement.** Ce partage existe parce qu'un même fait présent à deux endroits finit par être obsolète à l'un des deux.

**Une fois que vous avez décidé d'utiliser FSx for ONTAP et que vous passez à la construction, lisez le Spoke.** Pour vérifier qu'une configuration convient avant de la construire, revenez au Hub. Le tableau ci-dessous oriente vers un Spoke selon votre situation.

**Lisez le code vers lequel vous êtes envoyé, et figez le commit, avant de le déployer.** Chaque Spoke évolue à son propre rythme et le Hub n'en garantit pas le contenu. Les liens du Hub pointent vers la branche par défaut (`main`) ; ce que vous lisez peut donc différer de ce que vous déployez plus tard. Lisez vous-même les modèles et le code Lambda, choisissez le commit à déployer et récupérez ce même commit. Les modèles d'un Spoke créent des ressources (éventuellement des rôles IAM) avec les droits du compte dans lequel vous les déployez ; vérifiez ce qu'ils créent avant le déploiement. Pour un Spoke qui utilise des images de conteneur, suivez ses étapes et vérifiez l'origine de l'image.

**La seule vérification du Hub porte sur la présence d'une affirmation citée dans sa source.** Les affirmations que le Hub cite d'un Spoke figurent dans l'[index des citations](../ja/reference/cross-repo-index.md) (日本語) ; la vérification cherche, dans le fichier cité, une chaîne qui caractérise la phrase citée. Elle n'établit ni que le code cité est sûr, ni qu'il est correct, ni qu'il est déployable.

| Votre situation | Spoke à lire | Ce que contient le Spoke |
|---|---|---|
| **La source de vérité est Amazon S3, usage principalement en lecture** | [S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) | Un arbre de décision pour savoir s'il faut adopter cette forme, **les mesures des protocoles de fichiers** que cite l'essentiel du contenu de performance du Hub, et des mesures de bloc (iSCSI / NVMe/TCP) et de S3 Access Points ([index des citations](../ja/reference/cross-repo-index.md) (日本語)) |
| **Exposer les données via un point d'accès S3 et les traiter en serverless** | [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) | Des implémentations de modèles de traitement, des modèles d'exploitation du système de fichiers et des mesures de latence via S3 Access Points. Le nombre de modèles est celui indiqué par son README. Le code réutilisable pour Archiveless (déplacer des fichiers vers les classes de stockage S3 Glacier, vérifier les copies et supprimer les originaux après approbation, et ingérer des objets S3 dans le volume) est [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete). Avant de l'utiliser, vérifiez dans la [note sur les usages et intégrations](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) du Hub qu'il convient à vos données |
| **Alimenter une chaîne IA / RAG en respectant les permissions d'origine** | [FSx-for-ONTAP-Agentic-Access-Aware-RAG](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG) | Une implémentation sur Amazon Bedrock et AWS CDK. **Les permissions sont reconstruites dans un index distinct et évaluées à la recherche** |
| **Agréger des données edge / IoT dispersées avant analyse** | [ONTAP-Edge-to-Cloud-AI](https://github.com/Yoshiki0705/ONTAP-Edge-to-Cloud-AI) | Agrégation dans ONTAP, puis Bedrock / Athena / SageMaker via des points d'accès S3. **Il ne couvre que ce qui est propre à l'IoT ; pour la couche de stockage, il renvoie aux documents du Hub.** |
| **À quelle couche placer la défense contre les rançongiciels** | [FSx-for-ONTAP-Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns) | ONTAP ARP, réponse pilotée par les événements via FPolicy, paramètres d'immuabilité avec SnapLock et Tamperproof Snapshot, coffre logiquement isolé d'AWS Backup, procédures de restauration avec FlexClone et SnapMirror, et intégrations tierces |
| **La route de supervision est choisie** | [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations) | Transfert des journaux d'audit, des événements EMS et des opérations de fichiers FPolicy vers des plateformes de supervision, métriques et alertes, et mesures de lecture S3 Access Points par niveau de stockage |
| **Poser les données sur une plateforme analytique** | [FSx-for-ONTAP-Lakehouse-Integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations) | Intégrations Databricks / Snowflake / Athena / Glue / EMR |
| **Migrer depuis VMware** | [VMware-Migration-EC2-ONTAP](https://github.com/Yoshiki0705/VMware-Migration-EC2-ONTAP) | Migration vers Amazon EC2 avec FSx for ONTAP |
| **L'utiliser comme datastore pour des conteneurs ECS / EKS** | [FSx-for-ONTAP-Container-Datastore-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns) | Cinq configurations avec des modèles CloudFormation : montages NFS/SMB sur ECS on EC2, volumes persistants NetApp Trident sur EKS on EC2 et S3 Access Points depuis Fargate. **Les connaissances générales sur ONTAP, comme le choix du pilote et le plafond du nombre de volumes, renvoient aux documents du Hub.** |
| **Moderniser une application en gardant ses données sur FSx for ONTAP** | [FSx-for-ONTAP-App-Modernization-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-App-Modernization-Patterns) | Modèles pour moderniser des applications existantes tout en gardant leurs données sur FSx for ONTAP (périmètre indépendant du langage). L'exemple actuellement confirmé sur un environnement réel est une tranche .NET (.NET Framework sous Windows vers .NET sous Linux, en partie serverless), avec les procédures et les modèles CloudFormation |
| **Utiliser les S3 Access Points de FSx for ONTAP depuis des outils clients (AWS CLI, rclone, Mountpoint for Amazon S3, clients MCP et autres)** | [FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns) | Étapes de configuration par outil, listes de contrôle manuelles, matrice de compatibilité et relevés de mesures. **Pour l'instant, un squelette non testé : aucune mesure.** Les spécifications et limites de S3 Access Points renvoient aux documents du Hub. |

**Lorsque l'ordre de deux étapes compte, les arbres de décision l'indiquent.** L'[arbre de décision du stockage de fichiers](../ja/reference/decision-trees/file-storage-selection.md#この決定木が送り出す先) (日本語) ne couvre rien au-delà de la terminaison 5 et indique l'ordre du passage à l'arbre de décision d'un Spoke. L'[arbre de décision du datastore de conteneurs](../en/reference/decision-trees/container-datastore-selection.md) (English) passe de même la main au Spoke qui contient les cinq configurations, une fois l'environnement d'exécution et le pilote choisis.

---

## Avertissement

Ce dépôt rassemble du matériel technique personnel et ne représente pas la position officielle d'un employeur.
Les propos relatifs à la gouvernance ou aux charges réglementées sont des **considérations de conception d'ordre général**, non des avis juridiques ou de conformité. Les valeurs de référence sont des mesures issues de l'environnement de vérification indiqué ; elles ne garantissent ni les limites générales du service ni une reproduction en production.

La version japonaise de ce dépôt fait référence pour l'exactitude technique. Les autres langues sont des traductions assistées par machine qui n'ont pas été relues par des locuteurs natifs avant publication ; en cas de divergence, la version japonaise prévaut. Les corrections sont bienvenues via une [Issue](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues).

## Licence

MIT — [LICENSE](../../LICENSE)

---

<!-- lang-switcher:start -->
🌐 [日本語](../../README.md) | [English](../en/README.md) | [한국어](../ko/README.md) | [简体中文](../zh-CN/README.md) | [繁體中文](../zh-TW/README.md) | [Français](README.md) | [Deutsch](../de/README.md) | [Español](../es/README.md)
<!-- lang-switcher:end -->

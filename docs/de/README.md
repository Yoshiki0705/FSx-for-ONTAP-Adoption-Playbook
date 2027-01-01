# Amazon FSx for NetApp ONTAP — Adoption Playbook

Eine Wissenssammlung, um zu entscheiden, ob FSx for ONTAP eingeführt wird und wie man es konfiguriert, dorthin migriert und betreibt. Jede Erkenntnis nennt die Umgebung, in der gemessen wurde, und ihre Evidenzstufe ([Evidenzrichtlinie](evidence-policy.md)).

## Zielgruppe

- Architekten, die über Einführung und Konfiguration von FSx for ONTAP entscheiden
- Umsetzungsverantwortliche, die Migration, Aufbau und Produktionsfreigabe planen
- Betriebsverantwortliche, die danach Performance, Schutz, Sicherheit und Kosten verwalten

## Nicht abgedeckt

Dieses Repository ersetzt nicht:

- Vertragsgestaltung oder Vertragsverhandlungen
- Auslegung von Lizenzbedingungen
- Preisangebote oder formale Kostenvoranschläge
- Migrationsanleitungen von SaaS-Dateifreigabediensten
- Umgebungsbezogene Einführungs- oder Beschaffungsentscheidungen
- Abschließende rechtliche, Compliance- oder Regulierungsentscheidungen

Dieses Repository behandelt Entscheidungsgrundlagen aus öffentlichen Quellen sowie Beobachtungen und Entwurfssichten des Autors. Beobachtungen und Sichten werden getrennt von dokumentierten Fakten aufgeführt.

## Übersetzungsstatus

![docs](https://img.shields.io/badge/docs-lint%20passing-brightgreen) ![i18n](https://img.shields.io/badge/i18n-Tier%201%3A%208%20languages-blue) ![license](https://img.shields.io/badge/license-MIT-blue) ![region](https://img.shields.io/badge/verified-ap--northeast--1-blue)

Tier-1-Einstiegsinformationen gibt es in acht Sprachen. Tier-2-Modul-Hubs gibt es auf Japanisch und English. Die Texte in `notes/` und `checklists/` sind überwiegend japanisch; ausgewählte Inhalte liegen auf English vor. Für die technische Richtigkeit ist die japanische Version maßgeblich.

## Prüfung vor Produktion

- [Prüfung vor der Produktionsfreigabe](../ja/playbooks/04-build/checklists/pre-production-review.md) (日本語) — irreversible Einstellungen und vor dem Start auszuführende Prüfungen
- [Verschlüsselung im Ruhezustand ist automatisch; die Bedingungen während der Übertragung unterscheiden sich je nach Methode](../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md) (日本語) — Verantwortungsgrenzen für Transportverschlüsselung und Audit

## Erste Schritte

| Was Sie vorhaben | Leitfaden | Dauer |
|---|---|---|
| Entscheiden, ob FSx for ONTAP zur Arbeitslast passt | [AWS-Dateispeicher auswählen](../ja/reference/decision-trees/file-storage-selection.md) (日本語) | 10 Min. |
| Verstehen, wie man dieses Repository durchsucht | [Navigationsleitfaden](navigation.md) | 3 Min. |
| Vertrauensstufen verstehen | [Evidenzrichtlinie](evidence-policy.md) | 5 Min. |

<details>
<summary><strong>Weitere Einstiegspunkte</strong></summary>

| Situation | Einstiegspunkt |
|---|---|
| Migrationsmethode auswählen | [Entscheidungsbaum zur Migration](../ja/reference/decision-trees/migration-method.md) (日本語) |
| Grenzwerte und Kontingente prüfen | [Grenzwerte und Kontingente](../ja/reference/limits/) |
| Abwägungen vergleichen | [Vergleichsmatrizen](../ja/reference/comparison/) (日本語) |
| Von einer Branche ausgehen | [Branchen-Ressourcenkarte](../ja/reference/industry-resource-map.md#業種から入ったときの読む順序) (日本語) |
| Von einer Arbeitslast ausgehen | [Einstiegskarte nach Arbeitslast](../en/reference/workload-entry-map.md) (English) |
| Herausfinden, welches Repository und welches Dokument eine Performance-Messung enthalten | [Karte der Performance-Messungen](../en/reference/performance-evidence-map.md) (English) |
| Wissen beitragen | [CONTRIBUTING.md](../../CONTRIBUTING.md) |

</details>

> **Lesehinweis**: Der Entscheidungsbaum für Dateispeicher erlaubt es, das Lesen abzubrechen, sobald FSx for ONTAP nicht passt.
> Die README jedes Moduls listet die Fragen, die es beantwortet, und die zugehörigen Notizen auf. Fragen ohne Antwort sind mit `_未追加_` (Japanisch für „noch nicht hinzugefügt“) markiert.

<details>
<summary><strong>Symptombasierte Wege und verfügbare Inhalte</strong></summary>

### Einstieg über ein Symptom

**Für den Fall, dass der Ausgangspunkt das Geschehen ist und nicht das Vorhaben.** Nutzen Sie den [Index der Entscheidungsbäume](../ja/reference/decision-trees/) (日本語) und den [Index der Vergleiche](../ja/reference/comparison/) (日本語).

| Was geschieht | Wohin |
|---|---|
| **Die Rechnung liegt über der Erwartung** | [cost-higher-than-expected.md](../ja/reference/decision-trees/cost-higher-than-expected.md) (日本語) — Erste Verzweigung: nach Bereitgestelltem oder nach Verbrauch abgerechnet |
| **Der Durchsatz bleibt aus** | [measured-throughput-triage.md](../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) — Welche der vier Obergrenzen erreicht wurde |
| **Eine Änderung steht an, die Reihenfolge ist offen** | [what-to-change-and-in-what-order.md](../ja/reference/decision-trees/what-to-change-and-in-what-order.md) (日本語) — Nach Umkehrbarkeit, nicht nach erwarteter Wirkung |
| **Die Vorlage war erfolgreich und die Konfiguration ist unvollständig** | [where-a-setting-is-created.md](../ja/reference/decision-trees/where-a-setting-is-created.md) (日本語) — Was die AWS-API anlegt und was nur auf der ONTAP-Seite existiert |
| **Eine Anfrage über einen S3-Zugriffspunkt wird abgewiesen** | [access-point-authorization.md](../ja/reference/decision-trees/access-point-authorization.md) (日本語) — Vom Symptom zurück zur ablehnenden Schicht |
| **Zu viele Mittel, den Zugriff einzuschränken** | [access-restriction-options.md](../ja/reference/comparison/access-restriction-options.md) (日本語) — Sie liegen nicht in einer Schicht |
| **Ein Inventarwert taugt nicht zur Entscheidung** | [inventory-sources.md](../ja/reference/comparison/inventory-sources.md) (日本語) — Eine aus der Konfiguration gebaute Liste trifft die Realität nicht |
| **Keine Entscheidung, wie die ONTAP-Seite erreicht wird** | [ontap-configuration-routes.md](../ja/reference/comparison/ontap-configuration-routes.md) (日本語) — Jede Route verlässt die Vorlagenverwaltung |
| **Ich will die Volume-Belegung senken (selten genutzte Dateien in S3-Glacier-Speicherklassen verschieben)** | [Archiveless: Einsatzfälle und Anbindungen für das Verschieben von Dateien in S3-Glacier-Speicherklassen](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語). Für das Einlesen aus S3 siehe [Eigentümer, ACL und Audit eingelesener Dateien](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) (English). Entfernte Dateien lassen sich unter ihrem ursprünglichen Pfad nicht mehr öffnen; das passt nur für Daten, die auf eine Wiederherstellung warten können |

---

### Heute verfügbar

Jedes Dokument behandelt ein Thema pro Datei und führt stets **seine Primärquellen** sowie **ein Verfahren zur Prüfung in der eigenen Umgebung** mit.
Der Text liegt derzeit auf Japanisch vor. Die vollständige Liste steht im README jedes Moduls neben den jeweiligen Fragen — [Lifecycle](../ja/playbooks/) / [Themen](../ja/domains/) / [Referenz](../ja/reference/).

</details>

---

<details>
<summary><strong>🗺️ Navigation über zwei Achsen (zum Aufklappen klicken)</strong></summary>

### Lebenszyklus-Achse — `playbooks/`

Der Einstieg, wenn die Frage lautet: „In welcher Phase befinde ich mich gerade?"

| # | Modul | Behandelte Frage |
|---|---|---|
| 01 | [`01-assess/`](../en/playbooks/01-assess/) | Was liegt auf dem aktuellen NAS, und was schränkt die Migration ein |
| 02 | [`02-design/`](../en/playbooks/02-design/) | Welche Konfiguration, Kapazität, Durchsatz und Schutzmethode gewählt werden |
| 03 | [`03-migrate/`](../en/playbooks/03-migrate/) | Welche Methode, wie umgeschaltet und wie zurückgerollt wird |
| 04 | [`04-build/`](../en/playbooks/04-build/) | Wie IaC, Automatisierung und reproduzierbare Builds aufgebaut werden |
| 05 | [`05-operate/`](../en/playbooks/05-operate/) | Wie Monitoring, Kapazität, Incident Response und Change Management laufen |
| 06 | [`06-optimize/`](../en/playbooks/06-optimize/) | Wie weit Performance und Kosten optimiert werden |

### Themen-Achse — `domains/`

Der Einstieg, wenn die Frage lautet: „Ich muss dieses konkrete Thema recherchieren." Wird über alle Lebenszyklusphasen hinweg referenziert.

| Modul | Behandelte Frage |
|---|---|
| [`data-protection/`](../en/domains/data-protection/) | Snapshot / SnapMirror / SnapLock / Backup und Ransomware-Vorsorge |
| [`data-utilization/`](../en/domains/data-utilization/) | Analytik, KI/RAG, Zugriff über die S3-API |
| [`security-governance/`](../en/domains/security-governance/) | Verschlüsselung, Audit, Berechtigungsdesign, Umgang mit regulierten Workloads |
| [`performance/`](../en/domains/performance/) | Durchsatzdesign, Latenz, Caching, geteilte Bandbreite |
| [`cost/`](../en/domains/cost/) | Kapazität, Tiering und die Lücke zwischen Schätzung und Messung |
| [`multiprotocol-identity/`](../en/domains/multiprotocol-identity/) | NFS- / SMB-Koexistenz, Active-Directory-Integration, ID-Mapping |
| [`block-storage/`](../en/domains/block-storage/) | iSCSI / NVMe-oF, LUN-Layout, Multipathing, Kapazitätsberechnung |
| [`observability/`](../en/domains/observability/) | Wahl des Monitoring-Wegs, Harvest / Prometheus, Datenresidenz |
| [`client-access/`](../en/domains/client-access/) | Zugriff von einem Windows-, WSL2- oder Mac-Endgerät: Zugangsweg, Mounten, Anmeldedaten auf dem Gerät |

### Übergreifende Referenz — `reference/`

| Verzeichnis | Inhalt |
|---|---|
| [`decision-trees/`](../ja/reference/decision-trees/) | Auswahl-Flussdiagramme (Migrationsmethode, Schutzmethode, Protokoll) |
| [`comparison/`](../ja/reference/comparison/) | Vergleichsmatrizen (Abwägungen symmetrisch dargestellt) |
| [`limits/`](../ja/reference/limits/) | Grenzwerte und Quotas mit Quelle und Prüfdatum |
| [`glossary/`](../ja/reference/glossary/) | ONTAP- und AWS-Terminologie |

### Durchführung von Hands-on-Workshops — `workshop-studio/`

| Verzeichnis | Inhalt |
|---|---|
| [`workshop-studio/`](../ja/workshop-studio/) | Gemessene Laufzeiten und Modulauswahl, um einen öffentlichen AWS-Workshop-Studio-Workshop in die real verfügbare Zeit zu bringen (日本語) |

</details>

<details>
<summary><strong>📁 Gemeinsame Modulstruktur (wie erweitert wird)</strong></summary>

Jedes Modul unter `playbooks/` und `domains/` hat die **gleiche innere Struktur**. Zum Anlegen eines neuen Moduls `_template/` kopieren.

```text
docs/<lang>/{playbooks,domains}/<module>/
├── README.md          # Modul-Hub
├── notes/             # Kleinste Wissenseinheit. 1 Datei = 1 Thema
│   └── <slug>.md      # YAML-Frontmatter erforderlich
└── checklists/        # Checklisten für den Feldeinsatz
    └── <slug>.md
```

Jede Datei unter `notes/` trägt ihre Metadaten im YAML-Frontmatter, damit KI-Agenten und Web-Crawler sie als Struktur und nicht als Prosa auswerten können.

```yaml
---
title: Eingrenzung bei zu niedrigem Durchsatz während der SnapMirror-Erstsynchronisation
lifecycle: [migrate]          # Tag auf der playbooks-Achse
domains: [performance]        # Tag auf der domains-Achse
evidence: verified            # verified | documented | field-observation | hypothesis
verified_on: 2026-08-06       # Pflicht bei evidence: verified
ontap_version: 9.17.1P7D1     # Version zum Prüfzeitpunkt (sofern relevant)
region: ap-northeast-1        # Prüfregion (sofern relevant)
lang: de
---
```

Die vier `evidence`-Stufen erlauben es Lesern zu beurteilen, wie weit eine Notiz belastbar ist. Siehe [Evidenz-Richtlinie](evidence-policy.md).

</details>

<details>
<summary><strong>📚 Umgang mit Fallbeispielen (Anonymisierungsrichtlinie)</strong></summary>

`case-studies/` enthält Erkenntnisse aus der technischen Unterstützung im Feld, aber **keinerlei nicht öffentliche Informationen**.

| Nicht enthalten | Stattdessen geschrieben |
|---|---|
| Firmen-, Organisations- oder Abteilungsnamen | Branche und Größenordnung (z. B. Fertigung / mehrere hundert TB) |
| Echte Hostnamen, IPs, Konto-IDs | Platzhalter (`10.0.x.x`, `123456789012`) |
| Architekturdiagramme im Original | Konfiguration so weit abstrahiert, wie es die Aussage erfordert |
| Personen- oder Prüfernamen | Rollenbezogene Angaben (z. B. „aus Sicht des Storage-Betriebs") |
| Support-Fallnummern, interne Ticket-IDs | „Beim Hersteller bestätigt (in Nachverfolgung)" |

Fallbeispiele werden als **verallgemeinerte Lehren** verfasst: was das Problem war, wie entschieden wurde, was dabei herauskam. Die Vorlage liegt in [`case-studies/_template/`](../ja/case-studies/_template/). Die Prüfungen vor Veröffentlichung sind über `make audit` automatisiert.

</details>

<details>
<summary><strong>🌐 Lokalisierungsrichtlinie (8 Sprachen)</strong></summary>

Um Übersetzungsaufwand und Aktualität in Balance zu halten, ist der Inhalt in **drei Stufen** geteilt.

| Stufe | Umfang | Sprachen |
|---|---|---|
| Tier 1 | Wurzel-`README`, Hauptleitfäden unter `docs/<lang>/` | Alle 8 Sprachen |
| Tier 2 | `README` je Modul | 日本語 + English |
| Tier 3 | Einzelne Dateien unter `notes/`, `checklists/` | 日本語 (English optional) |

Unterstützt: 日本語 / English / 한국어 / 简体中文 / 繁體中文 / Français / Deutsch / Español

Für Tier 1 prüft die CI, dass **Abschnittsstruktur und -anzahl über die Sprachen hinweg übereinstimmen** (`make i18n-check`). Nie übersetzt: Dateipfade, Befehle, Badge-URLs, Anker-IDs sowie Produkt- und Fachbegriffe (ONTAP, SnapMirror, FlexCache, SnapLock, S3 Access Point und ähnliche).

</details>

<details>
<summary><strong>🤖 Für KI-Agenten und Crawler</strong></summary>

Dieses Repository setzt menschliche und maschinelle Leser gleichermaßen voraus.

| Datei | Zweck |
|---|---|
| [`llms.txt`](../../llms.txt) | Repository-Karte für LLMs (Konvention nach [llmstxt.org](https://llmstxt.org/)) |
| [`AGENTS.md`](../../AGENTS.md) | Konventionen, Verbote und Prüfschritte für Coding-Agenten |
| Frontmatter in `notes/*.md` | Maschinenlesbare Metadaten (Lebenszyklus / Thema / Evidenzstufe / Prüfdatum) |
| [`reference/limits/`](../ja/reference/limits/) | Grenzwerte strukturiert mit Quelle und Prüfdatum |

**Hinweis für alle, die dieses Material zitieren**: Notizen mit `evidence: hypothesis` oder `field-observation` sind keine verifizierten Fakten. Prüfen Sie stets das Feld `evidence` im Frontmatter.

</details>

<details>
<summary><strong>🔧 Mitwirken und lokale Prüfung</strong></summary>

```bash
make help          # Verfügbare Targets auflisten
make lint          # Markdown-Lint + Validierung des Frontmatter-Schemas
make i18n-check    # Paritätsprüfung über Sprachen für Tier 1
make audit         # Prüfungen vor Veröffentlichung (Benennung / Neutralität / personenbezogene Daten / interne IDs)
make links         # Prüfung auf defekte Links
make all           # Alles Vorgenannte
```

Issues und Pull Requests sind willkommen. Konventionen zum Verfassen in [CONTRIBUTING.md](../../CONTRIBUTING.md), Einstufungskriterien in der [Evidenz-Richtlinie](evidence-policy.md).

</details>

---

## Verwandte Repositories

Dieses Repository ist der **Hub**; die Repositories in der Tabelle unten sind **Spokes** (verwandte Repositories). **Der Hub hält fest, welche Konfiguration man wählt, was sich nicht rückgängig machen lässt und unter welchen Bedingungen jeder Wert gemessen wurde. Ein Spoke enthält Vorlagen, Skripte, Rohmessdaten und Bereitstellungsschritte.** Diese Aufteilung besteht, weil dieselbe Aussage an zwei Stellen an einer von beiden veraltet.

**Haben Sie sich für FSx for ONTAP entschieden und bauen es auf, lesen Sie den Spoke.** Wenn Sie vor dem Aufbau prüfen wollen, ob eine Konfiguration die richtige ist, kehren Sie zum Hub zurück. Die Tabelle unten wählt anhand Ihrer Situation einen Spoke aus.

**Lesen Sie den Code, zu dem Sie geschickt werden, und legen Sie den Commit fest, bevor Sie ihn bereitstellen.** Jeder Spoke ändert sich nach eigenem Zeitplan, und der Hub steht nicht für dessen Inhalt ein. Links vom Hub zeigen auf den Standardbranch (`main`); was Sie lesen, kann sich also von dem unterscheiden, was Sie später bereitstellen. Lesen Sie die Vorlagen und den Lambda-Code selbst, wählen Sie den Commit für die Bereitstellung und holen Sie genau diesen Commit. Die Vorlagen eines Spokes erstellen Ressourcen (möglicherweise auch IAM-Rollen) mit den Berechtigungen des Kontos, in dem Sie sie bereitstellen; prüfen Sie vor der Bereitstellung, was sie erstellen. Bei einem Spoke mit Container-Images folgen Sie dessen Schritten und prüfen Sie die Herkunft des Images.

**Der Hub prüft nur, ob eine zitierte Aussage in ihrer Quelle noch vorkommt.** Aussagen, die der Hub aus einem Spoke zitiert, stehen im [Zitatindex](../ja/reference/cross-repo-index.md) (日本語); geprüft wird, ob eine für den zitierten Satz kennzeichnende Zeichenfolge noch in der zitierten Datei steht. Ob der zitierte Code sicher, korrekt oder bereitstellbar ist, wird damit nicht festgestellt.

| Ihre Situation | Zu lesender Spoke | Was der Spoke enthält |
|---|---|---|
| **Die Quelle der Wahrheit ist Amazon S3, Nutzung überwiegend lesend** | [S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) | Ein Entscheidungsbaum, ob diese Form infrage kommt, **die Messungen der Dateiprotokolle**, die der Großteil der Leistungsinhalte im Hub zitiert, sowie Messungen für Block (iSCSI / NVMe/TCP) und S3 Access Points ([Zitatindex](../ja/reference/cross-repo-index.md) (日本語)) |
| **Daten über einen S3-Zugriffspunkt bereitstellen und serverlos verarbeiten** | [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) | Implementierungen von Verarbeitungsmustern, Betriebsmuster für das Dateisystem und Latenzmessungen über S3 Access Points. Die Anzahl der Muster steht in der README des Spokes. Der wiederverwendbare Code für Archiveless (Dateien in S3-Glacier-Speicherklassen verschieben, die Kopien prüfen und die Originale nach Freigabe entfernen sowie S3-Objekte in das Volume einlesen) ist [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete). Prüfen Sie vor der Nutzung in der [Notiz zu Einsatzfällen und Anbindungen](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) des Hubs, ob er zu Ihren Daten passt |
| **Eine KI- oder RAG-Pipeline speisen und die ursprünglichen Berechtigungen wahren** | [FSx-for-ONTAP-Agentic-Access-Aware-RAG](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG) | Eine Implementierung auf Amazon Bedrock und AWS CDK. **Berechtigungen werden in einem separaten Index neu aufgebaut und beim Abruf ausgewertet** |
| **Verstreute Edge- oder IoT-Daten vor der Analyse zusammenführen** | [ONTAP-Edge-to-Cloud-AI](https://github.com/Yoshiki0705/ONTAP-Edge-to-Cloud-AI) | Bündelung in ONTAP, danach Bedrock / Athena / SageMaker über S3 Access Points. **Er behandelt nur IoT-Spezifisches; für die Speicherschicht verweist er auf die Dokumente des Hubs.** |
| **Auf welcher Schicht die Ransomware-Abwehr liegt** | [FSx-for-ONTAP-Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns) | ONTAP ARP, ereignisgesteuerte Reaktion über FPolicy, Unveränderbarkeits-Einstellungen mit SnapLock und Tamperproof Snapshot, der logisch getrennte Tresor von AWS Backup, Wiederherstellungsverfahren mit FlexClone und SnapMirror sowie Integrationen von Drittanbietern |
| **Der Überwachungsweg ist gewählt** | [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations) | Weiterleitung von Audit-Logs, EMS-Ereignissen und FPolicy-Dateioperationen an Überwachungsplattformen, Metriken und Alarme sowie Messungen zum Lesen über S3 Access Points nach Speicherebene |
| **Die Daten auf eine Analyseplattform bringen** | [FSx-for-ONTAP-Lakehouse-Integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations) | Integrationen mit Databricks / Snowflake / Athena / Glue / EMR |
| **Von VMware migrieren** | [VMware-Migration-EC2-ONTAP](https://github.com/Yoshiki0705/VMware-Migration-EC2-ONTAP) | Migration zu Amazon EC2 mit FSx for ONTAP |
| **Als Datastore für ECS-/EKS-Container nutzen** | [FSx-for-ONTAP-Container-Datastore-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns) | Fünf Konfigurationen mit CloudFormation-Vorlagen: NFS/SMB-Mounts bei ECS on EC2, persistente NetApp-Trident-Volumes bei EKS on EC2 und S3 Access Points von Fargate aus. **Allgemeines ONTAP-Wissen wie die Treiberwahl und die Obergrenze der Volume-Anzahl verweist auf die Dokumente des Hubs.** |
| **Eine Anwendung modernisieren, während die Daten auf FSx for ONTAP bleiben** | [FSx-for-ONTAP-App-Modernization-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-App-Modernization-Patterns) | Muster, um Altanwendungen zu modernisieren, während ihre Daten auf FSx for ONTAP bleiben (sprachunabhängiger Umfang). Das aktuell in einer realen Umgebung bestätigte Beispiel ist ein .NET-Schnitt (.NET Framework unter Windows zu .NET unter Linux, teilweise serverless), mit Verfahren und CloudFormation-Vorlagen |
| **S3 Access Points von FSx for ONTAP aus Client-Tools nutzen (AWS CLI, rclone, Mountpoint for Amazon S3, MCP-Clients und weitere)** | [FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns) | Einrichtungsschritte je Werkzeug, manuelle Checklisten, eine Kompatibilitätsmatrix und Messprotokolle. **Derzeit ein ungeprüftes Gerüst ohne Messwerte.** Spezifikationen und Grenzen von S3 Access Points verweisen auf die Dokumente des Hubs. |

**Wo die Reihenfolge zweier Schritte wichtig ist, steht sie in den Entscheidungsbäumen.** Der [Entscheidungsbaum für Dateispeicher](../ja/reference/decision-trees/file-storage-selection.md#この決定木が送り出す先) (日本語) behandelt nichts jenseits von Endpunkt 5 und nennt die Reihenfolge für die Übergabe an den Entscheidungsbaum eines Spokes. Der [Entscheidungsbaum für Container-Datastores](../en/reference/decision-trees/container-datastore-selection.md) (English) übergibt ebenso an den Spoke mit den fünf Konfigurationen, sobald Laufzeitumgebung und Treiber feststehen.

---

## Haftungsausschluss

Dieses Repository enthält persönliches technisches Material und gibt nicht die offizielle Position eines Arbeitgebers wieder.
Aussagen zu Governance oder regulierten Workloads sind **allgemeine Designüberlegungen**, keine rechtliche oder Compliance-Beurteilung. Benchmark-Werte sind Messungen aus der angegebenen Prüfumgebung; sie garantieren weder allgemeine Servicegrenzen noch eine Reproduktion in Produktionsumgebungen.

Die japanische Fassung dieses Repositorys ist für die technische Richtigkeit maßgeblich. Andere Sprachen sind maschinell unterstützte Übersetzungen, die vor der Veröffentlichung nicht muttersprachlich geprüft wurden; bei Abweichungen gilt die japanische Fassung. Korrekturen sind als [Issue](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues) willkommen.

## Lizenz

MIT — [LICENSE](../../LICENSE)

---

<!-- lang-switcher:start -->
🌐 [日本語](../../README.md) | [English](../en/README.md) | [한국어](../ko/README.md) | [简体中文](../zh-CN/README.md) | [繁體中文](../zh-TW/README.md) | [Français](../fr/README.md) | [Deutsch](README.md) | [Español](../es/README.md)
<!-- lang-switcher:end -->

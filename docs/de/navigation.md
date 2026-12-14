# Navigationsleitfaden

---

## Fazit

Es gibt drei Einstiegspunkte. **Wenn Sie zum ersten Mal hier sind, beginnen Sie mit [Von Ihrer Umgebung ausgehen](#von-ihrer-umgebung-ausgehen)** — wählen Sie die Zeile, die zu Ihrer Konfiguration passt, und sie gibt Ihnen eine Lesereihenfolge.

Andernfalls steigen Sie über `playbooks/` ein, wenn Ihre Frage lautet „in welcher Phase bin ich", und über `domains/`, wenn sie lautet „ich muss mich in dieses Thema einarbeiten". Beide Wege führen zu denselben Notizen. Wenn mehrere Optionen im Raum stehen und Sie sich nicht entscheiden können, beginnen Sie mit `reference/decision-trees/`.

---

## Wo anfangen

```mermaid
graph TD
    Q{Was wird gesucht} --> A[Entscheiden ob migriert wird]
    Q --> B[Eine Phase durchfuehren]
    Q --> C[Ein technisches Thema pruefen]
    Q --> D[Mit anderen Optionen vergleichen]
    Q --> E[Eine aehnliche Situation lesen]

    A --> A1[reference/decision-trees/]
    B --> B1[playbooks/01-assess … 06-optimize]
    C --> C1[domains/]
    D --> D1[reference/comparison/]
    E --> E1[case-studies/]
```

---

## Von Ihrer Umgebung ausgehen

Die Verzweigungen oben gehen von „was möchten Sie wissen" aus. Nutzen Sie stattdessen diese Tabelle, um von **„was sollte ich angesichts meiner Konfiguration lesen"** auszugehen. Die linke Spalte beschreibt Ihre Umgebung, der Rest gibt eine Lesereihenfolge.

| Ihre Umgebung | Zuerst lesen | Danach lesen |
|---|---|---|
| Quelle ist ONTAP (on premises oder andere Cloud) | [Entscheidungsbaum Migrationsverfahren](../ja/reference/decision-trees/migration-method.md) (日本語) | [Bewertung](../en/playbooks/01-assess/) → [Design](../en/playbooks/02-design/) (English) |
| Quelle ist ein Windows-Dateiserver (SMB, NTFS-ACLs müssen erhalten bleiben) | [Entscheidungsbaum Migrationsverfahren](../ja/reference/decision-trees/migration-method.md) (日本語) | [Multiprotokoll und Identität](../en/domains/multiprotocol-identity/) (English) |
| Quelle ist ein NAS ohne ONTAP | [Entscheidungsbaum Migrationsverfahren](../ja/reference/decision-trees/migration-method.md) (日本語) | [Bewertung](../en/playbooks/01-assess/) (English) |
| NFS und SMB auf denselben Daten | [Der Security Style bestimmt das Berechtigungsmodell](../en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) (English) | [Sicherheit und Governance](../en/domains/security-governance/) (English) |
| **Ein bereits per SMB genutztes Volume auch über NFS bereitstellen** | [NFS auf einem bereits per SMB bereitgestellten Volume braucht keinen Klon](../en/domains/multiprotocol-identity/notes/adding-a-protocol-does-not-need-a-clone.md) (English) | [Der Security Style bestimmt das Berechtigungsmodell](../en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) (English) |
| **Berechtigungen auf der NFS-Seite prüfen oder eine Verweigerung erklären** | [Die Berechtigungsansicht auf der NFS-Seite entspricht nicht dem tatsächlichen Ergebnis](../en/domains/multiprotocol-identity/notes/nfs-side-view-does-not-explain-ntfs-denials.md) (English) | [Der Security Style bestimmt das Berechtigungsmodell](../en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) (English) |
| Active-Directory-Integration ist gesetzt | [Multiprotokoll und Identität](../en/domains/multiprotocol-identity/) (English) | [Design](../en/playbooks/02-design/) (English) |
| SMB-Benutzerverwaltung und Auditing entwerfen | [Entscheidungsbaum — SMB-Identität und Auditing](../en/reference/decision-trees/smb-identity-and-audit.md) (English) | [Multiprotokoll und Identität](../en/domains/multiprotocol-identity/) (English) |
| SMB wird plötzlich nicht mehr bereitgestellt | [Eine SVM, die SMB nicht bereitstellen kann](../en/domains/multiprotocol-identity/notes/smb-service-lost-on-cifs-server-delete.md) (English) | [Entscheidungsbaum — SMB-Identität und Auditing](../en/reference/decision-trees/smb-identity-and-audit.md) (English) |
| Audit-Logs aktivieren / lokale Benutzer inventarisieren | [Erschöpfung des Ziels stoppt den Zugriff](../en/domains/security-governance/notes/audit-log-space-and-client-access.md) (English) | [Kein Last-Logon-Attribut vorhanden](../en/domains/multiprotocol-identity/notes/local-user-inventory-without-last-logon.md) (English) |
| Neuaufbau, nichts zu migrieren | [Design](../en/playbooks/02-design/) (English) | [Aufbau](../en/playbooks/04-build/) → [Betrieb](../en/playbooks/05-operate/) (English) |
| **Unklar, ob Amazon EFS reicht oder FSx for ONTAP nötig ist** | [Entscheidungsbaum — welcher AWS-Dateispeicher](../ja/reference/decision-trees/file-storage-selection.md) (日本語) | [Vergleich der Dateispeicher-Optionen](../ja/reference/comparison/file-storage-options.md) (日本語) |
| **Block über iSCSI oder NVMe-oF bereitstellen** | [Entscheidungsbaum — Blockprotokoll und Layout](../ja/reference/decision-trees/block-protocol-and-layout.md) (日本語) | [Blockspeicher](../en/domains/block-storage/) (English) |
| **Unklar, ob Block nötig ist oder Amazon EBS reicht** | [Vergleich der Blockspeicher-Optionen](../ja/reference/comparison/block-storage-options.md) (日本語) | [Wann geteilter Block das Design ändert](../en/domains/block-storage/notes/when-shared-block-changes-the-design.md) (English) |
| **Kosten gegen einen bestehenden Amazon-EBS-Bestand vergleichen** | [Woran Amazon EBS aufhört, die günstigere Antwort zu sein](../en/domains/block-storage/notes/when-ebs-stops-being-the-cheaper-answer.md) (English) | [Blockspeicher-Schnellstart](../en/domains/block-storage/quickstart.md) (English) |
| **Daten auf einem LUN über Dateien oder die S3-API analysieren, ohne die Produktion anzufassen** | [LUN-Inhalte erscheinen nicht auf den Dateiprotokollen](../en/domains/block-storage/notes/lun-contents-do-not-reach-file-protocols.md) (English) | [Vergleich der Wege von Block zu Dateien](../ja/reference/comparison/block-to-file-routes.md) (日本語) |
| **Ein Volume in eine andere SVM verschieben oder prüfen, ob ein FlexClone verschoben werden kann** | [`volume rehost` ändert die besitzende SVM, nicht den Inhalt](../en/domains/block-storage/notes/volume-rehost-changes-ownership-not-contents.md) (English) | [Vergleich der Wege von Block zu Dateien](../ja/reference/comparison/block-to-file-routes.md) (日本語) |
| **Ein gemessener Durchsatzwert liegt unter der Erwartung** | [Herausfinden, was ein gemessener Durchsatzwert tatsächlich gemessen hat](../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) | [Vergleich der Hebel für mehr Durchsatz](../ja/reference/comparison/throughput-levers.md) (日本語) |
| Läuft bereits, Performance soll optimiert werden | [Performance](../en/domains/performance/) (English) | [Optimierung](../en/playbooks/06-optimize/) (English) |
| Läuft bereits, Kosten sollen überprüft werden | [Kosten](../en/domains/cost/) (English) | [Optimierung](../en/playbooks/06-optimize/) (English) |
| **SSD-Kapazität und Tiering-Anteil für eine Migration abschätzen, wenn die Quelle kein Inactive Data Reporting (IDR) ausführen kann** | [IDR auf FSx for ONTAP meldet nur Volumes mit der Richtlinie none, und Abschätzung ohne IDR an der Quelle](../ja/playbooks/01-assess/notes/tiering-ratio-sizing-without-source-idr.md) (日本語) | [Vergleich der Tiering-Richtlinien](../ja/reference/comparison/tiering-policies.md) (日本語) |
| **Entscheiden, wie das Monitoring aufgebaut wird** | [Entscheidungsbaum — Monitoring-Weg](../ja/reference/decision-trees/observability-route.md) (日本語) | [Observability](../en/domains/observability/) (English) |
| **Aus der eigenen Branche heraus herausfinden, was zu entscheiden ist** | [Branchen-Ressourcenkarte — Lesereihenfolge](../ja/reference/industry-resource-map.md#業種から入ったときの読む順序) (日本語) | [Branchenindex](../ja/reference/industry-resource-map.md#業種別索引) (日本語) |
| **Von der eigenen Arbeitslast aus festlegen, welche Notizen zuerst zu lesen sind** | [Einstiegskarte nach Arbeitslast](../en/reference/workload-entry-map.md) (English) | [Einstiegspunkte nach Arbeitslast](../en/reference/workload-entry-map.md#entry-points-by-workload) (English) |
| **Ein bereits eingesetztes Produkt mit FSx for ONTAP kombinieren** | [ISV- und SaaS-Lösungskarte nach Problem](../en/reference/isv-solution-map.md) (English) | [Kandidaten, die das Aufnahmekriterium nicht erfüllen](../en/reference/isv-solution-map.md#candidates-that-did-not-meet-the-bar) (English) |
| Prüfen, ob ein Design an einen Grenzwert stößt | [Grenzwerte und Kontingente](../ja/reference/limits/) | [Design](../en/playbooks/02-design/) (English) |
| Über die S3-API oder von einer Analyseplattform zugreifen | [Voraussetzungen für FSx for ONTAP S3 AP](../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語) | [Die Access-Point-Richtlinie schreiben](../en/domains/security-governance/notes/access-point-authorization-layers.md) (English) |
| **Archive betreiben, ohne auf Speicherort und Ressourcen der archivierten Daten zu achten (Archiveless)** | [Notiz zu Einsatzzwecken und Integrationen: der Archivierungsprozess](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語), [Eigentümer, ACL und Audit für übernommene Dateien: der Übernahmeprozess](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) | [archive-verify-delete (wiederverwendbarer Code)](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) |
| **Selten genutzte Dateien in S3-Glacier-Klassen verschieben und aus dem Volume entfernen** | [Einsatzzwecke und Integrationen für das Verschieben nach S3 Glacier](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) | [Vergleich der Mechanismen zum Verschieben in Archivklassen](../ja/reference/comparison/archive-tiering-library-options.md) (日本語) |
| **S3-Daten in ein Volume übernehmen und prüfen, welche Berechtigungen die Dateien vom Zielverzeichnis erhalten** | [Besitzer, ACL und Audit übernommener Dateien](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) (English) | [Einsatzzwecke und Integrationen für das Verschieben nach S3 Glacier](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) |
| KI-/ML-Trainingsdaten ablegen und pro Experiment verzweigen | [Grenzen von Datensatzversionen und Experimentzweigen](../ja/domains/data-utilization/notes/dataset-versions-and-experiment-branches.md) (日本語) | [Die drei Dinge, die beim Ausgeben von Zweigen zu begrenzen sind](../ja/domains/security-governance/notes/self-service-without-storage-admin.md) (日本語) |

Zwei Hinweise zu den Links oben.

| Kennzeichnung | Was zu erwarten ist |
|---|---|
| **(日本語)** / **(English)** | Keine deutsche Fassung. Tiefergehendes Material existiert nur auf Japanisch und Englisch. URLs, Befehle und Produktbegriffe bleiben sprachunabhängig |
| `reference/`-Links, ohne Kennzeichnung | Als zweisprachige Einzeldateien geschrieben: Japanisch und Englisch teilen sich dieselben Tabellen und sind so lesbar |

Übersetzungswünsche sind als [Issue](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues) willkommen.

**Übernehmen Sie unabhängig von der Zeile nichts direkt in die Produktion.** Prüfen Sie die `evidence`-Stufe jeder Notiz und arbeiten Sie [Vor der Übernahme in die Produktion](evidence-policy.md#vor-der-übernahme-in-die-produktion) durch.

---

## Lebenszyklus-Achse — `playbooks/`

Der Einstieg, der dem Projektverlauf folgt. Das Ergebnis jeder Phase ist die Eingabe der nächsten. Die Links führen zur englischen Fassung.

| # | Modul | Wichtigstes Ergebnis | Danach lesen |
|---|---|---|---|
| 01 | [Bewertung](../en/playbooks/01-assess/) | Bestandsaufnahme, Liste der Einschränkungen | 02 Design |
| 02 | [Design](../en/playbooks/02-design/) | Konfigurationsentscheidungen, nicht umkehrbare Punkte festgelegt | 03 Migration |
| 03 | [Migration](../en/playbooks/03-migrate/) | Migrationsplan, Umschaltverfahren, Rückfallverfahren | 04 Aufbau |
| 04 | [Aufbau](../en/playbooks/04-build/) | Infrastructure as Code, Automatisierung, Prüfung nach dem Aufbau | 05 Betrieb |
| 05 | [Betrieb](../en/playbooks/05-operate/) | Monitoring-Design, Runbooks | 06 Optimierung |
| 06 | [Optimierung](../en/playbooks/06-optimize/) | Ergebnisse der Performance- und Kostenverbesserung | — |

---

## Themen-Achse — `domains/`

Der Einstieg, der von einem Thema ausgeht. Wird über alle Lebenszyklusphasen hinweg referenziert. Die Links führen zur englischen Fassung.

| Modul | Typische Frage |
|---|---|
| [Datenschutz und Datensicherung](../en/domains/data-protection/) | Wie wird die Snapshot-Strategie ausgelegt / lässt sich tatsächlich wiederherstellen |
| [Datennutzung](../en/domains/data-utilization/) | Können Analytik und KI damit arbeiten, ohne Kopien zu vervielfachen |
| [Sicherheit und Governance](../en/domains/security-governance/) | Wie werden Verschlüsselung, Audit und Berechtigungen ausgelegt |
| [Performance](../en/domains/performance/) | Wo der Durchsatz bestimmt und wo er geteilt wird |
| [Kosten](../en/domains/cost/) | Warum Schätzung und Messung auseinandergehen |
| [Multiprotokoll und Identität](../en/domains/multiprotocol-identity/) | Warum Berechtigungen zwischen NFS und SMB abweichen |
| [Blockspeicher](../en/domains/block-storage/) | Was bereits entschieden ist, bevor Sie iSCSI oder NVMe-oF wählen |
| [Observability](../en/domains/observability/) | Über welchen Weg überwachen und wo die Daten liegen dürfen |

---

## Übergreifende Referenz — `reference/`

Als zweisprachige Einzeldateien auf Japanisch und Englisch geschrieben.

| Verzeichnis | Wann zu verwenden |
|---|---|
| [Entscheidungsbäume](../ja/reference/decision-trees/) | Es gibt mehrere Optionen und eine muss gewählt werden |
| [Vergleichsmatrizen](../ja/reference/comparison/) | Die Abwägungen gegenüber anderen Optionen sollen dargelegt werden |
| [Grenzwerte und Kontingente](../ja/reference/limits/) | Es soll bestätigt werden, dass ein Design keinen Grenzwert erreicht |
| [Glossar](../ja/reference/glossary/) | Die Definition eines ONTAP- oder AWS-Begriffs wird benötigt |

## Durchführung von Hands-on-Workshops — `workshop-studio/`

| Verzeichnis | Wann zu verwenden |
|---|---|
| [`workshop-studio/`](../ja/workshop-studio/) | Gemessene Laufzeiten und Modulauswahl, um einen öffentlichen AWS-Workshop-Studio-Workshop in die real verfügbare Zeit zu bringen (日本語) |

---

## Fallstudien — `case-studies/`

[Case Studies](../en/case-studies/) führt Erkenntnisse aus dem technischen Support als **verallgemeinerte Lehren**. Es sind keine Firmen- oder Organisationsnamen, keine echten Bezeichner und keine Konfiguration enthalten, die eine Organisation identifizieren könnte.

Jede Fallstudie folgt dieser Form.

| Abschnitt | Inhalt |
|---|---|
| Situation | Nur Branche und Größenordnung (z. B. Fertigung / mehrere hundert TB) |
| Problem | Was nicht funktionierte |
| Geprüfte Optionen | Die verworfenen Alternativen und warum |
| Entscheidung | Was gewählt wurde und mit welcher Begründung |
| Ergebnis | Was tatsächlich geschah, einschließlich der Abweichungen von den Erwartungen |
| Verallgemeinerbare Lehre | Der Teil, der auf andere Umgebungen übertragbar ist |

---

## Wie die Vertrauensstufe zu lesen ist

Das Frontmatter jeder Notiz trägt eine `evidence`-Stufe. **Zitieren Sie keine Notiz, ohne sie geprüft zu haben.**

| Stufe | In einer Zeile |
|---|---|
| `verified` | Von der Autorenseite in der angegebenen Umgebung reproduziert |
| `documented` | In der offiziellen Dokumentation belegt |
| `field-observation` | Einmal beobachtet, nicht reproduziert. Nicht verallgemeinerbar |
| `hypothesis` | Begründete Erwartung, ungeprüft |

Details in der [Richtlinie zur Klassifizierung von Erkenntnissen](evidence-policy.md).

---

## Häufige Missverständnisse

| Missverständnis | Tatsächlich |
|---|---|
| `playbooks/` und `domains/` enthalten unterschiedliche Informationen | Sie referenzieren dieselben Notizen über zwei Achsen. Keine Dopplung, sondern mehrere Zugangswege |
| Zahlen lassen sich direkt auf die eigene Umgebung übertragen | Eine Zahl gehört zu ihrer Messumgebung. Andere Bedingungen erfordern eine erneute Prüfung |
| Fallstudien enthalten konkrete Konfigurationen | Sie sind bewusst abstrahiert. Nichts, was eine Organisation identifizieren könnte, ist enthalten |
| Grenzwerte sind immer aktuell | Einträge in `reference/limits/` tragen ein Prüfdatum. Prüfen Sie alles mit altem Datum erneut |

---

## Verwandte Dokumente

- [Richtlinie zur Klassifizierung von Erkenntnissen](evidence-policy.md)
- [CONTRIBUTING.md](../../CONTRIBUTING.md) — Redaktionskonventionen
- [AGENTS.md](../../AGENTS.md) — Konventionen für KI-Agenten
- [llms.txt](../../llms.txt) — Repository-Karte für LLMs

---

<!-- lang-switcher:start -->
🌐 [日本語](../ja/navigation.md) | [English](../en/navigation.md) | [한국어](../ko/navigation.md) | [简体中文](../zh-CN/navigation.md) | [繁體中文](../zh-TW/navigation.md) | [Français](../fr/navigation.md) | [Deutsch](navigation.md) | [Español](../es/navigation.md) | [🏠 Repository-Startseite](README.md)
<!-- lang-switcher:end -->

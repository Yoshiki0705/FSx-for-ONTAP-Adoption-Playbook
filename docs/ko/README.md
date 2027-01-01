# Amazon FSx for NetApp ONTAP — Adoption Playbook

FSx for ONTAP을 도입할지, 어떻게 구성하고 마이그레이션하고 운영할지를 판단하기 위한 지식 모음입니다. 각 지식은 측정한 환경과 증거 등급([지식 분류 정책](evidence-policy.md))을 함께 밝힙니다.

## 대상 독자

- FSx for ONTAP 도입 여부와 구성을 결정하는 아키텍트
- 마이그레이션, 구축, 프로덕션 전환을 계획하는 구현 담당자
- 운영 후 성능, 보호, 보안, 비용을 관리하는 운영 담당자

## 다루지 않는 범위

이 리포지토리는 다음 작업이나 판단을 대신하지 않습니다.

- 계약 조건 수립 또는 계약 절차
- 라이선스 조건 해석
- 가격 견적 또는 공식 견적서 발행
- SaaS 파일 공유 서비스에서의 마이그레이션 절차
- 개별 환경의 도입 또는 조달 결정
- 법률, 컴플라이언스, 규제에 관한 최종 판단

이 리포지토리가 다루는 것은 공개 자료에 근거한 판단 자료와 구축자의 관찰 및 설계 관점입니다. 관찰과 관점은 문서화된 사실과 구분해서 씁니다.

## 번역 상태

![docs](https://img.shields.io/badge/docs-lint%20passing-brightgreen) ![i18n](https://img.shields.io/badge/i18n-Tier%201%3A%208%20languages-blue) ![license](https://img.shields.io/badge/license-MIT-blue) ![region](https://img.shields.io/badge/verified-ap--northeast--1-blue)

Tier 1 첫 안내는 8개 언어로, Tier 2 모듈 허브는 일본어와 English로 제공합니다. `notes/`와 `checklists/` 본문은 주로 일본어이며 일부가 English로 번역되어 있습니다. 기술적 정확성의 기준은 일본어판입니다.

## 프로덕션 전 확인

- [프로덕션 전 검토](../ja/playbooks/04-build/checklists/pre-production-review.md) (日本語) — 되돌릴 수 없는 설정과 전환 전에 시험할 항목
- [저장 시 암호화는 자동이며, 전송 시 암호화 조건은 방식마다 다름](../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md) (日本語) — 전송 시 암호화와 감사의 책임 경계

## 시작하기

| 하려는 작업 | 가이드 | 소요 시간 |
|---|---|---|
| FSx for ONTAP이 워크로드에 적합한지 판단 | [AWS 파일 스토리지 선택](../ja/reference/decision-trees/file-storage-selection.md) (日本語) | 10분 |
| 이 리포지토리를 둘러보는 방법 알기 | [내비게이션 가이드](navigation.md) | 3분 |
| 지식의 신뢰도를 읽는 방법 알기 | [지식 분류 정책](evidence-policy.md) | 5분 |

<details>
<summary><strong>추가 진입점</strong></summary>

| 상황 | 진입점 |
|---|---|
| 마이그레이션 방식 선택 | [마이그레이션 방식 결정 트리](../ja/reference/decision-trees/migration-method.md) (日本語) |
| 상한값과 쿼터 확인 | [상한값·쿼터](../ja/reference/limits/) |
| 선택지의 트레이드오프 비교 | [비교 매트릭스](../ja/reference/comparison/) (日本語) |
| 업종에서 시작 | [업종별 리소스 맵](../ja/reference/industry-resource-map.md#業種から入ったときの読む順序) (日本語) |
| 워크로드에서 시작 | [워크로드별 진입 맵](../en/reference/workload-entry-map.md) (English) |
| 성능 실측 결과가 어느 리포지토리의 어느 문서에 있는지 찾기 | [성능 실측 위치 맵](../en/reference/performance-evidence-map.md) (English) |
| 지식 기여 | [CONTRIBUTING.md](../../CONTRIBUTING.md) |

</details>

> **읽는 방법**: 파일 스토리지 결정 트리는 FSx for ONTAP이 적합하지 않다고 판단되는 즉시 읽기를 중단할 수 있습니다.
> 각 모듈 README는 답하는 질문과 관련 자료를 나열합니다. 답이 없는 질문은 `_未追加_`(일본어로 '아직 추가되지 않음')로 표시됩니다.

<details>
<summary><strong>증상별 경로와 수록 내용</strong></summary>

### 증상에서 찾는 방법

**하고 싶은 일이 아니라 일어나고 있는 일에서 출발할 때 사용합니다.** 전체 목록은 [결정 트리 색인](../ja/reference/decision-trees/) (日本語) 과 [비교 색인](../ja/reference/comparison/) (日本語) 에 있습니다.

| 일어나고 있는 일 | 찾아갈 곳 |
|---|---|
| **청구액이 예상보다 높다** | [cost-higher-than-expected.md](../ja/reference/decision-trees/cost-higher-than-expected.md) (日本語) — 확보 기준 과금인지 소비 기준 과금인지가 첫 분기입니다 |
| **처리량이 나오지 않는다** | [measured-throughput-triage.md](../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) — 네 곳의 상한 중 어디에 걸렸는지 |
| **설정을 바꾸고 싶지만 순서를 모른다** | [what-to-change-and-in-what-order.md](../ja/reference/decision-trees/what-to-change-and-in-what-order.md) (日本語) — 효과의 크기가 아니라 되돌릴 수 있는 순서로 |
| **템플릿은 성공했는데 구성이 완성되지 않는다** | [where-a-setting-is-created.md](../ja/reference/decision-trees/where-a-setting-is-created.md) (日本語) — AWS API로 만들 수 있는 것과 ONTAP 쪽에만 있는 것 |
| **S3 액세스 포인트 경유 요청이 거부된다** | [access-point-authorization.md](../ja/reference/decision-trees/access-point-authorization.md) (日本語) — 증상에서 거부한 계층을 역추적 |
| **액세스를 제한하려는데 수단이 너무 많다** | [access-restriction-options.md](../ja/reference/comparison/access-restriction-options.md) (日本語) — 수단은 하나의 계층에 나열되어 있지 않습니다 |
| **인벤토리 값을 판단에 쓸 수 없다** | [inventory-sources.md](../ja/reference/comparison/inventory-sources.md) (日本語) — 설정 정보로 만든 목록은 실태와 일치하지 않습니다 |
| **ONTAP 쪽 설정에 어떻게 도달할지 정해지지 않는다** | [ontap-configuration-routes.md](../ja/reference/comparison/ontap-configuration-routes.md) (日本語) — 어떤 경로든 템플릿 관리 밖으로 나갑니다 |
| **볼륨 사용량을 줄이고 싶다(접근 빈도가 낮은 파일을 S3 Glacier 계열로 옮기고 싶다)** | [Archiveless: 파일을 S3 Glacier 계열로 옮기는 아카이브 처리의 용도와 연계처](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語). S3에서 가져오는 처리는 [가져온 파일의 소유자·ACL·감사](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) (English)를 참조하세요. 제거한 파일은 원래 경로로 열 수 없으므로, 복원을 기다릴 수 있는 데이터에 한정됩니다 |

---

### 지금 읽을 수 있는 자료

각 자료는 「1 파일 = 1 논점」이며, **일차 정보의 출처**와 **자신의 환경에서 확인하는 절차**를 반드시 포함합니다.
본문은 현재 일본어입니다. 목록은 각 모듈의 README에 질문과 함께 정리되어 있습니다 — [라이프사이클](../ja/playbooks/) / [테마](../ja/domains/) / [참조](../ja/reference/).

</details>

---

<details>
<summary><strong>🗺️ 2축 내비게이션 (클릭하여 펼치기)</strong></summary>

### 라이프사이클 축 — `playbooks/`

"지금 나는 어느 단계에 있는가"에서 출발하는 입구입니다.

| # | 모듈 | 다루는 질문 |
|---|---|---|
| 01 | [`01-assess/`](../en/playbooks/01-assess/) | 현행 NAS에 무엇이 있고, 무엇이 마이그레이션의 제약이 되는가 |
| 02 | [`02-design/`](../en/playbooks/02-design/) | 어떤 구성·용량·스루풋·보호 방식을 선택하는가 |
| 03 | [`03-migrate/`](../en/playbooks/03-migrate/) | 어떤 방식으로, 어떻게 전환하고, 어떻게 되돌리는가 |
| 04 | [`04-build/`](../en/playbooks/04-build/) | IaC·자동화·재현 가능한 구축을 어떻게 구성하는가 |
| 05 | [`05-operate/`](../en/playbooks/05-operate/) | 모니터링·용량·장애 대응·변경 관리를 어떻게 운영하는가 |
| 06 | [`06-optimize/`](../en/playbooks/06-optimize/) | 성능과 비용을 어디까지 다듬을 것인가 |

### 주제 축 — `domains/`

"이 논점을 조사하고 싶다"에서 출발하는 입구입니다. 라이프사이클 전체에서 참조됩니다.

| 모듈 | 다루는 질문 |
|---|---|
| [`data-protection/`](../en/domains/data-protection/) | Snapshot / SnapMirror / SnapLock / 백업·랜섬웨어 대응 |
| [`data-utilization/`](../en/domains/data-utilization/) | 분석·AI/RAG·S3 API 경유 데이터 활용 |
| [`security-governance/`](../en/domains/security-governance/) | 암호화·감사·권한 설계·규제 대응의 관점 |
| [`performance/`](../en/domains/performance/) | 스루풋 설계·레이턴시·캐시·공유 대역 |
| [`cost/`](../en/domains/cost/) | 용량·티어링과 견적 대비 실측의 차이 |
| [`multiprotocol-identity/`](../en/domains/multiprotocol-identity/) | NFS / SMB 공존·Active Directory 연계·ID 매핑 |
| [`block-storage/`](../en/domains/block-storage/) | iSCSI / NVMe-oF·LUN 배치·멀티패스·용량 계산 방식 |
| [`observability/`](../en/domains/observability/) | 모니터링 경로 선정·Harvest / Prometheus·데이터 소재 |
| [`client-access/`](../en/domains/client-access/) | Windows / WSL2 / Mac 단말에서의 도달 경로·마운트·단말 측 자격 증명 |

### 횡단 참조 — `reference/`

| 디렉터리 | 개요 |
|---|---|
| [`decision-trees/`](../ja/reference/decision-trees/) | 선택 플로차트(마이그레이션 방식·보호 방식·프로토콜) |
| [`comparison/`](../ja/reference/comparison/) | 선택지 비교 매트릭스(트레이드오프를 대칭으로 기재) |
| [`limits/`](../ja/reference/limits/) | 상한값·쿼터와 그 출처·검증일 |
| [`glossary/`](../ja/reference/glossary/) | ONTAP / AWS 용어의 정의 |

### 핸즈온 진행 — `workshop-studio/`

| 디렉터리 | 개요 |
|---|---|
| [`workshop-studio/`](../ja/workshop-studio/) | AWS Workshop Studio 공개 워크숍을 이벤트의 실제 진행 시간에 맞추기 위한 실측 시간과 모듈 선택 (日本語) |

</details>

<details>
<summary><strong>📁 모듈의 공통 구조 (확장 방법)</strong></summary>

`playbooks/`와 `domains/`의 각 모듈은 **동일한 내부 구조**를 가집니다. 새 모듈을 추가할 때는 `_template/`을 복사하세요.

```text
docs/<lang>/{playbooks,domains}/<module>/
├── README.md          # 모듈 허브
├── notes/             # 지식의 최소 단위. 1 파일 = 1 논점
│   └── <slug>.md      # YAML frontmatter 필수
└── checklists/        # 현장에서 사용하는 체크리스트
    └── <slug>.md
```

`notes/`의 각 파일은 YAML frontmatter로 메타데이터를 가집니다. AI 에이전트와 웹 크롤러가 구조로 해석할 수 있도록 하기 위함입니다.

```yaml
---
title: SnapMirror 초기 동기화에서 스루풋이 나오지 않을 때의 원인 분리
lifecycle: [migrate]          # playbooks 축의 태그
domains: [performance]        # domains 축의 태그
evidence: verified            # verified | documented | field-observation | hypothesis
verified_on: 2026-08-06       # evidence: verified 일 때 필수
ontap_version: 9.17.1P7D1     # 검증 시 버전(해당하는 경우)
region: ap-northeast-1        # 검증 리전(해당하는 경우)
lang: ko
---
```

`evidence`의 4단계는 독자가 "어디까지 신뢰하고 사용할 수 있는지"를 판단하기 위한 구분입니다. 자세한 내용은 [지식 분류 정책](evidence-policy.md)을 참조하세요.

</details>

<details>
<summary><strong>📚 사례의 취급 (익명화 정책)</strong></summary>

`case-studies/`에는 기술 지원 현장에서 얻은 지식을 실지만, **공개할 수 없는 정보는 일절 포함하지 않습니다**.

| 포함하지 않는 것 | 대신 쓰는 것 |
|---|---|
| 기업명·조직명·부서명 | 업종과 규모 구간(예: 제조업 / 수백 TB 규모) |
| 구체적인 호스트명·IP·계정 ID | 플레이스홀더(`10.0.x.x`, `123456789012`) |
| 실제 구성도 그대로 | 논점이 전달되는 범위로 추상화한 구성 |
| 담당자명·리뷰어명 | 역할 기반 표기(예: 스토리지 운영 담당의 관점) |
| 지원 케이스 번호·내부 티켓 ID | "벤더에 확인 완료(추적 중)" |

사례는 "무엇이 문제였고, 어떻게 판단했으며, 결과가 어땠는지"를 **일반화된 교훈**으로 씁니다. 템플릿은 [`case-studies/_template/`](../ja/case-studies/_template/)에 있습니다. 공개 전 확인은 `make audit`으로 자동화되어 있습니다.

</details>

<details>
<summary><strong>🌐 다국어 정책 (8개 언어)</strong></summary>

번역 비용과 최신성을 양립시키기 위해 **3단계**로 구분합니다.

| 단계 | 대상 | 언어 |
|---|---|---|
| Tier 1 | 루트 `README`, `docs/<lang>/`의 주요 가이드 | 8개 언어 전부 |
| Tier 2 | 각 모듈의 `README` | 日本語 + English |
| Tier 3 | `notes/`, `checklists/`의 개별 파일 | 日本語(English은 선택) |

지원 언어: 日本語 / English / 한국어 / 简体中文 / 繁體中文 / Français / Deutsch / Español

Tier 1은 **섹션 구성과 개수가 언어 간에 일치**하는지를 CI에서 검사합니다(`make i18n-check`). 번역하지 않는 것: 파일 경로, 명령어, 배지 URL, 앵커 ID, 제품명·기술 용어(ONTAP, SnapMirror, FlexCache, SnapLock, S3 Access Point 등).

</details>

<details>
<summary><strong>🤖 AI 에이전트 / 크롤러용</strong></summary>

이 리포지토리는 사람인 독자와 기계 독자 양쪽을 상정합니다.

| 파일 | 용도 |
|---|---|
| [`llms.txt`](../../llms.txt) | LLM용 리포지토리 전체 맵([llmstxt.org](https://llmstxt.org/) 준수) |
| [`AGENTS.md`](../../AGENTS.md) | 코딩 에이전트용 규약·금지 사항·검증 절차 |
| `notes/*.md`의 frontmatter | 기계 판독 가능한 메타데이터(라이프사이클 / 주제 / 증적 수준 / 검증일) |
| [`reference/limits/`](../ja/reference/limits/) | 상한값을 출처·검증일과 함께 구조화 |

**지식을 인용하는 쪽에 대한 주의**: `evidence: hypothesis`나 `field-observation` 노트는 검증된 사실이 아닙니다. frontmatter의 `evidence`를 반드시 확인하세요.

</details>

<details>
<summary><strong>🔧 기여·로컬 검증</strong></summary>

```bash
make help          # 사용 가능한 타깃 목록
make lint          # Markdown lint + frontmatter 스키마 검증
make i18n-check    # Tier 1 문서의 언어 간 패리티 검사
make audit         # 공개 전 확인(명명 / 중립성 / 개인정보 / 내부 ID)
make links         # 링크 끊김 검사
make all           # 위 전부
```

Issue / Pull Request를 환영합니다. 집필 규약은 [CONTRIBUTING.md](../../CONTRIBUTING.md), 지식 분류 기준은 [지식 분류 정책](evidence-policy.md)을 참조하세요.

</details>

---

## 관련 리포지토리

이 리포지토리는 **Hub**이고, 아래 표의 리포지토리는 **Spoke**(관련 리포지토리)입니다. **Hub는 어떤 구성을 선택할지, 무엇을 되돌릴 수 없는지, 각 값이 어떤 조건에서 측정되었는지를 적습니다. Spoke는 템플릿, 스크립트, 측정 원본 데이터, 배포 절차를 가집니다.** 같은 사실을 두 곳에 두면 한쪽이 오래된 상태로 남기 때문에 역할을 나누었습니다.

**FSx for ONTAP을 쓰기로 정하고 실제로 구축하는 단계에 들어갔다면 Spoke를 읽습니다.** 구축하기 전에 그 구성이 맞는지 확인하고 싶을 때는 Hub로 돌아옵니다. 아래 표는 상황에 맞는 Spoke를 안내합니다.

**이동한 곳의 코드는 배포하기 전에 읽고, 커밋을 고정하세요.** 각 Spoke는 따로 갱신되며 Hub는 그 내용을 보증하지 않습니다. Hub에서의 링크는 기본 브랜치(`main`)를 가리키므로, 읽은 시점과 배포하는 시점에 내용이 달라질 수 있습니다. 템플릿과 Lambda 코드를 직접 읽고, 배포할 커밋을 정해 같은 커밋을 가져옵니다. Spoke의 템플릿은 배포한 자신의 계정 권한으로 리소스(IAM 역할을 포함할 수 있습니다)를 만듭니다. 만들어지는 것을 배포 전에 확인하세요. 컨테이너 이미지를 쓰는 Spoke는 그 절차에 따라 이미지의 출처를 확인하세요.

**Hub가 검사하는 것은 인용한 주장이 인용처에 남아 있는지뿐입니다.** Hub가 Spoke에서 인용한 주장은 [인용 색인](../ja/reference/cross-repo-index.md) (日本語)에 나열되며, 인용한 문장을 특징짓는 문자열이 인용처 파일에 아직 있는지 검사합니다. 인용처 코드의 안전성, 정확성, 배포 가능 여부는 검사하지 않습니다.

| 상황 | 읽을 Spoke | Spoke에 있는 것 |
|---|---|---|
| **정본은 Amazon S3이고 읽기 중심으로 사용** | [S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) | 이 구성을 채택할지 판단하는 결정 트리, Hub의 성능 관련 내용이 주로 인용하는 **파일 프로토콜 실측값**, 블록(iSCSI / NVMe/TCP)과 S3 Access Points 실측값([인용 색인](../ja/reference/cross-repo-index.md) (日本語)) |
| **S3 액세스 포인트로 데이터를 내보내 서버리스로 처리** | [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) | 처리 패턴 구현, 파일 시스템 운영 패턴, S3 Access Points 경유 레이턴시 실측값. 패턴 수는 해당 README가 기준입니다. Archiveless(파일을 S3 Glacier 계열로 옮기고, 복사본을 확인하고 승인을 받은 뒤 원본을 제거하는 아카이브 처리와, S3의 객체를 볼륨으로 가져오는 처리)의 재사용 가능한 코드는 [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete)입니다. 사용하기 전에 Hub의 [용도와 연계처 노트](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語)에서 자신의 데이터에 맞는지 확인하세요 |
| **AI / RAG에서 사용하며 원래 권한을 적용** | [FSx-for-ONTAP-Agentic-Access-Aware-RAG](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG) | Amazon Bedrock과 AWS CDK 구현. **권한을 별도 인덱스로 재구성해 검색 시점에 판정합니다** |
| **흩어진 엣지 / IoT 데이터를 모아 분석** | [ONTAP-Edge-to-Cloud-AI](https://github.com/Yoshiki0705/ONTAP-Edge-to-Cloud-AI) | ONTAP에 집계한 뒤 S3 액세스 포인트를 통해 Bedrock / Athena / SageMaker. **IoT 고유의 내용만 다룹니다. 스토리지 계층은 Hub의 문서를 참조합니다.** |
| **랜섬웨어 대응을 어느 계층에서 가질지** | [FSx-for-ONTAP-Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns) | ONTAP ARP, FPolicy 기반 이벤트 대응, SnapLock과 Tamperproof Snapshot에 의한 불변성 설정, AWS Backup의 논리적 에어 갭 볼트, FlexClone과 SnapMirror에 의한 복구 절차, 서드파티 통합 |
| **모니터링 경로를 결정** | [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations) | 감사 로그, EMS 이벤트, FPolicy 파일 작업을 모니터링 플랫폼으로 전달하는 구현, 메트릭과 알림, 스토리지 티어별 S3 Access Points 읽기 실측값 |
| **분석 플랫폼에 올리기** | [FSx-for-ONTAP-Lakehouse-Integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations) | Databricks / Snowflake / Athena / Glue / EMR 통합 |
| **VMware에서 이전** | [VMware-Migration-EC2-ONTAP](https://github.com/Yoshiki0705/VMware-Migration-EC2-ONTAP) | Amazon EC2와 FSx for ONTAP로의 마이그레이션 |
| **ECS / EKS 컨테이너의 데이터스토어로 사용** | [FSx-for-ONTAP-Container-Datastore-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns) | ECS on EC2의 NFS/SMB 마운트, EKS on EC2의 NetApp Trident 영구 볼륨, Fargate의 S3 Access Points 경유 등 5가지 구성과 CloudFormation 템플릿. **드라이버 선택과 볼륨 수 상한 같은 일반적인 ONTAP 지식은 Hub의 문서를 참조합니다.** |
| **데이터를 FSx for ONTAP에 둔 채 애플리케이션을 현대화** | [FSx-for-ONTAP-App-Modernization-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-App-Modernization-Patterns) | 데이터를 FSx for ONTAP에 둔 채 레거시 애플리케이션을 현대화하는 패턴 모음(언어에 의존하지 않는 범위). 현재 실제 환경에서 확인한 예는 .NET 1건(Windows의 .NET Framework에서 Linux의 .NET으로, 일부 서버리스)이며, 절차와 CloudFormation 템플릿을 제공합니다 |
| **클라이언트 도구(AWS CLI, rclone, Mountpoint for Amazon S3, MCP 클라이언트 등)에서 FSx for ONTAP의 S3 Access Points 사용** | [FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns) | 도구별 설정 절차, 수동 체크리스트, 호환성 매트릭스, 측정 기록. **현재는 확인 전의 뼈대이며 측정값은 없습니다.** S3 Access Points의 사양과 한도는 Hub의 문서를 참조합니다. |

**두 단계의 순서가 중요한 경우는 결정 트리에 적혀 있습니다.** [파일 스토리지 결정 트리](../ja/reference/decision-trees/file-storage-selection.md#この決定木が送り出す先) (日本語)는 종단 5 이후를 다루지 않고, Spoke의 결정 트리로 넘기는 순서를 명시합니다. [컨테이너 데이터스토어 결정 트리](../en/reference/decision-trees/container-datastore-selection.md) (English)도 실행 환경과 드라이버를 정한 뒤 5가지 구성을 가진 Spoke로 넘깁니다.

---

## 면책

본 리포지토리는 개인이 정리한 기술 정보이며, 소속 조직의 공식 견해가 아닙니다.
거버넌스나 규제 대응에 관한 기술은 **일반적인 설계상의 고려 사항**이며, 법무·컴플라이언스상의 판단이 아닙니다. 벤치마크 값은 기재된 검증 환경에서의 실측이며, 일반적인 서비스 상한이나 프로덕션 환경에서의 재현을 보장하지 않습니다.

이 리포지토리의 일본어판이 기술적 정본입니다. 다른 언어판은 기계 지원 번역이며 공개 전 원어민 검수를 거치지 않았습니다. 내용이 다를 경우 일본어판이 우선합니다. 오류를 발견하시면 [Issue](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues)로 알려주십시오.

## 라이선스

MIT — [LICENSE](../../LICENSE)

---

<!-- lang-switcher:start -->
🌐 [日本語](../../README.md) | [English](../en/README.md) | [한국어](README.md) | [简体中文](../zh-CN/README.md) | [繁體中文](../zh-TW/README.md) | [Français](../fr/README.md) | [Deutsch](../de/README.md) | [Español](../es/README.md)
<!-- lang-switcher:end -->

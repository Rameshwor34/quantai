# QuantAI owner rights decision packet (no license granted)

This document is an owner-facing decision and evidence checklist, not legal
advice, permission to distribute, a recommendation to grant a license,
copyright registration, valuation or contract. It does not change root
metadata, notices, repository visibility, ownership or rights. No third
party was contacted, no legal fees were incurred and no license was issued.

## Observed baseline and concrete blocker

At exact local committed revision fa67c738217d6b3a371e5f530858edfe8cb413a5,
root pyproject.toml declares a legacy MIT text label; the committed root
has no LICENSE/LICENCE/COPYING file or NOTICE/COPYRIGHT filename matching
the source-rights review's recognized names. apps/web/package.json states
private=true. These are three different metadata facts. They are not
proof that there was, or was not, a legally effective grant elsewhere.
Neither public availability nor private package metadata settles title,
and no title or legal conclusion can be inferred just from Git author
fields. A read-only author-name grouping for the pinned history shows
364 commits: 363 under one displayed author name, one blank entry. This
is metadata, not confirmation of independent authorship, contributor
assignments, originality, upstream rights or rights in AI-aided work.

The previous [source rights review](source_rights_review_guide.md) inventories
tracked root license metadata and exact dependency declarations. Use it for
component triage. This packet addresses the next decision: what evidence
needs to be resolved before a specific owner-authorized distribution,
service, or transfer. The checklist independently recomputes only the
committed root facts. It cannot evaluate the legal effect of a document.

## Primary materials for review

- [Nepal Copyright Act 2059 (2002), official government publication](https://www.nepalcopyright.gov.np/downloadfile/The%20Copyright%20Act_1315912777%281%29_1573123533.pdf)
  and [WIPO Lex text](https://www.wipo.int/wipolex/en/legislation/details/7230).
  Sections 2, 6, 7, 8 and 24 identify computer programs, ownership and
  exceptions, economic and moral rights, and transfers. A Nepal-qualified
  reviewer should check the authoritative current text and applicable
  amendments; a cross-border agreement may require separate legal advice.
- [GitHub licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository):
  the general default when there is no license is copyright protection;
  publicly hosted code has separate GitHub viewing/forking permissions.
  Read this together with the [GitHub Terms](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service).
  Do not infer a broader commercial grant or try to retroactively erase
  previously granted permissions by changing repository visibility.
- [Open Source Initiative MIT license text](https://opensource.org/license/mit):
  an applicable MIT grant allows broad use including commercial
  redistribution under its copyright/permission notice requirement.
  A metadata label alone is not its operative text. Do not copy a license
  template into this project or insert a copyright holder without consent
  and legal review.
- [SPDX license information](https://spdx.dev/learn/handling-license-info/):
  identifiers standardize license declarations. They are not compliance
  determinations; review the actual artifact license and obligations.

## Owner decision options (all explicitly conditional)

| Track | Potential commercial fit | Resolve before choosing |
|---|---|---|
| Defer or undecided | Continue privately with permitted generated local inputs; no new license or shipment. | Preserve the pinned source, gather title and terms evidence, resolve ambiguity. |
| Permissive source plus paid services | If rights support the actual chosen license, broad redistribution may facilitate evaluation and paid integrations/support. | Confirm ownership and third-party terms; decide exact root license text and notices, scope and package duty. A permissive grant ordinarily does not ensure exclusivity or prohibit competitors. |
| Private service / self-hosted offering | Potentially sell support, integration or separately licensed code/service. | Establish which parts may be used, deployed and distributed; review software clauses that apply to network use, deployment/redistribution, data feeds and derived results. No assumption that withholding a root grant resolves these issues. |
| Negotiated asset or IP transfer | Potential sale of specifically identified assets or contractual rights. | A qualified reviewer must establish transferable title, rights retained or already granted, restrictions on dependencies and data/model artifacts, and exact buyer deliverables. Review transaction documents separately; not a recommended valuation or commitment. |

The founder must explicitly choose the intended path after reviewing these
tradeoffs and factual evidence. Do not imply exclusivity from GitHub
ownership or try to change grants as a means of creating sale value.
Owner control of a repository account is not necessarily legal ownership
of every expressive contribution in the repository. Agreements, any
fellowship/university/employment obligations, contributions and material
origin may matter; check rather than assume.

## Eight substantive remediation criteria (nine separate machine gates)

1. **Title and provenance**: owner privately builds a contribution/material
   ledger tying meaningful contributions to origin and any applicable
   assignment, employment/fellowship/university agreement or permission;
   marks AI-assisted and imported material with source/terms and human
   contribution. Git metadata can identify where to investigate, not
   conclusively resolve copyrightability or ownership.
2. **Root licensing decision**: decide whether to preserve or correct the
   MIT label after applicable grant and rights are established. Preserve
   any existing permissions/notice duties; record the exact intended
   license text, applicable scope, exceptions and notices in a private
   proposed decision. Do not create, remove or alter a license now.
3. **Dependency obligations**: build exact source-rights inventory for
   the intended revision and package scope. Inspect actual distributed
   artifacts, license files, version matches, exceptions, attribution,
   weak/strong/network copyleft and restrictive or unknown labels; preserve
   required notices and source obligations. Explicitly exclude or replace
   unsupported components where permissible, then re-audit the actual
   output. Lock metadata is not sufficient.
4. **Other materials**: independently review sample code, research paper
   extracts, UI images/icons/fonts, model architecture/weights, generated
   artifacts, embedded snippets and trademarks. Inventory whether each is
   original, permitted, restricted or uncertain; retain provenance and
   attribution where required. Don't assume an upstream license for a
   model library covers its weights or training inputs.
5. **Data and derivatives**: follow [source policy](commercial_source_policy.json).
   Separate download/access, internal research, paid service, raw
   redistribution, derived charts/factors/model artifacts and onward
   transfer. Research-only Binance and CoinMetrics examples in the
   policy are not commercial defaults; conditional-review data is not
   automatically cleared; access-blocked data remains excluded. Review
   actual terms by provider, dataset, version, intended distribution and
   derived use. A free download is not necessarily a free commercial license.
6. **Customer data**: get explicit authorized scope before handling actual
   private inputs, including source/vendor rights, intended processing,
   users/audience, retention/deletion, access and consent. Minimize or
   anonymize where appropriate and keep local by default. No redistribution,
   retraining, benchmarking/publication or customer identification without
   scope-specific permission; document exclusion if no customer data is
   handled. A customer assertion alone is not verified authority. Use the
   existing generated native pilots until rights are resolved.
7. **Distribution boundary**: freeze exact intended deliverables (source,
   binary, self-hosted kit, website/service, models/weights, data artifacts
   and notices); independently check manifest/hash and exclusions using
   existing package and static-export auditors. Keep the candidate package
   local. Root code rights, dependency compliance and data entitlements
   are separate from technical acceptance and regulatory/operational gates.
8. **Owner choice and independent legal review**: distinct gates require
   explicit owner authorization for a particular proposed scope AND a
   separate qualified review of applicable law, contracts and rights
   conflicts. Owner authorization cannot stand in for legal review;
   legal review cannot stand in for owner approval. Obtain direct advice
   only if separately authorized: no fees, messages, registration,
   assignment, release, contract execution or sale through this kit.
   Unresolved or unproven items stay unresolved even if other items pass.

## Structured local decision checklist

Create a bounded UTF-8 JSON file in ignored data/artifacts or an authorized
private local directory. No identity, private document path, private notes or
legal contract text is accepted. The top-level keys are exactly schema, mode,
revision, proposed_path, and gates. The fixed gate map requires the nine
keys listed below. Example actual-baseline *owner review scaffold*:
it records ignorance, not owner assent. All evidence states unknown.
For a generated model of a future declaration use generated_example; do not
mix it with real review. Allowed proposed paths are undecided, defer,
permissive_if_authorized, service_if_authorized, transfer_if_authorized.

    {"schema":"quantai-rights-decision-checklist-v1","mode":"owner_declared_review","revision":"fa67c738217d6b3a371e5f530858edfe8cb413a5","proposed_path":"undecided","gates":{"title":{"state":"unknown","private_evidence_sha256":null},"root_license":{"state":"unresolved","private_evidence_sha256":null},"dependency_obligations":{"state":"unknown","private_evidence_sha256":null},"third_party_materials":{"state":"unknown","private_evidence_sha256":null},"data_and_derived_rights":{"state":"unknown","private_evidence_sha256":null},"customer_data":{"state":"unknown","private_evidence_sha256":null},"distribution_scope":{"state":"unknown","private_evidence_sha256":null},"owner_decision":{"state":"unknown","private_evidence_sha256":null},"external_legal_review":{"state":"unknown","private_evidence_sha256":null}}}

A gate may be unknown, unresolved, owner_declaration, or
external_review_declared. Unknown/unresolved requires null commitment;
a declaration requires the independently retained SHA-256 of its private
supporting document or evidence manifest. The tool does not open it or
verify that the digest is actually independently recorded, its scope,
contents, issuer or signature. In owner_decision only owner_declaration
is an admissible affirmative type; in external_legal_review only
external_review_declared. No affirmative approval/review on deferred or
unspecified scope. A documented exclusion can be described in the
separate private evidence file, but no automatic waiver occurs here.
All declarations remain pending external verification, even if complete.

Use the existing Python runtime and exact Git commit, not a mutable branch.

    python scripts/review_rights_decision.py create --repo <trusted-local-repo> --revision <full-commit> --source <private-checklist.json> --source-sha256 <pin> --directory <fresh-output>

Record the independent private proof SHA-256, then:

    python scripts/review_rights_decision.py verify --repo <trusted-local-repo> --revision <full-commit> --source <private-checklist.json> --source-sha256 <pin> --directory <existing-output> --expected-private-proof-sha256 <proof-pin>

The deterministic summary JSON and HTML omit revision, private evidence
hashes, paths, identities, agreements and sensitive terms. The separate
PRIVATE-decision-proof.json includes exact revision/tree/checklist and
summary commitments; keep locally. Verification checks exact recomposition
and inventory from pinned source bytes and Git. It cannot verify rights,
authenticity of legal evidence, legal applicability or actual permission.
Unknown and unresolved gates remain blocked, root license filename absence
is an explicit independent remediation flag, and all output authorizations
remain false even for all affirmative declarations. No external sharing.

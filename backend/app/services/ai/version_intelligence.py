"""Multi-Version Resume Intelligence Engine (Module 10 / Phase 7).

Provides:
- Role-specific version generation strictly grounded in the master candidate profile (T10.1)
- Multi-version comparison against a target JD with closest-fit vs. new-version recommendation (T10.2–T10.4)
- Cross-version factual consistency verification against master profile (T10.5)
- Structured revision diffing across versions
"""

import copy
from typing import Any

from app.models.candidate_profile import CandidateProfile
from app.schemas.job_description import CategorizedRequirements, WeightsConfig
from app.schemas.parser import (
    ParsedCertification,
    ParsedContactInfo,
    ParsedEducation,
    ParsedProject,
    ParsedResumeStructuredData,
    ParsedSkill,
    ParsedWorkExperience,
)
from app.schemas.version_intelligence import (
    ConsistencyReport,
    ConsistencyViolation,
    VersionCompareResponse,
    VersionDiffResponse,
    VersionMatchEntry,
)
from app.services.ai.evaluator import AIEvaluator
from app.services.ai.integrity_validator import IntegrityValidator
from app.services.ai.semantic_matcher import SemanticMatcher


class VersionIntelligenceEngine:
    """Core intelligence engine for multi-version resume generation, comparison, and consistency."""

    @staticmethod
    def profile_to_structured_resume(
        profile: CandidateProfile,
        full_name: str = "",
        email: str = "",
    ) -> ParsedResumeStructuredData:
        """Converts CandidateProfile ORM model to normalized ParsedResumeStructuredData."""
        contact_raw = profile.contact_info or {}
        contact = ParsedContactInfo(
            full_name=full_name or str(contact_raw.get("full_name", "") or ""),
            email=email or str(contact_raw.get("email", "") or ""),
            phone=str(contact_raw.get("phone", "") or ""),
            location=str(contact_raw.get("location", "") or ""),
            linkedin_url=str(contact_raw.get("linkedin_url", "") or ""),
            github_url=str(contact_raw.get("github_url", "") or ""),
            portfolio_url=str(contact_raw.get("portfolio_url", "") or ""),
        )

        skills = [
            ParsedSkill(
                name=str(s.get("name", "")),
                category=s.get("category", "technical")
                if s.get("category") in ("technical", "soft", "domain", "tool")
                else "technical",
                proficiency=s.get("proficiency", "intermediate")
                if s.get("proficiency") in ("beginner", "intermediate", "expert")
                else "intermediate",
            )
            for s in (profile.skills or [])
            if isinstance(s, dict) and s.get("name")
        ]

        experience = [
            ParsedWorkExperience(
                id=str(e.get("id", "") or ""),
                company=str(e.get("company", "") or ""),
                title=str(e.get("title", "") or ""),
                location=str(e.get("location", "") or ""),
                start_date=str(e.get("start_date", "") or ""),
                end_date=str(e.get("end_date", "") or ""),
                is_current=bool(e.get("is_current", False)),
                bullets=[str(b) for b in (e.get("bullets") or []) if b],
                technologies=[str(t) for t in (e.get("technologies") or []) if t],
            )
            for e in (profile.experience or [])
            if isinstance(e, dict)
        ]

        education = [
            ParsedEducation(
                id=str(ed.get("id", "") or ""),
                institution=str(ed.get("institution", "") or ""),
                degree=str(ed.get("degree", "") or ""),
                field_of_study=str(ed.get("field_of_study", "") or ""),
                start_date=str(ed.get("start_date", "") or ""),
                end_date=str(ed.get("end_date", "") or ""),
                grade=str(ed.get("grade", "") or ""),
            )
            for ed in (profile.education or [])
            if isinstance(ed, dict)
        ]

        projects = [
            ParsedProject(
                id=str(p.get("id", "") or ""),
                title=str(p.get("title", "") or ""),
                description=str(p.get("description", "") or ""),
                technologies=[str(t) for t in (p.get("technologies") or []) if t],
                bullets=[str(b) for b in (p.get("bullets") or []) if b],
                repo_url=str(p.get("repo_url", "") or ""),
                demo_url=str(p.get("demo_url", "") or ""),
            )
            for p in (profile.projects or [])
            if isinstance(p, dict)
        ]

        certifications = [
            ParsedCertification(
                id=str(c.get("id", "") or ""),
                name=str(c.get("name", "") or ""),
                issuer=str(c.get("issuer", "") or ""),
                issue_date=str(c.get("issue_date", "") or ""),
                credential_id=str(c.get("credential_id", "") or ""),
                url=str(c.get("url", "") or ""),
            )
            for c in (profile.certifications or [])
            if isinstance(c, dict)
        ]

        return ParsedResumeStructuredData(
            personal_info=contact,
            summary=profile.summary or "",
            experience=experience,
            education=education,
            skills=skills,
            projects=projects,
            certifications=certifications,
        )

    @classmethod
    def generate_role_version(
        cls,
        master: ParsedResumeStructuredData,
        target_role: str,
        jd: CategorizedRequirements | None = None,
    ) -> tuple[ParsedResumeStructuredData, list[str]]:
        """
        Generates a role-specific resume version from the master profile (T10.1).
        Prioritizes and reorders verified skills, bullets, and projects without ever
        altering factual anchors (employers, dates, degrees) or inventing skills.
        """
        tailored = copy.deepcopy(master)
        highlights: list[str] = []

        # Collect role/JD relevance tokens
        role_tokens = set(SemanticMatcher.normalize_token(target_role).split())
        jd_terms: set[str] = set(role_tokens)
        if jd:
            for term in (
                jd.required_skills + jd.preferred_skills + jd.tools_and_technologies + jd.keywords
            ):
                jd_terms.add(SemanticMatcher.normalize_token(term))

        def score_text_relevance(text: str) -> float:
            if not text:
                return 0.0
            norm = SemanticMatcher.normalize_token(text)
            hits = sum(1.0 for t in jd_terms if len(t) > 1 and t in norm)
            sim = SemanticMatcher.compute_cosine_similarity(
                text, f"{target_role} {' '.join(jd_terms)}"
            )
            return hits * 2.0 + sim * 5.0

        # 1. Prioritize skills matching target role / JD first (keeping all verified skills)
        if tailored.skills:
            scored_skills = sorted(
                tailored.skills,
                key=lambda s: (
                    1 if SemanticMatcher.normalize_token(s.name) in jd_terms else 0,
                    score_text_relevance(s.name),
                ),
                reverse=True,
            )
            tailored.skills = scored_skills
            top_skill_names = [s.name for s in scored_skills[:5]]
            if top_skill_names:
                highlights.append(
                    f"Prioritized verified skills for {target_role}: {', '.join(top_skill_names)}"
                )

        # 2. Prioritize bullets inside each experience entry (preserve employer/title/dates verbatim)
        for exp in tailored.experience:
            if len(exp.bullets) > 1:
                exp.bullets = sorted(
                    exp.bullets,
                    key=lambda b: (
                        score_text_relevance(b)
                        + (1.5 if IntegrityValidator.extract_metrics(b) else 0.0)
                    ),
                    reverse=True,
                )

        # 3. Prioritize projects by target role relevance
        if len(tailored.projects) > 1:
            tailored.projects = sorted(
                tailored.projects,
                key=lambda p: score_text_relevance(
                    f"{p.title} {p.description} {' '.join(p.technologies)} {' '.join(p.bullets)}"
                ),
                reverse=True,
            )
            highlights.append(
                f"Highlighted most relevant project first: '{tailored.projects[0].title}'"
            )

        # 4. Generate grounded role-tailored summary validated by IntegrityValidator
        relevant_skills = [
            s.name
            for s in tailored.skills
            if SemanticMatcher.normalize_token(s.name) in jd_terms
            or score_text_relevance(s.name) > 0.5
        ][:5]
        if not relevant_skills:
            relevant_skills = [s.name for s in tailored.skills[:5]]

        anchor_title = (
            tailored.experience[0].title
            if tailored.experience and tailored.experience[0].title
            else target_role
        )
        candidate_summary = f"{anchor_title} targeting {target_role} roles"
        if relevant_skills:
            candidate_summary += f", with verified experience in {', '.join(relevant_skills)}"
        if tailored.projects:
            candidate_summary += f" and project work including {tailored.projects[0].title}"
        candidate_summary += "."

        full_corpus = IntegrityValidator.collect_candidate_corpus(master)
        check = IntegrityValidator.validate_rewrite(
            suggested_text=candidate_summary,
            original_text=master.summary,
            resume=master,
            scope_corpus=full_corpus,
            traceable_source="Master candidate profile",
        )
        if check.is_grounded:
            tailored.summary = candidate_summary
            highlights.append(f"Generated fact-grounded summary tailored for '{target_role}'.")

        return tailored, highlights

    @classmethod
    def check_consistency(
        cls,
        master: ParsedResumeStructuredData,
        versions: list[tuple[Any, str, ParsedResumeStructuredData]],
    ) -> ConsistencyReport:
        """
        Verifies no version contradicts the master profile or another version on facts
        such as employers, employment dates, degrees, or unverified skills (T10.5).
        """
        contradictions: list[ConsistencyViolation] = []

        # Build canonical master fact lookups
        master_roles: dict[tuple[str, str], tuple[str, str]] = {}
        master_companies: dict[str, list[tuple[str, str, str]]] = {}
        for exp in master.experience:
            comp_key = exp.company.strip().lower()
            title_key = exp.title.strip().lower()
            if comp_key or title_key:
                master_roles[(comp_key, title_key)] = (
                    exp.start_date.strip(),
                    (exp.end_date or "").strip(),
                )
                master_companies.setdefault(comp_key, []).append(
                    (title_key, exp.start_date.strip(), (exp.end_date or "").strip())
                )

        master_edu: dict[str, tuple[str, str, str]] = {}
        for ed in master.education:
            inst_key = ed.institution.strip().lower()
            if inst_key:
                master_edu[inst_key] = (
                    ed.degree.strip().lower(),
                    ed.start_date.strip(),
                    (ed.end_date or "").strip(),
                )

        master_certs = {c.name.strip().lower() for c in master.certifications if c.name}
        master_verified_techs = IntegrityValidator.collect_verified_technologies(master)
        master_skill_names = {s.name.strip().lower() for s in master.skills if s.name}

        # Track cross-version employer dates to detect contradictions even if master has extras
        cross_version_dates: dict[tuple[str, str], tuple[str, str, str]] = {}

        for resume_id, label, v_data in versions:
            # 1. Check Experience (Employer, Title, Dates)
            for exp in v_data.experience:
                comp_key = exp.company.strip().lower()
                title_key = exp.title.strip().lower()
                v_start = exp.start_date.strip()
                v_end = (exp.end_date or "").strip()

                if master_roles:
                    if (comp_key, title_key) in master_roles:
                        m_start, m_end = master_roles[(comp_key, title_key)]
                        if (m_start and v_start and m_start != v_start) or (
                            m_end and v_end and m_end.lower() != v_end.lower()
                        ):
                            contradictions.append(
                                ConsistencyViolation(
                                    resume_id=resume_id,
                                    version_label=label,
                                    field="employment_dates",
                                    master_value=f"{exp.company} ({m_start} – {m_end})",
                                    version_value=f"{exp.company} ({v_start} – {v_end})",
                                    severity="critical",
                                    message=(
                                        f"Employment dates for '{exp.title} at {exp.company}' "
                                        f"in '{label}' contradict the master profile."
                                    ),
                                )
                            )
                    elif comp_key not in master_companies:
                        contradictions.append(
                            ConsistencyViolation(
                                resume_id=resume_id,
                                version_label=label,
                                field="employer",
                                master_value="Not present in master profile",
                                version_value=f"{exp.title} at {exp.company}",
                                severity="critical",
                                message=(
                                    f"Employer '{exp.company}' in '{label}' does not exist "
                                    f"in the candidate's master profile."
                                ),
                            )
                        )
                    else:
                        # Same company, verify title/dates didn't contradict
                        m_entries = master_companies[comp_key]
                        if not any(t == title_key for t, _, _ in m_entries):
                            contradictions.append(
                                ConsistencyViolation(
                                    resume_id=resume_id,
                                    version_label=label,
                                    field="employer",
                                    master_value=", ".join(t for t, _, _ in m_entries),
                                    version_value=title_key,
                                    severity="warning",
                                    message=(
                                        f"Role title '{exp.title}' at '{exp.company}' in "
                                        f"'{label}' differs from master profile."
                                    ),
                                )
                            )

                # Cross-version date consistency
                if comp_key and title_key:
                    if (comp_key, title_key) in cross_version_dates:
                        prev_label, prev_s, prev_e = cross_version_dates[(comp_key, title_key)]
                        if (prev_s and v_start and prev_s != v_start) or (
                            prev_e and v_end and prev_e.lower() != v_end.lower()
                        ):
                            contradictions.append(
                                ConsistencyViolation(
                                    resume_id=resume_id,
                                    version_label=label,
                                    field="employment_dates",
                                    master_value=f"{prev_label}: {prev_s} – {prev_e}",
                                    version_value=f"{label}: {v_start} – {v_end}",
                                    severity="critical",
                                    message=(
                                        f"Dates for '{exp.title} at {exp.company}' differ "
                                        f"between '{prev_label}' and '{label}'."
                                    ),
                                )
                            )
                    else:
                        cross_version_dates[(comp_key, title_key)] = (label, v_start, v_end)

            # 2. Check Education (Institution, Degree, Dates)
            if master_edu:
                for ed in v_data.education:
                    inst_key = ed.institution.strip().lower()
                    deg_key = ed.degree.strip().lower()
                    if inst_key not in master_edu:
                        contradictions.append(
                            ConsistencyViolation(
                                resume_id=resume_id,
                                version_label=label,
                                field="education",
                                master_value="Not present in master profile",
                                version_value=f"{ed.degree} — {ed.institution}",
                                severity="critical",
                                message=(
                                    f"Education institution '{ed.institution}' in '{label}' "
                                    f"is missing from the master profile."
                                ),
                            )
                        )
                    else:
                        m_deg, m_s, m_e = master_edu[inst_key]
                        if m_deg and deg_key and m_deg != deg_key:
                            contradictions.append(
                                ConsistencyViolation(
                                    resume_id=resume_id,
                                    version_label=label,
                                    field="education",
                                    master_value=m_deg,
                                    version_value=deg_key,
                                    severity="critical",
                                    message=(
                                        f"Degree at '{ed.institution}' in '{label}' "
                                        f"contradicts master profile degree '{m_deg}'."
                                    ),
                                )
                            )
                        v_e = (ed.end_date or "").strip()
                        if m_e and v_e and m_e.lower() != v_e.lower():
                            contradictions.append(
                                ConsistencyViolation(
                                    resume_id=resume_id,
                                    version_label=label,
                                    field="education",
                                    master_value=f"{ed.institution} ({m_s} – {m_e})",
                                    version_value=f"{ed.institution} ({ed.start_date} – {v_e})",
                                    severity="critical",
                                    message=(
                                        f"Graduation date at '{ed.institution}' in '{label}' "
                                        f"contradicts master profile."
                                    ),
                                )
                            )

            # 3. Check Certifications
            if master_certs:
                for cert in v_data.certifications:
                    if cert.name and cert.name.strip().lower() not in master_certs:
                        contradictions.append(
                            ConsistencyViolation(
                                resume_id=resume_id,
                                version_label=label,
                                field="certification",
                                master_value="Not in master certifications",
                                version_value=cert.name,
                                severity="critical",
                                message=(
                                    f"Certification '{cert.name}' in '{label}' is not verified "
                                    f"in the master profile."
                                ),
                            )
                        )

            # 4. Check Skills against Master Profile verified technologies
            if master_verified_techs or master_skill_names:
                allowed_skills = master_verified_techs | master_skill_names
                for sk in v_data.skills:
                    sk_low = sk.name.strip().lower()
                    aliases = IntegrityValidator._expand_strict_aliases(sk_low)
                    if sk_low and not (aliases & allowed_skills):
                        contradictions.append(
                            ConsistencyViolation(
                                resume_id=resume_id,
                                version_label=label,
                                field="skill_technology",
                                master_value="Not present in master profile",
                                version_value=sk.name,
                                severity="warning",
                                message=(
                                    f"Skill '{sk.name}' in '{label}' was not found in the "
                                    f"candidate's master profile."
                                ),
                            )
                        )

        return ConsistencyReport(
            is_consistent=len(contradictions) == 0,
            checked_versions_count=len(versions),
            contradictions=contradictions,
            verified_facts_summary={
                "master_employers": len(master_roles),
                "master_education_entries": len(master_edu),
                "master_certifications": len(master_certs),
                "master_verified_skills": len(master_skill_names),
            },
        )

    @classmethod
    async def compare_versions(
        cls,
        versions: list[tuple[Any, str, str | None, bool, int, ParsedResumeStructuredData]],
        jd: CategorizedRequirements,
        weights: WeightsConfig | None = None,
        fit_threshold: float = 70.0,
    ) -> VersionCompareResponse:
        """
        Compares multiple resume versions against a target JD (T10.2–T10.4),
        identifying the closest fit or flagging that none fit well and a new version is needed.
        """
        entries: list[VersionMatchEntry] = []

        for resume_id, title, target_role, is_master, ver_num, structured_data in versions:
            eval_out = await AIEvaluator.evaluate(
                resume=structured_data,
                jd=jd,
                weights=weights,
                force_nlp_only=True,
            )
            score = float(eval_out["composite_score"])
            skill_gap = eval_out["skill_gap_analysis"]
            req_cov = float(skill_gap.summary.required_coverage_pct)
            overall_cov = float(skill_gap.summary.overall_coverage_pct)

            strong = [s.name for s in skill_gap.skills if s.match_status == "strong_match"]
            partial = [s.name for s in skill_gap.skills if s.match_status == "partial_match"]
            missing = [s.name for s in skill_gap.skills if s.match_status == "missing"]
            gap_changes = list(eval_out.get("recommendations", []))[:4]

            has_required_skills = any(s.importance == "required" for s in skill_gap.skills)
            is_fit = score >= fit_threshold and (not has_required_skills or req_cov >= 55.0)

            entries.append(
                VersionMatchEntry(
                    resume_id=resume_id,
                    title=title,
                    target_role=target_role,
                    is_master=is_master,
                    version_number=ver_num,
                    match_score=score,
                    required_skill_coverage_pct=req_cov,
                    overall_skill_coverage_pct=overall_cov,
                    strong_matched_skills=strong,
                    partial_matched_skills=partial,
                    missing_skills=missing,
                    gap_closing_changes=gap_changes,
                    is_good_fit=is_fit,
                )
            )

        # Rank best match first
        entries.sort(
            key=lambda e: (e.match_score, e.required_skill_coverage_pct),
            reverse=True,
        )

        best = entries[0] if entries else None
        if best and best.is_good_fit:
            action = "use_existing_version"
            no_good_fit = False
            reason = (
                f"Existing version '{best.title}' is a strong fit for '{jd.job_title}' "
                f"({best.match_score}% match, {best.required_skill_coverage_pct}% required skill coverage). "
                f"No brand-new version is required; apply the minor gap-closing tweaks below if applicable."
            )
            gap_actions = best.gap_closing_changes
        else:
            action = "create_new_version"
            no_good_fit = True
            best_score_str = f"{best.match_score}%" if best else "0%"
            missing_preview = ", ".join((best.missing_skills if best else jd.required_skills)[:5])
            reason = (
                f"None of the {len(entries)} existing resume version(s) fit '{jd.job_title}' well "
                f"(highest match was {best_score_str}, below the {fit_threshold}% threshold). "
                f"Recommend generating a new role-specific version from your master profile"
                + (f" emphasizing: {missing_preview}." if missing_preview else ".")
            )
            gap_actions = (
                best.gap_closing_changes
                if best
                else [
                    f"Create a dedicated resume version targeting '{jd.job_title}' from your master profile."
                ]
            )

        return VersionCompareResponse(
            target_job_title=jd.job_title or "Target Role",
            company=jd.company,
            compared_count=len(entries),
            fit_threshold=fit_threshold,
            recommendation_action=action,  # type: ignore[arg-type]
            no_good_fit=no_good_fit,
            recommended_resume_id=best.resume_id if best else None,
            recommended_title=best.title if best else None,
            recommended_match_score=best.match_score if best else None,
            recommendation_reason=reason,
            gap_closing_changes=gap_actions,
            versions=entries,
        )

    @classmethod
    def compute_diff(
        cls,
        left_raw: dict[str, Any],
        right_raw: dict[str, Any],
        left_label: str,
        right_label: str,
    ) -> VersionDiffResponse:
        """Computes a structured diff between two resume JSON snapshots."""
        left_summary = str(left_raw.get("summary") or "").strip()
        right_summary = str(right_raw.get("summary") or "").strip()

        left_skills = {
            str(s.get("name", "")).strip()
            for s in (left_raw.get("skills") or [])
            if isinstance(s, dict) and s.get("name")
        }
        right_skills = {
            str(s.get("name", "")).strip()
            for s in (right_raw.get("skills") or [])
            if isinstance(s, dict) and s.get("name")
        }

        left_projects = {
            str(p.get("title", "")).strip()
            for p in (left_raw.get("projects") or [])
            if isinstance(p, dict) and p.get("title")
        }
        right_projects = {
            str(p.get("title", "")).strip()
            for p in (right_raw.get("projects") or [])
            if isinstance(p, dict) and p.get("title")
        }

        # Experience bullet comparison
        exp_changes: list[str] = []
        left_exp = {
            f"{e.get('title', '')} @ {e.get('company', '')}": e.get("bullets") or []
            for e in (left_raw.get("experience") or [])
            if isinstance(e, dict)
        }
        right_exp = {
            f"{e.get('title', '')} @ {e.get('company', '')}": e.get("bullets") or []
            for e in (right_raw.get("experience") or [])
            if isinstance(e, dict)
        }

        for role_key in sorted(set(left_exp.keys()) | set(right_exp.keys())):
            if role_key not in left_exp:
                exp_changes.append(f"Added role: {role_key}")
            elif role_key not in right_exp:
                exp_changes.append(f"Removed role: {role_key}")
            elif left_exp[role_key] != right_exp[role_key]:
                exp_changes.append(f"Updated/reordered bullets in {role_key}")

        left_order = [str(x) for x in (left_raw.get("section_order") or [])]
        right_order = [str(x) for x in (right_raw.get("section_order") or [])]

        return VersionDiffResponse(
            left_label=left_label,
            right_label=right_label,
            summary_changed=(left_summary != right_summary),
            left_summary=left_summary,
            right_summary=right_summary,
            added_skills=sorted(right_skills - left_skills),
            removed_skills=sorted(left_skills - right_skills),
            added_projects=sorted(right_projects - left_projects),
            removed_projects=sorted(left_projects - right_projects),
            experience_changes=exp_changes,
            section_order_changed=(left_order != right_order),
            left_section_order=left_order,
            right_section_order=right_order,
        )

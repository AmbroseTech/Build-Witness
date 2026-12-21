from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.content import AIGenerationJob, AIUsageRecord, VoiceProfile, WritingSample
from app.models.projects import Project
from app.models.stories import Story

PLATFORM_CONFIG: dict[str, dict[str, Any]] = {
    "x_post": {"label": "X Post", "max_chars": 280, "is_thread": False},
    "x_thread": {"label": "X Thread", "max_chars": 280, "is_thread": True},
    "linkedin_post": {"label": "LinkedIn Post", "max_chars": 3000, "is_thread": False},
    "reddit_post": {"label": "Reddit Post", "max_chars": 10000, "is_thread": False},
    "devto_article": {"label": "Dev.to Article", "max_chars": 25000, "is_thread": False},
    "blog_post": {"label": "Blog Post", "max_chars": 30000, "is_thread": False},
    "newsletter": {"label": "Newsletter Edition", "max_chars": 15000, "is_thread": False},
    "product_update": {"label": "Product Update", "max_chars": 5000, "is_thread": False},
    "changelog": {"label": "Changelog", "max_chars": 5000, "is_thread": False},
    "launch_announcement": {"label": "Launch Announcement", "max_chars": 4000, "is_thread": False},
    "technical_explanation": {"label": "Technical Explanation", "max_chars": 8000, "is_thread": False},
    "tutorial": {"label": "Tutorial", "max_chars": 20000, "is_thread": False},
    "video_script": {"label": "Short Video Script", "max_chars": 3000, "is_thread": False},
    "progress_report": {"label": "Progress Report", "max_chars": 6000, "is_thread": False},
    "case_study": {"label": "Portfolio Case Study", "max_chars": 15000, "is_thread": False},
}

CONTENT_MODES = [
    "technical_storytelling",
    "build_in_public",
    "lessons_learned",
    "problem_and_solution",
    "behind_the_scenes",
    "founder_update",
    "product_announcement",
    "educational",
    "personal_reflection",
    "open_source_story",
    "failure_and_recovery",
    "project_milestone",
]

AI_CLICHES = [
    "game-changer",
    "game changer",
    "revolutionary",
    "unlock the power",
    "delve into",
    "in today's fast-paced world",
    "supercharge your",
    "skyrocket",
    "10x your",
    "let's dive in",
]


@dataclass
class AIResponse:
    text: str
    provider: str
    model_name: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


def check_ai_provider_health() -> dict[str, Any]:
    settings = get_settings()
    if settings.ai_provider == "ollama":
        try:
            with httpx.Client(timeout=2.5) as client:
                resp = client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
                if resp.status_code == 200:
                    models = [m.get("name") for m in resp.json().get("models", [])]
                    return {
                        "provider": "ollama",
                        "configured_model": settings.ollama_model,
                        "status": "healthy",
                        "available_models": models,
                        "fallback_ready": True,
                    }
        except Exception:
            pass
        return {
            "provider": "ollama",
            "configured_model": settings.ollama_model,
            "status": "unavailable_using_fallback",
            "available_models": [],
            "fallback_ready": True,
        }
    if settings.ai_provider == "openai":
        return {
            "provider": "openai",
            "configured_model": settings.openai_model,
            "status": "configured" if settings.openai_api_key else "missing_api_key_using_fallback",
            "fallback_ready": True,
        }
    return {
        "provider": "fallback",
        "configured_model": "deterministic-v1",
        "status": "healthy",
        "fallback_ready": True,
    }


def _call_external_llm(system_prompt: str, user_prompt: str) -> AIResponse | None:
    settings = get_settings()
    if settings.ai_provider == "fallback":
        return None

    if settings.ai_provider == "ollama":
        try:
            with httpx.Client(timeout=settings.ai_request_timeout_seconds) as client:
                resp = client.post(
                    f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                    json={
                        "model": settings.ollama_model,
                        "stream": False,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    content = (data.get("message") or {}).get("content", "").strip()
                    if content:
                        return AIResponse(
                            text=content,
                            provider="ollama",
                            model_name=settings.ollama_model,
                            prompt_tokens=int(data.get("prompt_eval_count", 0)),
                            completion_tokens=int(data.get("eval_count", 0)),
                        )
        except Exception:
            return None

    if settings.ai_provider == "openai" and settings.openai_api_key:
        try:
            with httpx.Client(timeout=settings.ai_request_timeout_seconds) as client:
                resp = client.post(
                    f"{settings.openai_base_url.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    json={
                        "model": settings.openai_model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    content = data["choices"][0]["message"]["content"].strip()
                    usage = data.get("usage") or {}
                    return AIResponse(
                        text=content,
                        provider="openai",
                        model_name=settings.openai_model,
                        prompt_tokens=int(usage.get("prompt_tokens", 0)),
                        completion_tokens=int(usage.get("completion_tokens", 0)),
                    )
        except Exception:
            return None
    return None


def assemble_context(
    project: Project | None,
    story: Story | None,
    voice: VoiceProfile | None,
    custom_idea: str | None = None,
) -> dict[str, Any]:
    facts: list[str] = []
    if story:
        facts.extend(story.confirmed_facts or [])
        if story.user_context:
            facts.append(f"Builder context: {story.user_context}")
    if custom_idea:
        facts.append(f"Idea: {custom_idea}")

    return {
        "project_name": project.name if project else "Current Build",
        "project_description": (project.description or "") if project else "",
        "technologies": (project.technologies or []) if project else [],
        "story_title": story.title if story else (custom_idea or "Recent engineering progress"),
        "story_summary": story.summary if story else (custom_idea or ""),
        "facts": facts[:8],
        "voice": {
            "tone": voice.preferred_tone if voice else "authentic_technical",
            "formality": voice.formality if voice else "conversational",
            "technical_depth": voice.technical_depth if voice else "balanced",
            "sentence_length": voice.sentence_length if voice else "medium",
            "preferred_phrases": (voice.preferred_phrases or []) if voice else [],
            "avoided_words": (voice.avoided_words or []) if voice else [],
        },
    }


def _apply_voice_constraints(text: str, voice: dict[str, Any]) -> str:
    result = text
    for word in voice.get("avoided_words", []):
        if word and word.strip():
            result = re.sub(re.escape(word.strip()), "", result, flags=re.IGNORECASE)
    return re.sub(r"[ \t]{2,}", " ", result).strip()


def _deterministic_generate(
    ctx: dict[str, Any], platform: str, mode: str, tone: str, content_length: str
) -> tuple[str, list[str]]:
    project_name = ctx["project_name"]
    title = ctx["story_title"]
    facts = ctx["facts"] or [title]
    strip_prefix = lambda s: re.sub(r"^\[[^\]]+\]\s*", "", s)
    first_fact = strip_prefix(facts[0])
    bullet_facts = "\n".join(f"- {strip_prefix(f)}" for f in facts[:4])
    tech = ", ".join(ctx["technologies"][:4])
    phrase = (ctx["voice"].get("preferred_phrases") or [""])[0]
    opener = f"{phrase} " if phrase else ""

    if platform == "x_post":
        body = f"{opener}Shipped an update on {project_name}: {first_fact}."
        if len(facts) > 1 and len(body) < 200:
            body += f" Grounded in {len(facts)} real build events."
        body = _apply_voice_constraints(body, ctx["voice"])
        return body[:278], []

    if platform == "x_thread":
        posts = [
            f"1/ {opener}Build update on {project_name}: {title}"[:278],
            f"2/ What actually shipped:\n{first_fact}"[:278],
        ]
        if len(facts) > 1:
            second = re.sub(r"^\[[^\]]+\]\s*", "", facts[1])
            posts.append(f"3/ Next detail from the repo: {second}"[:278])
        posts.append(
            f"{len(posts) + 1}/ Tech stack: {tech or 'modern web stack'}. What would you improve next?"[:278]
        )
        posts = [_apply_voice_constraints(p, ctx["voice"]) for p in posts]
        return "\n\n---\n\n".join(posts), posts

    if platform == "linkedin_post":
        body = (
            f"{opener}Working on {project_name} ({mode.replace('_', ' ')}).\n\n"
            f"Here is what we actually built and verified:\n{bullet_facts}\n\n"
            f"Why it matters: {ctx['story_summary'] or first_fact}\n\n"
            f"Stack involved: {tech or 'TypeScript & Python'}.\n"
            f"Curious how other builders approach this trade-off?"
        )
        return _apply_voice_constraints(body, ctx["voice"]), []

    if platform in ("devto_article", "blog_post", "tutorial", "case_study"):
        body = (
            f"# {title}\n\n"
            f"## Context\n{ctx['project_description'] or f'Building {project_name} in public.'}\n\n"
            f"## What Changed\n{bullet_facts}\n\n"
            f"## Technical Notes\n{ctx['story_summary'] or first_fact}\n\n"
            f"Stack: {tech or 'Full-stack web'}.\n"
        )
        return _apply_voice_constraints(body, ctx["voice"]), []

    if platform == "changelog":
        body = f"## {project_name} — {title}\n\n### Verified Changes\n{bullet_facts}\n"
        return _apply_voice_constraints(body, ctx["voice"]), []

    body = (
        f"{opener}{title} ({project_name})\n\n"
        f"{ctx['story_summary'] or first_fact}\n\n"
        f"Verified highlights:\n{bullet_facts}"
    )
    return _apply_voice_constraints(body, ctx["voice"]), []


def generate_content(
    db: Session,
    workspace_id: str,
    user_id: str,
    platform: str,
    mode: str,
    tone: str,
    content_length: str,
    project: Project | None = None,
    story: Story | None = None,
    voice: VoiceProfile | None = None,
    custom_idea: str | None = None,
) -> tuple[str, list[str], AIResponse]:
    ctx = assemble_context(project, story, voice, custom_idea)
    plat_cfg = PLATFORM_CONFIG.get(platform, PLATFORM_CONFIG["x_post"])
    system_prompt = (
        "You are BuildWitness, a grounded technical storyteller. Write authentic build-in-public content "
        "using ONLY the confirmed facts provided. Never invent metrics, percentages, revenue, or user counts. "
        "Avoid generic AI hype and clichés."
    )
    user_prompt = (
        f"Platform: {plat_cfg['label']} (max {plat_cfg['max_chars']} chars per post)\n"
        f"Mode: {mode}\nTone: {tone}\nLength: {content_length}\n"
        f"Project: {ctx['project_name']}\nTitle: {ctx['story_title']}\n"
        f"Confirmed Facts:\n" + "\n".join(f"- {f}" for f in ctx["facts"])
    )

    llm_resp = _call_external_llm(system_prompt, user_prompt)
    if llm_resp:
        body = _apply_voice_constraints(llm_resp.text, ctx["voice"])
        thread_posts = [p.strip() for p in body.split("\n---\n") if p.strip()] if plat_cfg["is_thread"] else []
        ai_resp = llm_resp
    else:
        body, thread_posts = _deterministic_generate(ctx, platform, mode, tone, content_length)
        ai_resp = AIResponse(
            text=body,
            provider="fallback",
            model_name="deterministic-v1",
            prompt_tokens=len(user_prompt.split()),
            completion_tokens=len(body.split()),
        )

    db.add(
        AIGenerationJob(
            workspace_id=workspace_id,
            user_id=user_id,
            provider=ai_resp.provider,
            model_name=ai_resp.model_name,
            task_type=f"content:{platform}",
            status="completed",
        )
    )
    db.add(
        AIUsageRecord(
            workspace_id=workspace_id,
            user_id=user_id,
            provider=ai_resp.provider,
            model_name=ai_resp.model_name,
            task_type=f"content:{platform}",
            prompt_tokens=ai_resp.prompt_tokens,
            completion_tokens=ai_resp.completion_tokens,
        )
    )
    return body, thread_posts, ai_resp


def transform_draft_content(body: str, action: str, target_tone: str | None = None) -> str:
    clean = body.strip()
    if action == "shorten":
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
        return " ".join(sentences[: max(1, len(sentences) // 2)])
    if action == "expand":
        return f"{clean}\n\nWhat we learned along the way: keeping changes small and grounded in real tests made shipping predictable."
    if action == "improve_hook":
        first_line, *rest = clean.splitlines()
        hook = f"Real build update: {first_line.lstrip('# ').strip()}"
        return "\n".join([hook, *rest])
    if action == "simplify":
        return re.sub(r"\b(utilize|leverage|facilitate|architectural)\b", "use", clean, flags=re.IGNORECASE)
    if action == "add_technical_detail":
        return f"{clean}\n\nTechnical detail: backed by schema validation, automated tests, and deterministic state transitions."
    if action == "improve_clarity":
        return "\n".join(line.strip() for line in clean.splitlines())
    if action == "change_tone" and target_tone:
        return f"[{target_tone} tone] {clean}"
    return clean


def analyze_writing_samples(samples: list[WritingSample]) -> dict[str, Any]:
    if not samples:
        return {
            "sample_count": 0,
            "avg_sentence_words": 0,
            "uses_questions": False,
            "uses_bullets": False,
            "typical_opening": "",
            "note": "Add writing samples to infer stylistic tendencies. Voice profiles guide drafts but never claim to replicate a person.",
        }
    all_text = "\n".join(s.content for s in samples)
    sentences = [s.strip() for s in re.split(r"[.!?]+", all_text) if s.strip()]
    avg_words = round(sum(len(s.split()) for s in sentences) / max(1, len(sentences)), 1)
    uses_questions = "?" in all_text
    uses_bullets = any(line.strip().startswith(("-", "*", "•")) for line in all_text.splitlines())
    first_words = [s.content.strip().split(" ")[0] for s in samples if s.content.strip()]
    return {
        "sample_count": len(samples),
        "avg_sentence_words": avg_words,
        "sentence_length_bucket": "short" if avg_words < 12 else ("long" if avg_words > 22 else "medium"),
        "uses_questions": uses_questions,
        "uses_bullets": uses_bullets,
        "typical_opening": first_words[0] if first_words else "",
        "note": "Inferred from your uploaded writing samples. Review and adjust settings at any time.",
    }


def check_content_authenticity(body: str, evidence_refs: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    flags: list[dict[str, str]] = []
    lower = body.lower()

    for cliche in AI_CLICHES:
        if cliche in lower:
            flags.append(
                {
                    "type": "generic_ai_expression",
                    "severity": "medium",
                    "message": f"Generic expression detected: '{cliche}'. Replace with concrete details from your build.",
                }
            )

    if re.search(r"\b\d{2,3}%\s*(faster|improvement|growth|increase|boost)\b", lower) and not evidence_refs:
        flags.append(
            {
                "type": "unsupported_claim",
                "severity": "high",
                "message": "Numeric performance/growth claim found without attached evidence. Confirm the benchmark or remove the number.",
            }
        )

    if body.count("!") >= 4:
        flags.append(
            {
                "type": "excessive_hype",
                "severity": "low",
                "message": "Multiple exclamation marks can read as hype. Consider a calmer, technical tone.",
            }
        )

    if not evidence_refs:
        flags.append(
            {
                "type": "missing_evidence",
                "severity": "low",
                "message": "No linked activity evidence yet. Attaching a story or commit grounds the post.",
            }
        )

    score = max(0, 100 - sum(25 if f["severity"] == "high" else (12 if f["severity"] == "medium" else 6) for f in flags))
    return {
        "authenticity_score": score,
        "flags": flags,
        "disclaimer": "Quality heuristic only — checks for clichés, hype, and ungrounded claims, not AI authorship detection.",
    }

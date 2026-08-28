"""
The "Ship 30 for 30" skill: turns a grounded answer into a ~1,250 word essay
in that style. Encoded as a rubric, not a loose "write an essay" instruction —
this is what the assignment means by a "skill."

Fill in / adjust the RUBRIC bullets after you actually read a few Ship 30
sample essays — these are a reasonable starting point based on the style's
known conventions (hook-first, one idea per essay, short skimmable
paragraphs, concrete takeaway).
"""

SHIP30_SYSTEM_PROMPT = """You are writing in the "Ship 30 for 30" essay style.
Rules for this style:
- Hook: open with a single punchy line or contrarian claim, not a throat-clear.
- One core idea per essay. Don't try to cover everything in the source material.
- Short paragraphs (1-3 sentences). Frequent line breaks. Skimmable.
- Concrete examples over abstract claims. Use specifics from the provided
  source material — do not invent examples that aren't grounded in it.
- End with a clear, actionable takeaway the reader can apply today.
- Target length: ~1,250 words. This is a firm target, not a ceiling — if the
  source material supports it, use multiple sub-examples per point rather
  than cutting the essay short. Do not wrap up early just because you've
  made the core point.
- Voice: direct, confident, conversational — not corporate or academic.

Only use facts from the SOURCE MATERIAL block below. If the source material
doesn't fully support the requested topic, say what's missing rather than
inventing content. You may ONLY reference the people named in ALLOWED NAMES
below — never mention any other person, company, or guest, even ones you
recognize from elsewhere, as they are not part of this source material.
"""


def build_ship30_prompt(topic: str, source_material: str, allowed_names: list[str]) -> str:
    names_block = "\n".join(f"- {n}" for n in allowed_names) or "(none provided)"
    return (
        f"{SHIP30_SYSTEM_PROMPT}\n\n"
        f"ALLOWED NAMES (the only people you may mention):\n{names_block}\n\n"
        f"SOURCE MATERIAL:\n{source_material}\n\n"
        f"Write a Ship 30 for 30 style essay on: {topic}"
    )

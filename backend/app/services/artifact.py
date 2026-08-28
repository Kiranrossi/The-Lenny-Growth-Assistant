"""
Turns agent output into a safe artifact for the frontend's Artifact Viewer.
Agent output arrives as Markdown; this converts it to HTML (so headers,
bold, and lists render visually) and then sanitizes it. AI-generated
content is treated as UNTRUSTED input regardless of format: scripts,
event handlers, and iframes are stripped before it's ever sent to the
browser. The frontend ALSO renders it inside a sandboxed <iframe> as a
second layer of defense — see docs/architecture.md "Artifact security".
"""
import bleach
import markdown as md

ALLOWED_TAGS = [
    "p", "h1", "h2", "h3", "h4", "ul", "ol", "li", "strong", "em",
    "blockquote", "code", "pre", "table", "thead", "tbody", "tr", "th", "td",
    "a", "br", "hr", "div", "span",
]
ALLOWED_ATTRS = {"a": ["href", "title"], "*": ["class"]}

DOCUMENT_CSS = """
<style>
  body { font-family: -apple-system, sans-serif; line-height: 1.6;
         color: #1a1a1a; max-width: 680px; margin: 32px auto; padding: 0 20px; }
  h1 { font-size: 24px; border-bottom: 2px solid #eee; padding-bottom: 8px; }
  h2 { font-size: 18px; margin-top: 28px; color: #2a2a2a; }
  h3 { font-size: 15px; margin-top: 20px; }
  ul, ol { padding-left: 22px; }
  li { margin-bottom: 6px; }
  code { background: #f2f2f2; padding: 2px 5px; border-radius: 4px; font-size: 13px; }
  strong { color: #000; }
</style>
"""


def sanitize_artifact_html(raw_markdown: str) -> str:
    """Converts Markdown to HTML, sanitizes it, and wraps it with minimal
    styling so the artifact looks like a real document, not plain text."""
    html_body = md.markdown(raw_markdown, extensions=["extra", "sane_lists"])
    clean_body = bleach.clean(
        html_body,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        strip=True,
    )
    return f"<!DOCTYPE html><html><head>{DOCUMENT_CSS}</head><body>{clean_body}</body></html>"

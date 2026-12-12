"""Pure Markdown-to-HTML parser for Akai OS Assistant (Spec 030).

Standard-library-only module (`re`, `html`, `textwrap`, `typing`) designed for
zero-overhead execution in backend threads and deterministic `unittest`
verification without initializing Win32, COM, Mutex, or PyAudio.
"""

from __future__ import annotations

import html
import re
import textwrap
from typing import Dict, List, Optional, Tuple


_FENCED_CODE_RE = re.compile(
    r"^([ \t]*)```([a-zA-Z0-9_+#.-]*)[ \t]*\n([\s\S]*?)(?:^[ \t]*```[ \t]*(?:\n|$)|\Z)",
    re.MULTILINE,
)
_QUOTED_FENCED_CODE_RE = re.compile(
    r"^([ \t]*>[ \t]*)```([a-zA-Z0-9_+#.-]*)[ \t]*\n([\s\S]*?)^[ \t]*>[ \t]*```[ \t]*(?:\n|$)",
    re.MULTILINE,
)
_INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
_DISPLAY_DOLLAR_RE = re.compile(r"(?<!\\)\$\$([\s\S]+?)(?<!\\)\$\$")
_DISPLAY_BRACKET_RE = re.compile(r"\\\[([\s\S]+?)\\\]")
_INLINE_PAREN_RE = re.compile(r"\\\(([^\n]+?)\\\)")

_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_BOLD_STAR_RE = re.compile(r"\*\*(.+?)\*\*")
_BOLD_UNDER_RE = re.compile(r"__(.+?)__")
_ITALIC_STAR_RE = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")

_HEADER_RE = re.compile(r"^[ \t]*(#{1,6})[ \t]+(.*)$")
_HR_RE = re.compile(r"^[ \t]*([-\*_])(?:[ \t]*\1){2,}[ \t]*$")
_QUOTE_LINE_RE = re.compile(r"^[ \t]*&gt;[ \t]?(.*)$")
_CALLOUT_HEADER_RE = re.compile(
    r"^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\](?:\s+(.*))?$",
    re.IGNORECASE,
)
_CARD_RE = re.compile(r"^\[(\d+)\]\s+(.*)$")
_UL_RE = re.compile(r"^([ \t]*)[-\*•]\s+(.*)$")
_OL_RE = re.compile(r"^([ \t]*)(\d+)[\.\)]\s+(.*)$")
_CHECKLIST_PREFIX_RE = re.compile(r"^\[( |x|X)\]\s+(.*)$")
_GFM_CELL_SEP_RE = re.compile(r"^:?-{3,}:?$")

_STANDALONE_CODEBLOCK_RE = re.compile(r"^\x00CODEBLOCK:(\d+)\x00$")
_CURRENCY_PROSE_RE = re.compile(r"^\d+(?:[.,]\d+)?(?:\s+[a-zA-ZáéíóúñÁÉÍÓÚÑ]{2,}.*|\s*\|.*)$")

_COPY_ICON_SVG = (
    '<svg class="code-copy-icon" width="13" height="13" viewBox="0 0 24 24" '
    'fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>'
    '<path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>'
    '</svg>'
)

_CALLOUT_ICONS: Dict[str, str] = {
    "note": (
        '<svg class="callout-icon" width="14" height="14" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<circle cx="12" cy="12" r="10"></circle>'
        '<line x1="12" y1="16" x2="12" y2="12"></line>'
        '<line x1="12" y1="8" x2="12.01" y2="8"></line></svg>'
    ),
    "tip": (
        '<svg class="callout-icon" width="14" height="14" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M9 18h6"></path><path d="M10 22h4"></path>'
        '<path d="M15.09 14c.18-.98.65-1.74 1.41-2.5A4.65 4.65 0 0 0 18 8 '
        '6 6 0 0 0 6 8c0 1 .23 2.23 1.5 3.5A4.61 4.61 0 0 1 8.91 14"></path></svg>'
    ),
    "important": (
        '<svg class="callout-icon" width="14" height="14" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>'
        '<line x1="12" y1="7" x2="12" y2="11"></line>'
        '<line x1="12" y1="14" x2="12.01" y2="14"></line></svg>'
    ),
    "warning": (
        '<svg class="callout-icon" width="14" height="14" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path>'
        '<line x1="12" y1="9" x2="12" y2="13"></line>'
        '<line x1="12" y1="17" x2="12.01" y2="17"></line></svg>'
    ),
    "caution": (
        '<svg class="callout-icon" width="14" height="14" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<polygon points="7.86 2 16.14 2 22 7.86 22 16.14 16.14 22 7.86 22 2 16.14 2 7.86 7.86 2"></polygon>'
        '<line x1="12" y1="8" x2="12" y2="12"></line>'
        '<line x1="12" y1="16" x2="12.01" y2="16"></line></svg>'
    ),
}

_SAFE_URL_SCHEMES = ("https://", "http://", "file:///")
_UNSAFE_URL_SCHEMES = ("javascript:", "data:", "vbscript:")


def _is_safe_url(raw_url: str) -> bool:
    """Validate link URL against XSS schemes while preserving relative and local paths."""
    unescaped = html.unescape(raw_url)
    normalized = re.sub(r"[\x00-\x20]+", "", unescaped).lower()
    if not normalized:
        return False
    if normalized.startswith(_UNSAFE_URL_SCHEMES):
        return False
    if normalized.startswith(_SAFE_URL_SCHEMES) or normalized.startswith(("#", "/", "./", "../")):
        return True
    if ":" in normalized.split("/", 1)[0]:
        return False
    return True


def is_valid_inline_math(
    inner: str,
    before_char: str = "",
    after_char: str = "",
) -> bool:
    """Deterministic anti-false-positive heuristic for inline `$...$` expressions."""
    if not inner or "\n" in inner:
        return False
    if inner[0] in (" ", "\t", "$"):
        return False
    if inner[-1] in (" ", "\t", "\\"):
        return False
    if before_char and (before_char == "\\" or before_char.isascii() and before_char.isalnum()):
        return False
    if after_char and after_char.isascii() and after_char.isalnum():
        return False
    if inner[0].isdigit() and _CURRENCY_PROSE_RE.match(inner):
        return False
    return True


def _build_code_block_html(lang_raw: str, code_body: str) -> str:
    """Render an interactive fenced code block with copy button."""
    lang = lang_raw.strip() or "código"
    lang_escaped = html.escape(lang, quote=True)
    code_escaped = html.escape(code_body.strip("\n"), quote=False)
    return (
        f'<div class="code-block">'
        f'<div class="code-header">'
        f'<span class="code-lang">{lang_escaped}</span>'
        f'<button type="button" class="code-copy-btn" aria-label="Copiar código">'
        f'{_COPY_ICON_SVG}'
        f'<span class="code-copy-label">Copiar</span>'
        f'</button>'
        f'</div>'
        f'<pre class="code-content"><code>{code_escaped}</code></pre>'
        f'</div>'
    )


def _extract_code_blocks(text: str) -> Tuple[str, List[str]]:
    """Extract top-level and quoted fenced code blocks into collision-free placeholders."""
    code_blocks: List[str] = []

    def _replace_top(match: re.Match[str]) -> str:
        fence_indent = match.group(1) or ""
        lang_raw = match.group(2) or ""
        raw_body = match.group(3) or ""
        if fence_indent:
            raw_body = textwrap.dedent(raw_body)
        idx = len(code_blocks)
        code_blocks.append(_build_code_block_html(lang_raw, raw_body))
        return f"{fence_indent}\x00CODEBLOCK:{idx}\x00\n"

    text = _FENCED_CODE_RE.sub(_replace_top, text)

    def _replace_quoted(match: re.Match[str]) -> str:
        quote_prefix = match.group(1) or "> "
        lang_raw = match.group(2) or ""
        raw_body = match.group(3) or ""
        cleaned_lines = [
            re.sub(r"^[ \t]*>[ \t]?", "", line) for line in raw_body.splitlines()
        ]
        idx = len(code_blocks)
        code_blocks.append(_build_code_block_html(lang_raw, "\n".join(cleaned_lines)))
        return f"{quote_prefix}\x00CODEBLOCK:{idx}\x00\n"

    text = _QUOTED_FENCED_CODE_RE.sub(_replace_quoted, text)
    return text, code_blocks


def _extract_inline_dollar_math(segment: str, math_segments: List[str]) -> str:
    """Replace valid inline `$...$` expressions within `segment` with placeholders."""
    if "$" not in segment:
        return segment

    def _store_math(raw_expr: str) -> str:
        idx = len(math_segments)
        math_segments.append(raw_expr)
        return f"\x00MATH:{idx}\x00"

    out_parts: List[str] = []
    pos = 0
    length = len(segment)
    while pos < length:
        dollar_idx = segment.find("$", pos)
        if dollar_idx == -1:
            out_parts.append(segment[pos:])
            break
        out_parts.append(segment[pos:dollar_idx])
        before_char = segment[dollar_idx - 1] if dollar_idx > 0 else ""
        if before_char == "\\":
            out_parts.append("$")
            pos = dollar_idx + 1
            continue

        line_end = segment.find("\n", dollar_idx + 1)
        search_limit = length if line_end == -1 else line_end
        close_idx = segment.find("$", dollar_idx + 1, search_limit)
        if close_idx == -1:
            out_parts.append("$")
            pos = dollar_idx + 1
            continue

        inner = segment[dollar_idx + 1 : close_idx]
        after_char = segment[close_idx + 1] if close_idx + 1 < length else ""
        if is_valid_inline_math(inner, before_char=before_char, after_char=after_char):
            out_parts.append(_store_math(segment[dollar_idx : close_idx + 1]))
            pos = close_idx + 1
        else:
            out_parts.append("$")
            pos = dollar_idx + 1

    return "".join(out_parts)


def _extract_math_in_segment(segment: str, math_segments: List[str]) -> str:
    """Extract display/inline LaTeX delimiters safely within `segment`."""
    def _store_math(raw_expr: str) -> str:
        idx = len(math_segments)
        math_segments.append(raw_expr)
        return f"\x00MATH:{idx}\x00"

    segment = _DISPLAY_DOLLAR_RE.sub(lambda m: _store_math(m.group(0)), segment)
    segment = _DISPLAY_BRACKET_RE.sub(lambda m: _store_math(m.group(0)), segment)
    segment = _INLINE_PAREN_RE.sub(lambda m: _store_math(m.group(0)), segment)
    return _extract_inline_dollar_math(segment, math_segments)


def _detect_gfm_table_line_indices(lines: List[str]) -> set[int]:
    """Identify 0-based line indices belonging to valid GFM tables."""
    table_lines: set[int] = set()
    i = 0
    total = len(lines)
    while i < total:
        if "|" in lines[i] and i + 1 < total:
            alignments = _parse_table_alignments(lines[i + 1])
            if alignments is not None and len(_split_table_row(lines[i])) == len(alignments):
                table_lines.add(i)
                table_lines.add(i + 1)
                j = i + 2
                while j < total and not _is_table_break_line(lines[j].strip()):
                    table_lines.add(j)
                    j += 1
                i = j
                continue
        i += 1
    return table_lines


def _extract_inline_code_and_math(text: str) -> Tuple[str, List[str], List[str]]:
    """Protect inline code and valid LaTeX expressions from Markdown `*`/`_` formatting."""
    inline_codes: List[str] = []
    math_segments: List[str] = []

    def _replace_inline_code(match: re.Match[str]) -> str:
        idx = len(inline_codes)
        inline_codes.append(f'<code class="inline-code">{match.group(1)}</code>')
        return f"\x00INLINECODE:{idx}\x00"

    text = _INLINE_CODE_RE.sub(_replace_inline_code, text)

    lines = text.split("\n")
    gfm_table_lines = _detect_gfm_table_line_indices(lines)
    if not gfm_table_lines:
        return _extract_math_in_segment(text, math_segments), inline_codes, math_segments

    processed_lines: List[str] = []
    non_table_buf: List[str] = []

    def _flush_non_table() -> None:
        if non_table_buf:
            chunk = _extract_math_in_segment("\n".join(non_table_buf), math_segments)
            processed_lines.extend(chunk.split("\n"))
            non_table_buf.clear()

    for idx, line in enumerate(lines):
        if idx in gfm_table_lines:
            _flush_non_table()
            protected = line.replace(r"\|", "\x00PIPE\x00")
            math_start = len(math_segments)
            cells = protected.split("|")
            processed_cells = [
                _extract_math_in_segment(cell, math_segments) for cell in cells
            ]
            for m_idx in range(math_start, len(math_segments)):
                math_segments[m_idx] = math_segments[m_idx].replace("\x00PIPE\x00", "|")
            rebuilt = "|".join(processed_cells).replace("\x00PIPE\x00", r"\|")
            processed_lines.append(rebuilt)
        else:
            non_table_buf.append(line)

    _flush_non_table()
    return "\n".join(processed_lines), inline_codes, math_segments


def _format_inline(text: str) -> str:
    """Apply safe link, bold, and italic inline transformations."""
    def _replace_link(match: re.Match[str]) -> str:
        label = match.group(1)
        raw_url = match.group(2).strip()
        if not _is_safe_url(raw_url):
            return label
        safe_href = raw_url.replace('"', "&quot;")
        return f'<a href="{safe_href}" target="_blank" class="akai-link">{label}</a>'

    text = _LINK_RE.sub(_replace_link, text)
    text = _BOLD_STAR_RE.sub(r"<b>\1</b>", text)
    text = _BOLD_UNDER_RE.sub(r"<b>\1</b>", text)
    text = _ITALIC_STAR_RE.sub(r"<i>\1</i>", text)
    return text


def _split_table_row(line: str) -> List[str]:
    """Split a GFM table row into trimmed cells respecting escaped pipes (`\\|`)."""
    stripped = line.strip()
    protected = stripped.replace(r"\|", "\x00PIPE\x00")
    if protected.startswith("|"):
        protected = protected[1:]
    if protected.endswith("|"):
        protected = protected[:-1]
    return [cell.replace("\x00PIPE\x00", "|").strip() for cell in protected.split("|")]


def _parse_table_alignments(separator_line: str) -> Optional[List[str]]:
    """Return column alignments if `separator_line` is a valid GFM delimiter row."""
    if "|" not in separator_line:
        return None
    cells = _split_table_row(separator_line)
    if not cells:
        return None
    alignments: List[str] = []
    for cell in cells:
        if not _GFM_CELL_SEP_RE.match(cell):
            return None
        starts_colon = cell.startswith(":")
        ends_colon = cell.endswith(":")
        if starts_colon and ends_colon:
            alignments.append("center")
        elif ends_colon:
            alignments.append("right")
        else:
            alignments.append("left")
    return alignments


def _is_table_break_line(stripped: str) -> bool:
    """Return True if a line cannot continue a GFM table body."""
    if not stripped or "|" not in stripped:
        return True
    if _HEADER_RE.match(stripped) or _HR_RE.match(stripped):
        return True
    if _QUOTE_LINE_RE.match(stripped) or _STANDALONE_CODEBLOCK_RE.match(stripped):
        return True
    return False


def _render_table(headers: List[str], alignments: List[str], rows: List[List[str]]) -> str:
    """Render a GFM table wrapped in a horizontally scrollable container."""
    num_cols = len(alignments)
    parts: List[str] = ['<div class="akai-table-wrap"><table class="akai-table"><thead><tr>']
    for col_idx in range(num_cols):
        align = alignments[col_idx]
        cell_text = headers[col_idx] if col_idx < len(headers) else ""
        parts.append(f'<th class="akai-align-{align}">{_format_inline(cell_text)}</th>')
    parts.append("</tr></thead><tbody>")
    for row in rows:
        parts.append("<tr>")
        for col_idx in range(num_cols):
            align = alignments[col_idx]
            cell_text = row[col_idx] if col_idx < len(row) else ""
            parts.append(f'<td class="akai-align-{align}">{_format_inline(cell_text)}</td>')
        parts.append("</tr>")
    parts.append("</tbody></table></div>")
    return "".join(parts)


def _render_quote_or_callout(quote_lines: List[str]) -> str:
    """Render either a GitHub-style Callout or a grouped `<blockquote>`."""
    if not quote_lines:
        return ""
    first_stripped = quote_lines[0].strip()
    m_callout = _CALLOUT_HEADER_RE.match(first_stripped)
    if m_callout:
        callout_type = m_callout.group(1).lower()
        custom_title = (m_callout.group(2) or "").strip()
        title_html = _format_inline(custom_title) if custom_title else callout_type.upper()
        icon_svg = _CALLOUT_ICONS.get(callout_type, _CALLOUT_ICONS["note"])
        body_html = _parse_blocks(quote_lines[1:], allow_cards=False)
        return (
            f'<div class="akai-callout callout-{callout_type}" data-callout="{callout_type}">'
            f'<div class="callout-header">'
            f'{icon_svg}'
            f'<span class="callout-title">{title_html}</span>'
            f'</div>'
            f'<div class="callout-body">{body_html}</div>'
            f'</div>'
        )

    paragraphs: List[str] = []
    current_group: List[str] = []
    for line in quote_lines:
        stripped = line.strip()
        if not stripped:
            if current_group:
                paragraphs.append("<br>".join(_format_inline(item) for item in current_group))
                current_group = []
        else:
            current_group.append(stripped)
    if current_group:
        paragraphs.append("<br>".join(_format_inline(item) for item in current_group))
    return f'<blockquote class="akai-quote">{"<br><br>".join(paragraphs)}</blockquote>'


def _parse_blocks(lines: List[str], allow_cards: bool = True) -> str:
    """Parse structural Markdown blocks cleanly with an indentation list stack."""
    html_parts: List[str] = []
    current_p: List[str] = []
    in_cards = False
    # Each frame: [tag ('ul'|'ol'), indent (int), is_checklist (bool), open_li (bool)]
    list_stack: List[List[object]] = []

    def flush_p() -> None:
        nonlocal current_p
        if current_p:
            html_parts.append(f'<p>{_format_inline(" ".join(current_p))}</p>')
            current_p = []

    def close_cards() -> None:
        nonlocal in_cards
        if in_cards:
            html_parts.append("</div>")
            in_cards = False

    def close_lists(target_indent: int = -1) -> None:
        while list_stack and int(list_stack[-1][1]) > target_indent:
            frame = list_stack.pop()
            if frame[3]:
                html_parts.append("</li>")
            html_parts.append(f"</{frame[0]}>")

    def close_all() -> None:
        close_cards()
        close_lists(-1)

    i = 0
    total = len(lines)
    while i < total:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            flush_p()
            close_all()
            i += 1
            continue

        # 1. Standalone fenced code block placeholder
        m_code = _STANDALONE_CODEBLOCK_RE.match(stripped)
        if m_code:
            flush_p()
            close_cards()
            indent = len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip(" "))
            if list_stack and indent > int(list_stack[-1][1]):
                html_parts.append(stripped)
            else:
                close_lists(-1)
                html_parts.append(stripped)
            i += 1
            continue

        # 2. Quote / Callout block
        if _QUOTE_LINE_RE.match(line):
            flush_p()
            close_all()
            quote_lines: List[str] = []
            while i < total:
                m_q = _QUOTE_LINE_RE.match(lines[i])
                if not m_q:
                    break
                quote_lines.append(m_q.group(1))
                i += 1
            html_parts.append(_render_quote_or_callout(quote_lines))
            continue

        # 3. Headings
        m_hdr = _HEADER_RE.match(line)
        if m_hdr:
            flush_p()
            close_all()
            level = len(m_hdr.group(1))
            html_parts.append(f"<h{level}>{_format_inline(m_hdr.group(2).strip())}</h{level}>")
            i += 1
            continue

        # 4. Horizontal rule
        if _HR_RE.match(line):
            flush_p()
            close_all()
            html_parts.append('<hr class="akai-hr">')
            i += 1
            continue

        # 5. GFM Table (requires header with '|' + valid delimiter row on next line)
        if "|" in stripped and i + 1 < total:
            alignments = _parse_table_alignments(lines[i + 1])
            if alignments is not None:
                headers = _split_table_row(line)
                if len(headers) == len(alignments):
                    flush_p()
                    close_all()
                    i += 2
                    rows: List[List[str]] = []
                    while i < total and not _is_table_break_line(lines[i].strip()):
                        rows.append(_split_table_row(lines[i]))
                        i += 1
                    html_parts.append(_render_table(headers, alignments, rows))
                    continue

        # 6. Root numbered cards ([1], [2])
        if allow_cards:
            m_card = _CARD_RE.match(stripped)
            indent_raw = len(line) - len(line.lstrip(" \t"))
            if m_card and indent_raw == 0:
                flush_p()
                close_lists(-1)
                if not in_cards:
                    html_parts.append('<div class="cards-container">')
                    in_cards = True
                index = m_card.group(1)
                content = _format_inline(m_card.group(2))
                html_parts.append(
                    f'<div class="card">'
                    f'<div class="card-index">[{index}]</div>'
                    f'<div class="card-content">{content}</div>'
                    f'</div>'
                )
                i += 1
                continue

        # 7. Unordered lists, checklists, and ordered lists (with nested stack)
        m_ul = _UL_RE.match(line)
        m_ol = _OL_RE.match(line) if not m_ul else None
        if m_ul or m_ol:
            flush_p()
            close_cards()
            if m_ul:
                indent = len(m_ul.group(1).expandtabs(4))
                item_raw = m_ul.group(2)
                m_chk = _CHECKLIST_PREFIX_RE.match(item_raw)
                tag = "ul"
                is_checklist = m_chk is not None
            else:
                assert m_ol is not None
                indent = len(m_ol.group(1).expandtabs(4))
                item_raw = m_ol.group(3)
                m_chk = None
                tag = "ol"
                is_checklist = False

            close_lists(indent)
            if list_stack and int(list_stack[-1][1]) == indent:
                top_tag, _, top_chk, _ = list_stack[-1]
                if top_tag != tag or bool(top_chk) != is_checklist:
                    frame = list_stack.pop()
                    if frame[3]:
                        html_parts.append("</li>")
                    html_parts.append(f"</{frame[0]}>")

            if not list_stack or indent > int(list_stack[-1][1]):
                cls_attr = ' class="akai-checklist"' if is_checklist else ""
                html_parts.append(f"<{tag}{cls_attr}>")
                list_stack.append([tag, indent, is_checklist, False])

            if list_stack[-1][3]:
                html_parts.append("</li>")

            if m_chk is not None:
                checked = m_chk.group(1).lower() == "x"
                state_str = "true" if checked else "false"
                cls_checked = " is-checked" if checked else ""
                label_html = _format_inline(m_chk.group(2))
                html_parts.append(
                    f'<li class="akai-check-item{cls_checked}" data-checked="{state_str}">'
                    f'<button type="button" class="akai-check-btn" role="checkbox" '
                    f'aria-checked="{state_str}" aria-label="Alternar elemento"></button>'
                    f'<span class="akai-check-label">{label_html}</span>'
                )
            else:
                html_parts.append(f"<li>{_format_inline(item_raw)}")

            list_stack[-1][3] = True
            i += 1
            continue

        # 8. Standard paragraph line
        close_all()
        current_p.append(stripped)
        i += 1

    flush_p()
    close_all()
    return "".join(html_parts)


def parse_markdown_to_html(md_text: str) -> str:
    """Convert rich GFM Markdown + LaTeX into sanitized semantic HTML for PyWebView."""
    if not md_text or not isinstance(md_text, str) or not md_text.strip():
        return ""

    text = md_text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text, code_blocks = _extract_code_blocks(text)
    text = html.escape(text, quote=False)
    text, inline_codes, math_segments = _extract_inline_code_and_math(text)

    result = _parse_blocks(text.split("\n"), allow_cards=True)

    for idx, code_html in enumerate(inline_codes):
        result = result.replace(f"\x00INLINECODE:{idx}\x00", code_html)
    for idx, math_raw in enumerate(math_segments):
        result = result.replace(f"\x00MATH:{idx}\x00", math_raw)
    for idx, block_html in enumerate(code_blocks):
        result = result.replace(f"\x00CODEBLOCK:{idx}\x00", block_html)

    return result

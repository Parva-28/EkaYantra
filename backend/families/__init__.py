"""Image-family generators, independent verifiers, layout checks, and PNG renderers."""


def draw_wrapped_text(draw, x: int, y: int, text: str, font_obj, fill: str, max_width: int, line_height: int = 20, max_lines: int = 2) -> None:
    words = text.split()
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textlength(candidate, font=font_obj) <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    for idx, line in enumerate(lines[:max_lines]):
        draw.text((x, y + idx * line_height), line, font=font_obj, fill=fill)

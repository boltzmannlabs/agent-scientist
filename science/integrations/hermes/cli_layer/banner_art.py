"""Original SCI terminal science lettering and linework."""
import shutil
from typing import Optional

_AGENTIC_GLYPHS = {
    "A": (" ████╗ ", "██╔═██╗", "██████║", "██╔═██║", "██║ ██║", "╚═╝ ╚═╝"),
    "G": (" ████╗ ", "██╔══╝ ", "██║███╗", "██║ ██║", "╚████╔╝", " ╚═══╝ "),
    "E": ("█████╗", "██╔══╝", "████╗ ", "██╔═╝ ", "█████╗", "╚════╝"),
    "N": ("███╗ ██╗", "████╗██║", "██╔████║", "██║╚███║", "██║ ╚██║", "╚═╝  ╚═╝"),
    "T": ("██████╗", "╚═██╔═╝", "  ██║  ", "  ██║  ", "  ██║  ", "  ╚═╝  "),
    "I": ("██╗", "██║", "██║", "██║", "██║", "╚═╝"),
    "C": (" ███╗", "██╔═╝", "██║  ", "██║  ", "╚███╗", " ╚══╝"),
    "S": ("█████╗", "██╔══╝", "█████╗", "╚══██║", "█████║", "╚════╝"),
    "-": ("     ", "     ", "████╗", "╚═══╝", "     ", "     "),
}

_AGENTIC_GRADIENT = ("#F04FCB", "#B45BFF", "#557BFF", "#28C8F5", "#20D6A5")

def _agentic_sciences_logo(columns: Optional[int] = None):
    """Draw ANSI Shadow type over terminal-native scientific linework.

    Startup artwork lives in scrollback, so a bounded, left-aligned footprint
    survives narrowing a wide pane to the original banner's 95-column minimum.
    Braille supplies detail around the type without resampling the lettering.
    """
    from math import cos, pi, sin
    from rich.style import Style
    from rich.text import Text

    columns = max(1, columns or shutil.get_terminal_size((80, 24)).columns)
    if columns < 95:
        return Text()
    width, art_rows = 94, 15
    title_lines = [
        "".join(_AGENTIC_GLYPHS[char][row] for char in "AGENT-SCIENTIST")
        for row in range(6)
    ]
    title_top = 4
    title_left = (width - len(title_lines[0])) // 2
    pixel_width, pixel_height = width * 2, art_rows * 4
    ink = [bytearray(pixel_width) for _ in range(pixel_height)]
    ribbon = [bytearray(pixel_width) for _ in range(pixel_height)]
    sx, sy = (pixel_width - 1) / 1000, (pixel_height - 1) / 270

    def point(x, y, value=180, solid=False):
        px, py = round(x * sx), round(y * sy)
        if 0 <= px < pixel_width and 0 <= py < pixel_height:
            ink[py][px] = max(ink[py][px], value)
            if solid:
                ribbon[py][px] = 1

    def path(points, value=160, solid=False):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            steps = max(1, round(max(abs(x1 - x0) * sx, abs(y1 - y0) * sy)))
            for step in range(steps + 1):
                t = step / steps
                point(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, value, solid=solid)

    def node(x, y, radius=4):
        path([(x + radius * cos(i * pi / 8), y + radius * sin(i * pi / 8))
              for i in range(17)], 240)

    # Signed, phase-opposed strands cross repeatedly along the horizontal axis.
    # Extend past the first/last crossing so the ends never close into a frame.
    def strand_y(x, sign):
        phase = (x - 156) / 688
        amplitude = 52 + 62 * abs(cos(pi * phase)) ** 1.5
        axis = 143
        if abs(x - 500) < 64:
            axis -= 16 * (1 + cos(pi * (x - 500) / 64))
        return axis + sign * amplitude * sin(4 * pi * phase)

    for x in range(114, 889, 16):
        first, second = strand_y(x, 1), strand_y(x, -1)
        path(((x, first), (x, second)), 150)
        if x % 48 == 18:
            node(x, first, 2)
    for px in range(round(112 * sx), round(888 * sx) + 1):
        x = px / sx
        for sign in (1, -1):
            y = strand_y(x, sign)
            toward_axis = 1 if y < 143 else -1
            for offset in (-1.5, 0, 1.5):
                point(x, y + offset, 250, solid=True)
            for offset in (4, 7, 10):
                if (px * 13 + offset * 7) % 11 < 6:
                    point(x, y + toward_axis * offset, 170)

    # Molecular branches and angular instrument panels share the helix rails.
    branches = (
        ((37, 81), (48, 63), (72, 68), (80, 86), (70, 103), (44, 101), (37, 81)),
        ((72, 68), (87, 44), (109, 51), (112, 75), (91, 74)),
        ((87, 44), (81, 32)),
        ((109, 51), (119, 36)),
        ((80, 86), (105, 92), (140, 94)),
        ((72, 211), (87, 200), (108, 211), (111, 232), (93, 244),
         (73, 233), (72, 211)),
        ((87, 200), (80, 188)),
        ((111, 232), (129, 239), (140, 229)),
        ((93, 244), (94, 257)),
        ((88, 104), (28, 104), (15, 113), (15, 173), (30, 187), (53, 190)),
        ((30, 116), (73, 116)),
        ((30, 176), (78, 176)),
        ((108, 211), (143, 200), (182, 200)),
        ((110, 89), (184, 89)),
        ((109, 51), (124, 45), (137, 54), (133, 70), (116, 71), (109, 51)),
        ((124, 45), (128, 28), (143, 23)),
        ((137, 54), (154, 52)),
        ((111, 232), (119, 216), (135, 212), (143, 227), (129, 239)),
        ((48, 69), (43, 82), (48, 95)),
        ((78, 230), (93, 238), (106, 229)),
    )
    for mirror in (False, True):
        for branch in branches:
            path([(1000 - x if mirror else x, y) for x, y in branch], 220)
        for x, y in ((48, 63), (72, 68), (87, 44), (81, 32), (112, 75),
                     (28, 104), (73, 233), (94, 257), (129, 239),
                     (124, 45), (143, 23), (154, 52), (135, 212)):
            node(1000 - x if mirror else x, y)
        for x, y in ((115, 31), (152, 67), (137, 193), (62, 217)):
            mx = 1000 - x if mirror else x
            path(((mx - 3, y), (mx + 3, y)), 180)
            path(((mx, y - 3), (mx, y + 3)), 180)
        for x in range(24, 164, 7):
            for y in (39, 57, 78, 211, 229, 249):
                if (x * 11 + y * 7) % 19 < 4:
                    point(1000 - x if mirror else x, y, 145)
    # Flask at left, sprouting leaves at right, as in the supplied composition.
    path(((46, 24), (59, 24), (57, 24), (57, 36), (70, 64),
          (36, 64), (48, 36), (48, 24)), 240)
    path(((43, 53), (63, 53)), 50)
    for x, y in ((51, 42), (56, 50), (47, 59), (60, 59)):
        point(x, y, 220)
    path(((950, 65), (950, 50)), 235)
    path(((950, 50), (937, 46), (930, 33), (929, 21),
          (942, 26), (948, 38), (950, 50)), 235)
    path(((950, 50), (952, 36), (964, 25), (974, 22),
          (971, 35), (962, 45), (950, 50)), 235)
    for direction in (-1, 1):
        for step in range(36):
            t = step / 35
            x, y = 950 + direction * 23 * t, 50 - 29 * t
            half_width = 6 * sin(pi * t)
            path(((x - half_width, y), (x + half_width, y)), 240, solid=True)
    path(((950, 50), (935, 29)), 145)
    path(((950, 50), (967, 28)), 145)
    for x, y in ((356, 55), (640, 55), (356, 239), (640, 239)):
        node(x, y, 4)
        path(((x + 6, y), (x + 58, y)), 115)
    for x in range(475, 532, 9):
        node(x, 80, 1.4)
        node(x, 219, 1.4)

    # Short measurement strokes stay open; no perimeter around the wordmark.
    for left, right in ((76, 465), (532, 927)):
        path(((left + 28, 87), (left + 102, 87)), 180)
        path(((right - 109, 208), (right - 22, 208)), 180)
        node(left + 28, 87, 2.5)
        node(right - 22, 208, 2.5)

    stops = [tuple(int(color[index:index + 2], 16) for index in (1, 3, 5))
             for color in _AGENTIC_GRADIENT]

    def color_at(column, brightness=1):
        position = (column / max(width - 1, 1) - .077) / .848
        progress = min(1, max(0, position)) * (len(stops) - 1)
        left = min(int(progress), len(stops) - 2)
        fraction = progress - left
        rgb = (max(0, min(255, round((a + (b - a) * fraction) * brightness)))
               for a, b in zip(stops[left], stops[left + 1]))
        return "#" + "".join(f"{channel:02X}" for channel in rgb)

    # Quadrant order: upper-left, upper-right, lower-left, lower-right.
    quadrants = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"
    dots = ((1, 8), (2, 16), (4, 32), (64, 128))
    logo = Text(no_wrap=True, overflow="crop")
    for row in range(art_rows):
        cells = []
        for column in range(width):
            title_row, title_column = row - title_top, column - title_left
            if 0 <= title_row < len(title_lines) and 0 <= title_column < len(title_lines[0]):
                char = title_lines[title_row][title_column]
                brightness = 1.06 - title_row * .025
                if char not in ("█", " "):
                    brightness *= .76
            else:
                px, py = column * 2, row * 4
                ribbon_mask = 0
                for q, (dx, dy) in enumerate(((0, 0), (1, 0), (0, 2), (1, 2))):
                    if ribbon[py + dy][px + dx] and ribbon[py + dy + 1][px + dx]:
                        ribbon_mask |= 1 << q
                if ribbon_mask:
                    char, brightness = quadrants[ribbon_mask], 1.03
                else:
                    bits, strength = 0, 0
                    for dy in range(4):
                        for dx in range(2):
                            value = ink[py + dy][px + dx]
                            if value:
                                bits |= dots[dy][dx]
                                strength = max(strength, value)
                    char = chr(0x2800 + bits) if bits else " "
                    brightness = .45 + strength / 255 * .5
            cells.append((char, brightness))
        # Styled trailing spaces also reflow in terminal scrollback.
        while cells and cells[-1][0] == " ":
            cells.pop()
        if row:
            logo.append("\n")
        for column, (char, brightness) in enumerate(cells):
            logo.append(char, Style(color=color_at(column, brightness), bgcolor="#000000"))

    subtitle = "AUTONOMOUS SCIENTIFIC AGENTS FOR LIFE SCIENCES"
    if len(subtitle) + 12 <= width:
        rule = "─" * min(7, (width - len(subtitle) - 8) // 2)
        subtitle = f"○{rule}  {subtitle}  {rule}○"
    if len(subtitle) <= width:
        logo.append("\n\n")
        for column, char in enumerate(subtitle.center(width).rstrip()):
            logo.append(char, Style(color=color_at(column), bgcolor="#000000"))
    return logo

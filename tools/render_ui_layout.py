#!/usr/bin/env python3
"""Draw a page of the Squad Manager panel as a wireframe PNG.

Screenshots from the player were the only way to see a layout mistake; this tool
turns the very coordinates in `lua/ui.lua` into a picture, so a sketch and the
code can be compared before a game is launched.

    python3 tools/render_ui_layout.py <ui.lua> <page> <out.png> [--scale 2] [--sub pick]

Captions come from `lua/localization.lua` (Russian), so the picture reads like the
panel: a key becomes its text, anything else shows the control's field name.
"""
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import check_ui_layout as layout

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
INK = (214, 228, 234)
FRAME = (227, 191, 104)
CELL = (36, 59, 78)
FILL = (10, 20, 30)
NOTE = (150, 170, 180)

# The Trajectory page draws its rows per sub-tab (v166: `S.trajectorySubControls`
# plus `SubVisible`). A wireframe of all controls at once would be a pile -- which is
# exactly what the player saw before v166 -- so `--sub` keeps one set, the same way
# RenderTrajectory does.
SUB_OWNERS = {
    'zone': ('trajectory_zone_', 'experimental_merge', 'experimental_split',
             'experimental_formation'),
    'points': ('trajectoryPointButton', 'trajectoryPointRemoveButton'),
    'pick': ('trajectoryPickStrip', 'experimental_pick_', 'experimental_squad_'),
}
SUB_LIST = {'points': 'trajectoryPointList', 'groups': 'trajectoryGroupList',
            'zone': 'trajectoryZoneList'}
HINT_SUBS = ('points', 'groups')


def belongs(control, sub):
    """Is this control visible while `sub` is the active sub-tab?"""
    name = control['name']
    for owner, prefixes in SUB_OWNERS.items():
        for prefix in prefixes:
            if name.startswith(prefix):
                return owner == sub
    if name.startswith('trajectory') and name.endswith('List'):
        return SUB_LIST.get(sub) == name
    if name == 'trajectoryHint':
        return sub in HINT_SUBS
    return True


def captions(localization):
    """L.ru.key='text' -> {'key': 'text'}."""
    text = Path(localization).read_text(encoding='utf-8')
    found = {}
    for match in re.finditer(r"L\.ru\.(\w+)\s*=\s*'([^']*)'", text):
        found[match.group(1)] = match.group(2)
    return found


def draw(ui_path, page, out_path, scale=2, localization=None, sub=None):
    source = Path(ui_path).read_text(encoding='utf-8')
    blocks = dict(layout.page_blocks(source))
    if page not in blocks:
        raise SystemExit('no page %r, have %r' % (page, sorted(blocks)))
    controls = layout.apply_widths(layout.rects(blocks[page]), blocks[page])
    if sub:
        controls = [c for c in controls if belongs(c, sub)]
    width, height = 344, 350
    image = Image.new('RGB', (int(width * scale), int(height * scale)), FILL)
    pen = ImageDraw.Draw(image)
    size = max(7, int(9 * scale))
    font = ImageFont.truetype(FONT, size)
    pen.rectangle([0, 0, width * scale - 1, height * scale - 1],
                  outline=FRAME, width=1)
    pen.text((4, height * scale - size - 4),
             'page %s%s: %d controls' % (page, ' / ' + sub if sub else '', len(controls)),
             font=font, fill=NOTE)
    words = captions(localization) if localization else {}
    for control in controls:
        box = [control['x'] * scale, control['y'] * scale,
               (control['x'] + control['w']) * scale, (control['y'] + control['h']) * scale]
        pen.rectangle(box, outline=CELL, width=max(1, scale // 2))
        label = words.get(control['name'], control['name'])
        if control['name'].startswith('experimental_squad_') and not words.get(control['name']):
            label = 'squad cell'
        pen.text((box[0] + 2, box[1] + 1), label[:26], font=font, fill=INK)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    image.save(out_path)
    return out_path


def main(argv):
    if len(argv) < 4:
        raise SystemExit(__doc__)
    ui_path, page, out_path = argv[1], argv[2], argv[3]
    scale = 2
    if '--scale' in argv:
        scale = int(argv[argv.index('--scale') + 1])
    sub = None
    if '--sub' in argv:
        sub = argv[argv.index('--sub') + 1]
    localization = Path(ui_path).parent / 'localization.lua'
    print(draw(ui_path, page, out_path, scale, str(localization), sub))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))

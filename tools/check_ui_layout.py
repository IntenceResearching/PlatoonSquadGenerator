#!/usr/bin/env python3
"""Find overlapping controls on the Squad Manager pages.

The panel is laid out by hand in pixel coordinates (`Button(page,'key',x,y,w)`),
so two controls can silently end up on top of each other and the only way to
notice was a player's screenshot. This checker reads `lua/ui.lua`, rebuilds the
rectangle of every top-level control per page and reports pairs that intersect.

What counts as a defect:

* a partial overlap between two controls of the same page (one covers part of
  the other) — this is what the player sees as "ужато";
* a page control that reaches below the block reserved for the notice lines
  (the notice is drawn by the panel, not the page, and never moves).

What does not count:

* containment — a label or an icon inside its own row is normal;
* controls listed in `EXCLUSIVE`: several lists share one rectangle because
  only one of them is visible at a time (the sub-tabs), and the same goes for
  the rows that belong to a single sub-tab.

Heights: a button is 28 (Button() in ui.lua), a text is its font size plus the
4 px line gap, a list/flat row carries its own height.
"""

import re
import sys
from pathlib import Path

BUTTON_HEIGHT = 28
TEXT_LINE_GAP = 4
PAGE_TOP = 104          # Place(page,S.panel,8,104)
PANEL_HEIGHT = 500
NOTICE_TOP = 458        # feedback[1] in ui.lua: Text(S.panel,'',12,458,11)

# Controls that legitimately share a rectangle: only one of them is on screen at
# a time. Every group says why it exists, and membership is by the control's name
# (the field it is assigned to, or the call's key).
EXCLUSIVE_GROUPS = [
    # v153-v156: the four Trajectory sub-tabs share one page. Their lists and rows
    # are stacked on the same bands and RenderTrajectory shows only the active
    # sub-tab (v166 made that hiding explicit, before it the rows drew over each
    # other -- the player's "ужато").
    {
        'trajectoryPointList', 'trajectoryGroupList', 'trajectoryZoneList',
        'trajectoryPickList', 'trajectoryHint',
        'trajectoryPointButton', 'trajectoryPointRemoveButton',
        'trajectory_zone_shape', 'trajectory_zone_radius_down',
        'trajectory_zone_radius_up', 'trajectory_zone_place',
        'trajectory_zone_clear', 'trajectory_zone_take_down',
        'trajectory_zone_take_up', 'trajectory_zone_wave',
        'experimental_merge', 'experimental_split', 'experimental_formation',
        'trajectoryPickStrip', 'trajectoryPickRows',
        'experimental_pick_1', 'experimental_pick_2', 'experimental_pick_3',
        'experimental_squad_1', 'experimental_squad_2',
        'experimental_squad_3', 'experimental_squad_4',
        # Pooled cells are reported per loop index (v167 reads `4+(index-1)*112`).
        'experimental_pick_#1', 'experimental_pick_#2', 'experimental_pick_#3',
        'experimental_squad_#1', 'experimental_squad_#2', 'experimental_squad_#3',
        'experimental_squad_#4', 'experimental_squad_#5',
    },
]

CALL = re.compile(r'(Button|Text|List|FlatRow)\(page')
# Both numeric pools and `ipairs` pools occur in the panel.  The latter must
# use the literal table's length: using an earlier numeric loop here invented a
# fourth waypoint button and a false overlap with the remove button.
LOOP = re.compile(
    r'for\s+index\s*(?:=\s*1\s*,\s*(\d+)|,\s*\w+\s+in\s+ipairs\((\w+)\))\s+do')
SET_WIDTH = re.compile(r'S\.Layout\.SetWidth\(([\w.]+),\s*(\d+(?:\.\d+)?)\)')
NUM = r'(-?\d+(?:\.\d+)?)'


def _args(text):
    """Return the argument list of the call that starts at `text`."""
    depth = 0
    out = []
    for index, char in enumerate(text):
        if char == '(':
            depth += 1
            if depth == 1:
                out = []
                continue
        elif char == ')':
            depth -= 1
            if depth == 0:
                return ''.join(out)
        if depth >= 1:
            out.append(char)
    return ''.join(out)


def _numbers(arglist):
    """Top-level numbers of an argument list, in order, with their index."""
    parts = []
    depth = 0
    current = ''
    for char in arglist:
        if char in '([{':
            depth += 1
        elif char in ')]}':
            depth -= 1
        if char == ',' and depth == 0:
            parts.append(current.strip())
            current = ''
            continue
        current += char
    parts.append(current.strip())
    found = []
    for index, part in enumerate(parts):
        if re.fullmatch(NUM, part):
            found.append((index, float(part)))
    return parts, found


class _Math:
    @staticmethod
    def mod(a, b):
        return a % b


def _eval(part, index):
    """Evaluate one argument that is not a plain number.

    The panel places pooled cells with expressions like `4+(index-1)*112`, which are
    square brackets around nothing but arithmetic: `index` and `math.mod` are the only
    names they use. Anything else (a call, a field, a string) fails and the control is
    skipped, as before -- a checker that guesses is worse than one that abstains.
    """
    try:
        value = eval(part, {'__builtins__': {}}, {'index': index, 'math': _Math})
    except Exception:
        return None
    return float(value) if isinstance(value, (int, float)) else None


def page_blocks(source):
    """Split ui.lua into (page name, block text) pairs."""
    starts = []
    for match in re.finditer(r'page=S\.pages\.(\w+)', source):
        starts.append((match.start(), match.group(1)))
    blocks = []
    for index, (start, name) in enumerate(starts):
        end = starts[index + 1][0] if index + 1 < len(starts) else len(source)
        blocks.append((name, source[start:end]))
    return blocks


def control_name(call, parts, block, start):
    """The most specific name available.

    Order: the field the control is assigned to (`S.trajectoryHint=Text(...)`),
    then the key string of the call, then the trailing list key, then the call
    itself. The field name is what the code uses to hide or re-text the control
    later, so it is the name that belongs in a report.
    """
    prefix = block[max(0, start - 40):start]
    field = re.search(r'S\.(\w+)\s*=\s*$', prefix)
    if field:
        return field.group(1)
    key = re.search(r"'([\w]+)'", parts[0] if parts else '')
    if key:
        return key.group(1)
    # A handler body mentions other keys (`T('trajectory_none')`), so never read the
    # name out of a later argument: only the explicit `psgName` is a name.
    named = re.search(r"psgName\s*=\s*'([\w]+)'", ','.join(parts))
    if named:
        return named.group(1)
    return call.lower()


GEOMETRY = {  # call -> argument indices of (x, y, w, h); None marks a fixed height
    'Button': (1, 2, 3, 'button'),
    'Text': (1, 2, None, 'text'),
    'List': (0, 1, 2, 3),
    'FlatRow': (1, 2, 3, 4),
}


def _rects_for(call, parts, name, index):
    """One rectangle, or None when an argument cannot be read as a number."""
    x_at, y_at, w_at, h_at = GEOMETRY[call]
    values = {}
    for key, at in (('x', x_at), ('y', y_at), ('w', w_at), ('h', h_at)):
        if at is None or at == 'button' or at == 'text':
            continue
        if at >= len(parts):
            return None
        value = _eval(parts[at], index)
        if value is None:
            return None
        values[key] = value
    size = 12.0
    if call == 'Text':
        if x_at >= len(parts):
            return None
        size = _eval(parts[3], index) if len(parts) > 3 else 12.0
        if size is None:
            return None
        values['h'] = size + TEXT_LINE_GAP
        values['w'] = None
    if call == 'Button':
        values['h'] = BUTTON_HEIGHT
    if 'x' not in values or 'y' not in values:
        return None
    return {'name': name, 'call': call, 'x': values['x'], 'y': values['y'],
            'w': values.get('w'), 'h': values['h'],
            'wide': values.get('w') is None}


def _table_entry_count(text, opening):
    """Count top-level entries in a small Lua table literal.

    This is deliberately a literal-table reader, not a Lua evaluator.  It is
    enough for definitions such as ``waypointButtons={{...},{...},{...}}`` and
    leaves more complicated expressions to the existing abstention path.
    """
    depth = 0
    entries = 1
    quote = None
    escaped = False
    seen_value = False
    for char in text[opening:]:
        if quote:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in "'\"":
            quote = char
            seen_value = True
            continue
        if char == '{':
            depth += 1
            seen_value = True
        elif char == '}':
            depth -= 1
            if depth == 0:
                return entries if seen_value else 0
        elif char == ',' and depth == 1:
            entries += 1
            seen_value = False
        elif not char.isspace() and depth >= 1:
            seen_value = True
    return None


def _ipairs_bound(block, position, table_name, default):
    assignment = None
    pattern = re.compile(r'\b' + re.escape(table_name) + r'\s*=\s*\{')
    for found in pattern.finditer(block, 0, position):
        assignment = found
    if assignment is None:
        return default
    opening = block.find('{', assignment.start(), assignment.end())
    count = _table_entry_count(block, opening)
    return count if count is not None else default


def loop_bound(block, position, default=3):
    """How many cells the nearest numeric or ``ipairs`` pool builds."""
    bound = default
    for found in LOOP.finditer(block, 0, position):
        if found.group(1) is not None:
            bound = int(found.group(1))
        else:
            bound = _ipairs_bound(block, found.start(), found.group(2), default)
    return bound


def _hidden_controls(block):
    """Controls hidden unconditionally right after their construction.

    The compatibility `trajectory_point` button is intentionally hidden by an
    ApplyFunction.  It must not be reported as overlapping the three visible
    waypoint icons.  Conditional hiding remains a renderer concern; the dynamic
    visible-control tests cover that instead of guessing it from source text.
    """
    pattern = re.compile(
        r'S\.(\w+):ApplyFunction\(function\(c\)\s*'
        r'c\.psgHidden=true;\s*c:Hide\(\)\s*end\)')
    return {match.group(1) for match in pattern.finditer(block)}


def rects(block):
    found = []
    for match in CALL.finditer(block):
        call = match.group(1)
        rest = block[match.end():]
        arglist = _args('(' + rest[1:]) if rest[:1] == ',' else ''
        parts, _nums = _numbers(arglist)
        name = control_name(call, parts, block, match.start())
        by_index = {}
        for index, part in enumerate(parts):
            if re.fullmatch(NUM, part):
                by_index[index] = float(part)
        if call == 'Button':
            x, y, w = by_index.get(1), by_index.get(2), by_index.get(3)
            h = BUTTON_HEIGHT
        elif call == 'Text':
            x, y, size = by_index.get(1), by_index.get(2), by_index.get(3)
            w = None
            h = (size or 12) + TEXT_LINE_GAP
        elif call == 'List':
            x, y, w, h = (by_index.get(0), by_index.get(1),
                          by_index.get(2), by_index.get(3))
        else:  # FlatRow: key, x, y, w, h
            x, y, w, h = (by_index.get(1), by_index.get(2),
                          by_index.get(3), by_index.get(4))
        plain = all(re.fullmatch(NUM, parts[at]) for at in
                    [a for a in GEOMETRY[call] if isinstance(a, int)])
        if not plain:
            # A pooled cell: same call, one rectangle per loop index.
            for index in range(1, loop_bound(block, match.start()) + 1):
                rect = _rects_for(call, parts, '%s#%d' % (name, index), index)
                if rect is not None:
                    found.append(rect)
            continue
        if None in (x, y, w, h):
            # Widthless texts are measured by their string; treat them as
            # spanning the page so that a long caption still reports a clash.
            if call == 'Text' and w is None and x is not None and y is not None:
                found.append({'name': name, 'call': call, 'x': x, 'y': y,
                              'w': 344.0, 'h': h, 'wide': True})
                continue
            continue
        found.append({'name': name, 'call': call, 'x': x, 'y': y,
                      'w': w, 'h': h, 'wide': False})
    return found


def overlaps(a, b):
    if a['x'] >= b['x'] + b['w'] or b['x'] >= a['x'] + a['w']:
        return 0.0
    if a['y'] >= b['y'] + b['h'] or b['y'] >= a['y'] + a['h']:
        return 0.0
    width = min(a['x'] + a['w'], b['x'] + b['w']) - max(a['x'], b['x'])
    height = min(a['y'] + a['h'], b['y'] + b['h']) - max(a['y'], b['y'])
    return width * height


def contained(inner, outer):
    return (inner['x'] >= outer['x'] and inner['y'] >= outer['y']
            and inner['x'] + inner['w'] <= outer['x'] + outer['w'] + 0.01
            and inner['y'] + inner['h'] <= outer['y'] + outer['h'] + 0.01)


def exclusive(a, b):
    for group in EXCLUSIVE_GROUPS:
        if a['name'] in group and b['name'] in group:
            return True
    return False


def apply_widths(controls, block):
    """Widths written as `S.Layout.SetWidth(x, 336)` after the control is built.

    The checker cannot measure a caption, so a text without a width is treated as
    spanning the page: that is what catches an unclipped hint. A text that does
    declare its width is measured properly.
    """
    widths = {}
    for match in SET_WIDTH.finditer(block):
        name = match.group(1).split('.')[-1]
        widths[name] = float(match.group(2))
    for control in controls:
        if control['name'] in widths:
            control['w'] = widths[control['name']]
            control['wide'] = False
    return controls


def check(path):
    source = Path(path).read_text(encoding='utf-8')
    problems = []
    for page, block in page_blocks(source):
        hidden = _hidden_controls(block)
        controls = [control for control in apply_widths(rects(block), block)
                    if control['name'] not in hidden]
        for i in range(len(controls)):
            a = controls[i]
            if a['y'] + a['h'] > NOTICE_TOP - PAGE_TOP:
                problems.append((page, a['name'], 'below_notice',
                                 a['y'] + a['h']))
            for j in range(i + 1, len(controls)):
                b = controls[j]
                if exclusive(a, b):
                    continue
                if contained(a, b) or contained(b, a):
                    continue
                area = overlaps(a, b)
                if area > 0:
                    problems.append((page, a['name'], b['name'], area))
    return problems


def main(argv):
    path = argv[1] if len(argv) > 1 else 'experiments/rally-165/PlatoonSquadGenerator/lua/ui.lua'
    problems = check(path)
    for item in problems:
        print(item)
    print('overlaps: %d' % len(problems))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))

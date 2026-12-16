"""Build an offline SVG from the public GitHub calendar, without dependencies."""
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        cell = dict(attrs)
        if 'data-date' in cell and 'data-level' in cell:
            self.days[date.fromisoformat(cell['data-date'])] = int(cell['data-level'])


def build(days):
    first = min(days)
    offset = (first.weekday() + 1) % 7
    cells = {divmod((day - first).days + offset, 7): level for day, level in days.items()}
    columns = max(x for x, y in cells) + 1
    width = columns * 18 + 30
    # Travel only to the right or vertically within one column, without crossing the tail.
    targets = {}
    for (x, y), level in cells.items():
        if level:
            targets.setdefault(x, []).append(y)
    route = [(-2, 3)]
    # If a week has several active days, traverse that whole contiguous
    # run of active weeks in alternating directions, entering at an edge.
    runs = set()
    for week in sorted(targets):
        if week-1 in targets:
            continue
        end = week
        while end+1 in targets:
            end += 1
        if any(len(targets[w]) > 1 for w in range(week,end+1)):
            runs.update(range(week,end+1))
    for x in range(-1, columns + 12):
        y = route[-1][1]
        dest = y
        if x in runs:
            dest = 6 - y
        elif x+1 in runs:
            dest = 0 if y <= 3 else 6
        elif x in targets:
            dest = targets[x][0]
        elif 0 <= x < columns and x % 8 == 4 and x+1 not in targets:
            dest = 1 if x % 16 == 4 else 5
        step = 1 if dest > y else -1
        route.extend((x, row) for row in range(y, dest+step, step))
    n = len(route)-1
    seconds = max(0.065, min(0.11, 16/n))
    def pos(i):
        x, y = route[i]
        return f'{100*i/n:.4f}%{{transform:translate({24+18*x}px,{24+18*y}px)}}'
    turns = [0]+[i for i in range(1,n) if any(a+c!=2*b for a,b,c in zip(route[i-1],route[i],route[i+1]))]+[n]
    out = [f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="156" viewBox="0 0 {width} 156">
<title>jaredz12 · GitHub contributions · {first} – {max(days)}</title>
<defs><clipPath id="board"><rect width="{width}" height="156" rx="16"/></clipPath></defs>
<style>
@keyframes travel{{{''.join(pos(i) for i in turns)}}}
.body{{transform:translate(-24px,78px);animation:travel {n*seconds:.4f}s linear infinite}}
.food{{animation-duration:{n*seconds:.4f}s;animation-iteration-count:infinite}}
@media(prefers-reduced-motion:reduce){{.body,.food{{animation:none!important}}}}
</style>
<g clip-path="url(#board)"><rect width="100%" height="100%" fill="#0c152a"/>
"""]
    for (x, y), level in sorted(cells.items()):
        p = f'x="{17+18*x}" y="{17+18*y}" width="14" height="14" rx="3"'
        out.append(f'<rect {p} fill="#1d2c47"/>')
        if level:
            color = ('', '#9384ec', '#ab90ff', '#c4a2ff', '#e1bcff')[level]
            t = route.index((x,y)) / n * 100
            key = f'bite{x}r{y}'
            out.append(f'<style>@keyframes {key}{{0%,{t-.15:.3f}%{{opacity:1}}{t:.3f}%,98%{{opacity:0}}100%{{opacity:1}}}}</style>')
            out.append(f'<rect {p} fill="{color}" class="food" style="animation-name:{key}"/>')
    for i, color in reversed(list(enumerate(['#94fff0','#63f8de','#40e6d7','#2acccf','#22aec7','#2590c3','#3e73b7','#535ea8','#594e96','#493f80']))):
        size = 16 if not i else 15 - i//3
        out.append(f'<g class="body" style="animation-delay:{seconds*i:.4f}s"><rect x="{-size/2}" y="{-size/2}" width="{size}" height="{size}" rx="4" fill="{color}"/>')
        if not i:
            out.append('<circle cx="3" cy="-3.5" r="1.65" fill="#091630"/><circle cx="3" cy="3.5" r="1.65" fill="#091630"/>')
        out.append('</g>')
    return ''.join(out)+'</g></svg>\n'


if __name__ == '__main__':
    calendar = Calendar()
    req = Request('https://github.com/users/jaredz12/contributions', headers={'User-Agent':'jaredz12-profile'})
    with urlopen(req, timeout=25) as response:
        calendar.feed(response.read().decode())
    if not 365 <= len(calendar.days) <= 378:
        raise ValueError('Incomplete calendar. Keeping the existing SVG.')
    svg = build(calendar.days)
    Path(__file__).resolve().parents[1].joinpath('assets/snake.svg').write_bytes(svg.encode())
    print(len(calendar.days), 'days,', sum(v>0 for v in calendar.days.values()), 'active')

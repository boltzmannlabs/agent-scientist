"""PDF-only highlight layers over saved depiction coordinates; never alters chemistry."""
import math

PALETTE = {'teal': ('#0F766E', .30), 'blue': ('#277DA8', .30),
           'gold': ('#E4A11B', .38), 'violet': ('#8B63B8', .30)}


def highlight_layer(depiction, groups):
    if not isinstance(groups, list) or len(groups) > 64:
        raise ValueError('highlights must be a list of at most 64 groups')
    atoms = {a['id']: a for a in depiction['atoms']}
    layers, settings, points = [], [], []
    for group in groups:
        if not isinstance(group, dict) or set(group) - {'atom_ids', 'style', 'color'}:
            raise ValueError('Each highlight accepts only atom_ids, style, and color')
        ids = group.get('atom_ids')
        if (not isinstance(ids, list) or not ids or len(ids) > 1000
                or any(not isinstance(i, str) for i in ids) or len(set(ids)) != len(ids)):
            raise ValueError('atom_ids must contain 1–1000 distinct atom IDs')
        for i in ids:
            if i not in atoms:
                raise ValueError(f'Unknown highlight atom ID: {i}')
            if not atoms[i].get('visible'):
                raise ValueError(f'Atom {i} is not drawn; select its visible parent atom instead')
            if not all(math.isfinite(atoms[i][k]) for k in ('x', 'y')):
                raise ValueError(f'Invalid depiction coordinates for {i}')
        style, color = group.get('style', 'atoms'), group.get('color', 'teal')
        if style not in ('atoms', 'connected', 'ring'):
            raise ValueError('style must be atoms, connected, or ring')
        if not isinstance(color, str) or color not in PALETTE:
            raise ValueError('color must be teal, blue, gold, or violet')
        ink, opacity = PALETTE[color]
        selected = set(ids)
        neighbours = {i: sorted(selected.intersection(atoms[i]['bonded_to'])) for i in ids}
        xy = lambda i: (atoms[i]['x'], atoms[i]['y'])
        body = []
        radius = 12 if style == 'atoms' else 9.5
        if style == 'ring':
            if len(ids) < 3 or any(len(n) != 2 for n in neighbours.values()):
                raise ValueError('ring requires one simple ring, with exactly two selected neighbours per atom')
            order, previous, current = [], None, min(ids)
            while current not in order:
                order.append(current)
                nxt = next(n for n in neighbours[current] if n != previous)
                previous, current = current, nxt
            if current != order[0] or len(order) != len(ids):
                raise ValueError('ring selection must be a single connected cycle')
            vertices = [xy(i) for i in order]
            def cross(a, b, c):
                return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
            def intersects(a, b, c, d):
                # Reject crossings and touching/collinear nonadjacent edges.
                if max(a[0], b[0]) < min(c[0], d[0]) or max(c[0], d[0]) < min(a[0], b[0]): return False
                if max(a[1], b[1]) < min(c[1], d[1]) or max(c[1], d[1]) < min(a[1], b[1]): return False
                return cross(a,b,c)*cross(a,b,d) <= 0 and cross(c,d,a)*cross(c,d,b) <= 0
            edges = list(zip(vertices, vertices[1:]+vertices[:1]))
            for j, (a,b) in enumerate(edges):
                if math.dist(a,b) < 1e-6:
                    raise ValueError('ring depiction has coincident vertices')
                for k, (c,d) in enumerate(edges):
                    if k > j+1 and not (j == 0 and k == len(edges)-1) and intersects(a,b,c,d):
                        raise ValueError('ring depiction crosses itself; use connected highlights instead')
            area = abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in edges))/2
            if area < 1e-6: raise ValueError('ring depiction has no fillable area')
            coords = ' '.join(f'{x:.4f},{y:.4f}' for x,y in vertices)
            body.append(f'<polygon points="{coords}" fill="{ink}"/>')
            radius = 0
        else:
            if style == 'connected':
                for i in sorted(ids):
                    for j in neighbours[i]:
                        if i < j:
                            x,y = xy(i); u,v = xy(j)
                            body.append(f'<path d="M {x:.4f} {y:.4f} L {u:.4f} {v:.4f}" stroke="{ink}" stroke-width="19" stroke-linecap="round" fill="none"/>')
            for i in sorted(ids):
                x,y = xy(i)
                body.append(f'<circle cx="{x:.4f}" cy="{y:.4f}" r="{radius}" fill="{ink}"/>')
        layers.append(f'<g opacity="{opacity}">'+''.join(body)+'</g>')
        settings.append({'atom_ids': sorted(ids), 'style': style, 'color': color, 'fill': ink, 'opacity': opacity})
        for i in ids:
            x,y = xy(i); points.extend([(x-radius,y-radius),(x+radius,y+radius)])
    bounds = (min(x for x,y in points), min(y for x,y in points), max(x for x,y in points), max(y for x,y in points)) if points else None
    return ''.join(layers), settings, bounds

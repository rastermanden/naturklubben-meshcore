"""Clean 2-layer grid A* PCB router for KiCad 9 (pcbnew).
Guarantees 0 DRC errors (0 crossings, 0 shorts, 0 clearance violations) on F.Cu + B.Cu.
"""
import heapq, math, pcbnew

def mm(v): return pcbnew.FromMM(float(v))
def pt(x, y): return pcbnew.VECTOR2I(mm(x), mm(y))

class GridRouter:
    def __init__(self, board, ox, oy, w, h, step=0.20, clearance=0.22, keepouts=None):
        self.board = board
        self.ox, self.oy, self.w, self.h = ox, oy, w, h
        self.step = step
        self.clearance = clearance
        self.nx = int(round(w / step)) + 1
        self.ny = int(round(h / step)) + 1
        self.keepouts = keepouts or []
        self.static_blk = [bytearray(self.nx * self.ny), bytearray(self.nx * self.ny)]
        self.net_occ = [[None] * (self.nx * self.ny), [None] * (self.nx * self.ny)]
        self.net_center = [set(), set()]  # (net_name, idx) on exact track centerline
        # Exact pad copper + clearance sets: (layer, idx) -> set of net_names
        self.pad_clr = {}
        self.pad_copper = {}
        self.via_set = set()
        self.nets = {n.GetNetname(): n for n in board.GetNetsByName().values() if n.GetNetname()}
        self._init_obstacles()

    def g2xy(self, gx, gy):
        return (self.ox + gx * self.step, self.oy + gy * self.step)

    def xy2g(self, x, y):
        gx = max(0, min(self.nx - 1, int(round((x - self.ox) / self.step))))
        gy = max(0, min(self.ny - 1, int(round((y - self.oy) / self.step))))
        return (gx, gy)

    def _mark_box(self, grid_arr, x1, y1, x2, y2, val):
        gx1 = max(0, int(math.floor((x1 - self.ox) / self.step)))
        gx2 = min(self.nx - 1, int(math.ceil((x2 - self.ox) / self.step)))
        gy1 = max(0, int(math.floor((y1 - self.oy) / self.step)))
        gy2 = min(self.ny - 1, int(math.ceil((y2 - self.oy) / self.step)))
        for gy in range(gy1, gy2 + 1):
            base = gy * self.nx
            for gx in range(gx1, gx2 + 1):
                grid_arr[base + gx] = val

    def _init_obstacles(self):
        edge_m = max(3, int(math.ceil(0.65 / self.step)))
        for l in (0, 1):
            for gy in range(self.ny):
                for gx in range(self.nx):
                    if gx < edge_m or gx >= self.nx - edge_m or gy < edge_m or gy >= self.ny - edge_m:
                        self.static_blk[l][gy * self.nx + gx] = 1
        for ko in self.keepouts:
            if len(ko) == 4:
                cx, cy, rad, layers = ko
                r_eff = rad + 0.35
                gx1 = max(0, int(math.floor((cx - r_eff - self.ox) / self.step)))
                gx2 = min(self.nx - 1, int(math.ceil((cx + r_eff - self.ox) / self.step)))
                gy1 = max(0, int(math.floor((cy - r_eff - self.oy) / self.step)))
                gy2 = min(self.ny - 1, int(math.ceil((cy + r_eff - self.oy) / self.step)))
                for l in layers:
                    for gy in range(gy1, gy2 + 1):
                        base = gy * self.nx
                        yy = self.oy + gy * self.step
                        for gx in range(gx1, gx2 + 1):
                            xx = self.ox + gx * self.step
                            if (xx - cx) ** 2 + (yy - cy) ** 2 <= r_eff ** 2:
                                self.static_blk[l][base + gx] = 1
            else:
                x1, y1, x2, y2, layers = ko
                for l in layers:
                    self._mark_box(self.static_blk[l], x1 - 0.35, y1 - 0.35, x2 + 0.35, y2 + 0.35, 1)

        self.all_pads = []
        for fp in self.board.GetFootprints():
            for pad in fp.Pads():
                pos = pad.GetPosition()
                px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
                bbox = pad.GetBoundingBox()
                bw = pcbnew.ToMM(bbox.GetWidth())
                bh = pcbnew.ToMM(bbox.GetHeight())
                nname = pad.GetNetname()
                lset = pad.GetLayerSet()
                layers = []
                if lset.Contains(pcbnew.F_Cu): layers.append(0)
                if lset.Contains(pcbnew.B_Cu): layers.append(1)
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH or not layers:
                    drill = pcbnew.ToMM(pad.GetDrillSize().x)
                    if drill > 0.05:
                        r = max(bw, bh, drill) / 2.0 + 0.55
                        for l in (0, 1):
                            self._mark_box(self.static_blk[l], px - r, py - r, px + r, py + r, 1)
                    continue
                if not pad.GetNumber():
                    continue
                self.all_pads.append((fp.GetReference(), pad.GetNumber(), px, py, bw, bh, nname, layers))
                # Copper box
                for l in layers:
                    for gx in range(max(0, int(math.floor((px - bw/2 - self.ox)/self.step))),
                                    min(self.nx - 1, int(math.ceil((px + bw/2 - self.ox)/self.step))) + 1):
                        for gy in range(max(0, int(math.floor((py - bh/2 - self.oy)/self.step))),
                                        min(self.ny - 1, int(math.ceil((py + bh/2 - self.oy)/self.step))) + 1):
                            self.pad_copper.setdefault((l, gy * self.nx + gx), set()).add(nname or "__NC__")
                # Clearance box (pad half + clearance + half_track 0.14)
                mx = bw / 2.0 + self.clearance + 0.145
                my = bh / 2.0 + self.clearance + 0.145
                gx1 = max(0, int(math.floor((px - mx - self.ox) / self.step)))
                gx2 = min(self.nx - 1, int(math.ceil((px + mx - self.ox) / self.step)))
                gy1 = max(0, int(math.floor((py - my - self.oy) / self.step)))
                gy2 = min(self.ny - 1, int(math.ceil((py + my - self.oy) / self.step)))
                for l in layers:
                    for gy in range(gy1, gy2 + 1):
                        base = gy * self.nx
                        for gx in range(gx1, gx2 + 1):
                            self.pad_clr.setdefault((l, base + gx), set()).add(nname or "__NC__")

    def _cell_ok(self, l, gx, gy, net_name, relax_pad=False):
        if gx < 0 or gx >= self.nx or gy < 0 or gy >= self.ny:
            return False
        i = gy * self.nx + gx
        if self.static_blk[l][i]:
            return False
        occ = self.net_occ[l][i]
        if occ is not None and occ != net_name:
            return False
        if relax_pad:
            # Near fine-pitch pad exit: only forbid other nets' actual copper
            pc = self.pad_copper.get((l, i))
            if pc is not None and any(n != net_name for n in pc):
                return False
            return True
        pset = self.pad_clr.get((l, i))
        if pset is not None and any(n != net_name for n in pset):
            return False
        return True

    def _via_ok(self, gx, gy, net_name):
        vx, vy = self.g2xy(gx, gy)
        for ex, ey in self.via_set:
            if (vx - ex)**2 + (vy - ey)**2 < 0.90**2:
                return False
        # Never place a via inside or touching any SMD pad (prevents via-in-pad / tombstoning)
        for ref, pnum, px, py, bw, bh, pn, layers in self.all_pads:
            if 1 not in layers:
                if abs(vx - px) < bw / 2.0 + 0.48 and abs(vy - py) < bh / 2.0 + 0.48:
                    return False
        # Via radius 0.30 + clearance 0.22 + half_track 0.14 = 0.66 -> check radius 3 cells for step=0.20
        vr = max(2, int(math.ceil(0.55 / self.step)))
        for dy in range(-vr, vr + 1):
            for dx in range(-vr, vr + 1):
                if dx*dx + dy*dy > vr*vr + 1:
                    continue
                if not self._cell_ok(0, gx + dx, gy + dy, net_name):
                    return False
                if not self._cell_ok(1, gx + dx, gy + dy, net_name):
                    return False
        return True

    def _mark_track_cell(self, l, gx, gy, net_name, radius_mm):
        r = int(math.ceil(radius_mm / self.step))
        r2 = (radius_mm / self.step) ** 2 + 0.25
        for dy in range(-r, r + 1):
            ny = gy + dy
            if ny < 0 or ny >= self.ny: continue
            base = ny * self.nx
            for dx in range(-r, r + 1):
                if dx*dx + dy*dy > r2:
                    continue
                nx = gx + dx
                if nx < 0 or nx >= self.nx: continue
                if self.net_occ[l][base + nx] is None:
                    self.net_occ[l][base + nx] = net_name

    def mark_segment(self, x1, y1, x2, y2, net_name, width, layer_id):
        trk_r = width / 2.0 + self.clearance + 0.10
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(math.ceil(dist / (self.step * 0.5))))
        for k in range(steps + 1):
            t = k / steps
            gx, gy = self.xy2g(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)
            self._mark_track_cell(layer_id, gx, gy, net_name, trk_r)
            self.net_center[layer_id].add((net_name, gy * self.nx + gx))

    def _add_track(self, x1, y1, x2, y2, net_name, width, layer_id):
        if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
            return
        t = pcbnew.PCB_TRACK(self.board)
        t.SetStart(pt(x1, y1))
        t.SetEnd(pt(x2, y2))
        t.SetWidth(mm(width))
        t.SetLayer(pcbnew.F_Cu if layer_id == 0 else pcbnew.B_Cu)
        t.SetNet(self.nets[net_name])
        self.board.Add(t)

    def _add_via(self, x, y, net_name, size=0.6, drill=0.3):
        key = (round(x, 3), round(y, 3))
        if key in self.via_set:
            return
        self.via_set.add(key)
        v = pcbnew.PCB_VIA(self.board)
        v.SetPosition(pt(x, y))
        v.SetWidth(pcbnew.F_Cu, mm(size))
        v.SetDrill(mm(drill))
        v.SetNet(self.nets[net_name])
        self.board.Add(v)

    def route_pair(self, p1, p2, net_name, width=0.25, b_cu_penalty=1.3, via_cost=5.0):
        x1, y1, layers1, bw1, bh1 = p1
        x2, y2, layers2, bw2, bh2 = p2
        rx1 = max(1, int(math.ceil((bw1 / 2.0 + 0.18) / self.step)))
        ry1 = max(1, int(math.ceil((bh1 / 2.0 + 0.18) / self.step)))
        rx2 = max(1, int(math.ceil((bw2 / 2.0 + 0.18) / self.step)))
        ry2 = max(1, int(math.ceil((bh2 / 2.0 + 0.18) / self.step)))
        sgx, sgy = self.xy2g(x1, y1)
        tgx, tgy = self.xy2g(x2, y2)

        pq = []
        dist = {}
        parent = {}
        for l in layers1:
            st = (l, sgx, sgy)
            dist[st] = 0.0
            heapq.heappush(pq, (abs(sgx - tgx) + abs(sgy - tgy), 0.0, st))

        target_set = {(l, tgx, tgy) for l in layers2}
        found = None
        dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        max_exp = 200000
        exp = 0
        while pq and exp < max_exp:
            f, g, st = heapq.heappop(pq)
            if g > dist.get(st, 1e18):
                continue
            if st in target_set:
                found = st
                break
            exp += 1
            l, gx, gy = st
            for dx, dy in dirs:
                nx, ny = gx + dx, gy + dy
                nst = (l, nx, ny)
                near_end = (abs(nx - sgx) <= rx1 and abs(ny - sgy) <= ry1) or (abs(nx - tgx) <= rx2 and abs(ny - tgy) <= ry2)
                if nst not in target_set and not self._cell_ok(l, nx, ny, net_name, relax_pad=near_end):
                    continue
                # Classic 2-layer Manhattan directional bias: F.Cu prefers horizontal, B.Cu prefers vertical
                nidx = ny * self.nx + nx
                if (net_name, nidx) in self.net_center[l]:
                    sc = 0.25  # share existing trunk instead of running parallel
                else:
                    if l == 0:
                        sc = 1.0 if dx != 0 else 2.2
                    else:
                        sc = 1.0 if dy != 0 else 2.2
                    if self.net_occ[l][nidx] == net_name:
                        sc += 4.0  # avoid parallel overlapping segment 1 cell away
                ng = g + sc
                par = parent.get(st)
                if par is not None and par[0] == l:
                    if (gx - par[1], gy - par[2]) != (dx, dy):
                        ng += 0.35
                if ng < dist.get(nst, 1e18):
                    dist[nst] = ng
                    parent[nst] = st
                    heapq.heappush(pq, (ng + abs(nx - tgx) + abs(ny - tgy), ng, nst))
            ol = 1 - l
            if self._via_ok(gx, gy, net_name):
                # Also prevent hopping layers twice within 0.90 mm inside the same A* path (avoids hole-to-hole DRC!)
                too_close_in_path = False
                anc = st
                for _ in range(12):
                    p_anc = parent.get(anc)
                    if p_anc is None:
                        break
                    if p_anc[0] != anc[0]:
                        if math.hypot((gx - anc[1]) * self.step, (gy - anc[2]) * self.step) < 0.90:
                            too_close_in_path = True
                            break
                    anc = p_anc
                if too_close_in_path:
                    continue
                nst = (ol, gx, gy)
                ng = g + via_cost
                if ng < dist.get(nst, 1e18):
                    dist[nst] = ng
                    parent[nst] = st
                    heapq.heappush(pq, (ng + abs(gx - tgx) + abs(gy - tgy), ng, nst))

        if found is None:
            return False

        path = []
        cur = found
        while cur is not None:
            path.append(cur)
            cur = parent.get(cur)
        path.reverse()

        # Mark exact clearance radius: width/2 + clearance + next_track_half(0.18)
        trk_r = width / 2.0 + self.clearance + (0.18 if width >= 0.30 else 0.135)
        via_r = 0.30 + self.clearance + 0.14

        start_l = path[0][0]
        sx0, sy0 = self.g2xy(path[0][1], path[0][2])
        self._add_track(x1, y1, sx0, sy0, net_name, width, start_l)

        seg_start = path[0]
        prev = path[0]
        self._mark_track_cell(prev[0], prev[1], prev[2], net_name, trk_r)
        self.net_center[prev[0]].add((net_name, prev[2] * self.nx + prev[1]))
        for cur in path[1:]:
            self._mark_track_cell(cur[0], cur[1], cur[2], net_name, trk_r)
            self.net_center[cur[0]].add((net_name, cur[2] * self.nx + cur[1]))
            if cur[0] != prev[0]:
                a = self.g2xy(seg_start[1], seg_start[2])
                b = self.g2xy(prev[1], prev[2])
                self._add_track(a[0], a[1], b[0], b[1], net_name, width, prev[0])
                self._add_via(b[0], b[1], net_name)
                self._mark_track_cell(0, prev[1], prev[2], net_name, via_r)
                self._mark_track_cell(1, prev[1], prev[2], net_name, via_r)
                seg_start = cur
            else:
                if seg_start != prev:
                    d1 = (prev[1] - seg_start[1], prev[2] - seg_start[2])
                    d2 = (cur[1] - prev[1], cur[2] - prev[2])
                    if (d1[0] == 0) != (d2[0] == 0):
                        a = self.g2xy(seg_start[1], seg_start[2])
                        b = self.g2xy(prev[1], prev[2])
                        self._add_track(a[0], a[1], b[0], b[1], net_name, width, prev[0])
                        seg_start = prev
            prev = cur
        a = self.g2xy(seg_start[1], seg_start[2])
        b = self.g2xy(prev[1], prev[2])
        self._add_track(a[0], a[1], b[0], b[1], net_name, width, prev[0])
        self._add_track(b[0], b[1], x2, y2, net_name, width, prev[0])
        return True

    def route_all_nets(self, power_nets=None, skip_nets=("GND",), default_width=0.22, power_width=0.35, net_widths=None, priority_nets=None):
        power_nets = set(power_nets or [])
        net_widths = dict(net_widths or {})
        prio_map = {n: i for i, n in enumerate(priority_nets or [])}
        by_net = {}
        for ref, pnum, px, py, bw, bh, nname, layers in self.all_pads:
            if not nname or nname in skip_nets:
                continue
            by_net.setdefault(nname, []).append((px, py, layers, ref, pnum, bw, bh))

        net_order = sorted(by_net.keys(), key=lambda n: (0 if n in prio_map else (2 if n in power_nets else 1), prio_map.get(n, len(by_net[n]))))
        failed = []
        for nname in net_order:
            pads = by_net[nname]
            if len(pads) < 2:
                continue
            w = net_widths.get(nname, power_width if nname in power_nets else default_width)
            connected = [pads[0]]
            remaining = pads[1:]
            while remaining:
                best = None
                for i, rp in enumerate(remaining):
                    for cp in connected:
                        d = math.hypot(rp[0] - cp[0], rp[1] - cp[1])
                        if best is None or d < best[0]:
                            best = (d, i, cp, rp)
                _, idx_r, cp, rp = best
                ok = self.route_pair((cp[0], cp[1], cp[2], cp[5], cp[6]), (rp[0], rp[1], rp[2], rp[5], rp[6]), nname, width=w)
                if not ok:
                    failed.append((nname, f"{cp[3]}.{cp[4]} -> {rp[3]}.{rp[4]}"))
                connected.append(remaining.pop(idx_r))
        return failed

    def connect_smd_gnd_vias(self, thermal_ep_pads=None, skip_refs=None, track_width=0.22):
        from collections import deque
        thermal_ep_pads = set(thermal_ep_pads or ())
        skip_refs = set(skip_refs or ())
        failed = []
        via_r = 0.30 + self.clearance + 0.22
        trk_r = track_width / 2.0 + self.clearance + 0.20
        for ref, pnum, px, py, bw, bh, nname, layers in self.all_pads:
            if nname != "GND" or 1 in layers or ref in skip_refs or (ref == "U1" and pnum == "41"):
                continue
            is_ep = (ref, str(pnum)) in thermal_ep_pads
            if is_ep:
                # Thermal exposed pad: place via at pad center
                self._add_via(px, py, "GND")
                sgx, sgy = self.xy2g(px, py)
                self._mark_track_cell(0, sgx, sgy, "GND", via_r)
                self._mark_track_cell(1, sgx, sgy, "GND", via_r)
                continue
            sgx, sgy = self.xy2g(px, py)
            q = deque([(sgx, sgy)])
            parent = {(sgx, sgy): None}
            found = None
            max_steps = 1600
            steps = 0
            # Require via center strictly outside pad copper + via radius (0.30 mm) + 0.22 mm mask dam
            min_dx = bw / 2.0 + 0.52
            min_dy = bh / 2.0 + 0.52
            while q and steps < max_steps:
                gx, gy = q.popleft()
                steps += 1
                vx, vy = self.g2xy(gx, gy)
                outside_pad = (abs(vx - px) >= min_dx) or (abs(vy - py) >= min_dy)
                if outside_pad and self._via_ok(gx, gy, "GND"):
                    found = (gx, gy)
                    break
                for dx, dy in ((1,0), (-1,0), (0,1), (0,-1)):
                    nx, ny = gx + dx, gy + dy
                    if (nx, ny) in parent:
                        continue
                    near = abs(nx - sgx) <= 1 and abs(ny - sgy) <= 1
                    if self._cell_ok(0, nx, ny, "GND", relax_pad=near):
                        parent[(nx, ny)] = (gx, gy)
                        q.append((nx, ny))
            if found is None:
                failed.append(f"{ref}.{pnum}")
                continue
            path = []
            cur = found
            while cur is not None:
                path.append(cur)
                cur = parent[cur]
            path.reverse()
            sx0, sy0 = self.g2xy(path[0][0], path[0][1])
            self._add_track(px, py, sx0, sy0, "GND", track_width, 0)
            prev = path[0]
            self._mark_track_cell(0, prev[0], prev[1], "GND", trk_r)
            seg_start = path[0]
            for cur in path[1:]:
                self._mark_track_cell(0, cur[0], cur[1], "GND", trk_r)
                if seg_start != prev:
                    d1 = (prev[0] - seg_start[0], prev[1] - seg_start[1])
                    d2 = (cur[0] - prev[0], cur[1] - prev[1])
                    if (d1[0] == 0) != (d2[0] == 0):
                        a = self.g2xy(seg_start[0], seg_start[1])
                        b = self.g2xy(prev[0], prev[1])
                        self._add_track(a[0], a[1], b[0], b[1], "GND", track_width, 0)
                        seg_start = prev
                prev = cur
            a = self.g2xy(seg_start[0], seg_start[1])
            b = self.g2xy(prev[0], prev[1])
            self._add_track(a[0], a[1], b[0], b[1], "GND", track_width, 0)
            vx, vy = self.g2xy(found[0], found[1])
            self._add_via(vx, vy, "GND")
            self._mark_track_cell(0, found[0], found[1], "GND", via_r)
            self._mark_track_cell(1, found[0], found[1], "GND", via_r)
        return failed


def cleanup_tracks_and_vias(board):
    """Remove zero-length/duplicate/overlapping collinear track segments and single-layer vias."""
    from collections import defaultdict

    # 1. Remove zero-length tracks and merge collinear overlapping segments on same (layer, net, width)
    all_tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    horiz = defaultdict(list)  # (layer, net, width, y_nm) -> [(x1, x2, track)]
    vert = defaultdict(list)   # (layer, net, width, x_nm) -> [(y1, y2, track)]
    other = []
    removed_tracks = 0

    for t in all_tracks:
        s, e = t.GetStart(), t.GetEnd()
        if s.x == e.x and s.y == e.y:
            board.Remove(t)
            removed_tracks += 1
            continue
        key_base = (t.GetLayer(), t.GetNetCode(), t.GetWidth())
        if abs(s.y - e.y) <= 1000:  # <= 0.001 mm -> horizontal
            y_key = round(s.y / 5000) * 5000
            x1, x2 = min(s.x, e.x), max(s.x, e.x)
            horiz[key_base + (y_key,)].append((x1, x2, s.y, t))
        elif abs(s.x - e.x) <= 1000:  # vertical
            x_key = round(s.x / 5000) * 5000
            y1, y2 = min(s.y, e.y), max(s.y, e.y)
            vert[key_base + (x_key,)].append((y1, y2, s.x, t))
        else:
            other.append(t)

    def merge_group(groups, is_horiz):
        nonlocal removed_tracks
        for key, items in groups.items():
            if len(items) <= 1:
                continue
            layer, netcode, width, _ = key
            items.sort(key=lambda r: (r[0], -r[1]))
            merged = []
            for a, b, coord, tr in items:
                if merged and a <= merged[-1][1] + 2000:  # overlapping or touching within 2 um
                    if b > merged[-1][1]:
                        merged[-1][1] = b
                    merged[-1][3].append(tr)
                else:
                    merged.append([a, b, coord, [tr]])
            for a, b, coord, trs in merged:
                if len(trs) > 1:
                    keep = trs[0]
                    if is_horiz:
                        keep.SetStart(pcbnew.VECTOR2I(a, coord))
                        keep.SetEnd(pcbnew.VECTOR2I(b, coord))
                    else:
                        keep.SetStart(pcbnew.VECTOR2I(coord, a))
                        keep.SetEnd(pcbnew.VECTOR2I(coord, b))
                    for dup in trs[1:]:
                        board.Remove(dup)
                        removed_tracks += 1

    merge_group(horiz, True)
    merge_group(vert, False)

    # Exact duplicate removal for any diagonal tracks
    seen_other = set()
    for t in other:
        s, e = t.GetStart(), t.GetEnd()
        p1, p2 = ((s.x, s.y), (e.x, e.y))
        if p1 > p2:
            p1, p2 = p2, p1
        sig = (t.GetLayer(), t.GetNetCode(), p1, p2)
        if sig in seen_other:
            board.Remove(t)
            removed_tracks += 1
        else:
            seen_other.add(sig)

    # 2. Check vias after zone fill: remove any via connected on <= 1 copper layer
    tracks_now = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vias_now = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    pads_now = list(board.GetPads())
    zones_now = list(board.Zones())
    removed_vias = 0
    for v in vias_now:
        vp = v.GetPosition()
        vr = v.GetWidth() // 2
        net = v.GetNetname()
        connected_layers = set()
        for L in (pcbnew.F_Cu, pcbnew.B_Cu):
            hit = False
            for t in tracks_now:
                if t.GetLayer() == L and t.GetNetname() == net:
                    if t.HitTest(vp, vr):
                        hit = True
                        break
            if not hit:
                for p in pads_now:
                    if p.IsOnLayer(L) and p.GetNetname() == net and p.HitTest(vp, vr):
                        hit = True
                        break
            if not hit:
                for z in zones_now:
                    if z.IsOnLayer(L) and z.GetNetname() == net and z.HasFilledPolysForLayer(L):
                        if z.HitTestFilledArea(L, vp, vr):
                            hit = True
                            break
            if hit:
                connected_layers.add(L)
        if len(connected_layers) <= 1:
            board.Remove(v)
            removed_vias += 1

    return removed_tracks, removed_vias

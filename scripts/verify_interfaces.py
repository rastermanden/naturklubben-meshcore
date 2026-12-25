#!/usr/bin/env python3
"""Interface-contract gate (§3.7): verifies hardware/interfaces.yaml against KiCad 9 schematic netlist
and PCB footprints/pads. Works with kicad-cli (when available) or direct .kicad_pcb pad check."""
import pathlib, re, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
YAML_PATH = ROOT / "hardware" / "interfaces.yaml"


def parse_simple_yaml(text):
    """Minimal YAML parser for hardware/interfaces.yaml (no PyYAML dependency required in CI)."""
    data = {"connectors": {}}
    cur_conn = None
    in_pins = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        s = line.strip()
        if indent == 0:
            in_pins = False
            cur_conn = None
            if ":" in s:
                k, v = s.split(":", 1)
                if k.strip() != "connectors":
                    data[k.strip()] = v.strip().strip('"').strip("'")
        elif indent == 2 and s.endswith(":"):
            cur_conn = s[:-1].strip()
            data["connectors"][cur_conn] = {"pins": {}}
            in_pins = False
        elif indent == 4 and cur_conn:
            if s == "pins:":
                in_pins = True
            else:
                in_pins = False
                k, v = s.split(":", 1)
                data["connectors"][cur_conn][k.strip()] = v.strip().strip('"').strip("'")
        elif indent == 6 and cur_conn and in_pins:
            k, v = s.split(":", 1)
            data["connectors"][cur_conn]["pins"][k.strip().strip('"').strip("'")] = v.strip().strip('"').strip("'")
    return data


def check_with_kicad_netlist(sch_path, spec):
    with tempfile.TemporaryDirectory() as td:
        net_path = pathlib.Path(td) / "netlist.net"
        subprocess.run(
            ["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(net_path), str(sch_path)],
            check=True, capture_output=True, text=True,
        )
        txt = net_path.read_text(encoding="utf-8")

    # Parse components (ref -> footprint)
    comp_fp = {}
    for m in re.finditer(r'\(comp \(ref "([^"]+)"\).*?\(footprint "([^"]+)"\)', txt, re.S):
        comp_fp[m.group(1)] = m.group(2)

    # Parse nets with balanced parentheses (works regardless of KiCad indentation)
    pin_net = {}
    for net_m in re.finditer(r'\(net\s+\(code\s+"[^"]+"\)\s+\(name\s+"([^"]+)"\)', txt):
        nname = net_m.group(1).lstrip("/")
        start = net_m.start()
        depth, end = 0, start
        for idx in range(start, len(txt)):
            if txt[idx] == "(":
                depth += 1
            elif txt[idx] == ")":
                depth -= 1
                if depth == 0:
                    end = idx + 1
                    break
        body = txt[start:end]
        for nm in re.finditer(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)', body):
            pin_net[(nm.group(1), nm.group(2))] = nname

    errors = []
    for ref, cspec in spec["connectors"].items():
        if ref not in comp_fp:
            errors.append(f"Connector {ref} missing from schematic netlist")
            continue
        fp_sub = cspec.get("footprint_contains", "")
        if fp_sub and fp_sub not in comp_fp[ref]:
            errors.append(f"{ref}: footprint '{comp_fp[ref]}' does not contain '{fp_sub}'")
        for pin, exp_net in cspec["pins"].items():
            got = pin_net.get((ref, str(pin)))
            if got != exp_net:
                errors.append(f"{ref}.{pin}: expected net '{exp_net}', got '{got}'")
    return errors


def blocks(text, head):
    """Yield s-expression blocks starting with '(head' (balanced parentheses)."""
    out, i, key = [], 0, "(" + head
    while True:
        i = text.find(key, i)
        if i < 0:
            return out
        nxt = text[i + len(key):i + len(key) + 1]
        if nxt not in (" ", "\n", "\t", "("):
            i += len(key)
            continue
        depth, j, in_str = 0, i, False
        while j < len(text):
            c = text[j]
            if c == '"' and text[j - 1] != "\\":
                in_str = not in_str
            elif not in_str:
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        break
            j += 1
        out.append(text[i:j + 1])
        i = j + 1


def check_with_pcb_text(pcb_path, spec):
    """KiCad-less fallback: read connector pads and their nets straight from the .kicad_pcb text."""
    txt = pcb_path.read_text(encoding="utf-8")
    fps = {}
    for fp in blocks(txt, "footprint"):
        ref = None
        for prop in (r'\(property\s+"Reference"\s+"([^"]+)"', r'\(fp_text\s+reference\s+"([^"]+)"'):
            m = re.search(prop, fp)
            if m:
                ref = m.group(1)
                break
        if ref:
            fps[ref] = fp
    errors = []
    for ref, cspec in spec["connectors"].items():
        fp = fps.get(ref)
        if fp is None:
            errors.append(f"Connector {ref} missing from PCB")
            continue
        lib = re.match(r'\(footprint\s+"([^"]*)"', fp)
        libname = lib.group(1) if lib else ""
        if not libname:
            # custom footprints made by make_custom_fp have an empty library id; use the Value field
            vm = re.search(r'\(property\s+"Value"\s+"([^"]*)"', fp)
            libname = vm.group(1) if vm else ""
        fp_sub = cspec.get("footprint_contains", "")
        if fp_sub and fp_sub not in libname:
            errors.append(f"{ref}: footprint '{libname}' does not contain '{fp_sub}'")
        pads = {}
        for pd in blocks(fp, "pad"):
            m = re.match(r'\(pad\s+"([^"]*)"', pd)
            n = re.search(r'\(net\s+(?:\d+\s+)?"([^"]*)"\)', pd)
            if m:
                pads.setdefault(m.group(1), set()).add((n.group(1).lstrip("/") if n else None))
        for pin, exp_net in cspec["pins"].items():
            got = pads.get(str(pin))
            if got is None:
                errors.append(f"{ref}.{pin}: pad not found on PCB")
            elif got != {exp_net}:
                errors.append(f"{ref}.{pin}: expected net '{exp_net}', got {sorted(str(g) for g in got)}")
    return errors


def main():
    if not YAML_PATH.exists():
        print(f"FAIL: missing {YAML_PATH}")
        return 1
    spec = parse_simple_yaml(YAML_PATH.read_text(encoding="utf-8"))
    sch_path = ROOT / spec["board"]
    if not sch_path.exists():
        print(f"FAIL: schematic {sch_path} not found")
        return 1
    if shutil.which("kicad-cli"):
        errors = check_with_kicad_netlist(sch_path, spec)
        source = sch_path.name
    else:
        # KiCad-less CI: check the connector pads and nets in the .kicad_pcb text instead of skipping.
        pcb_path = sch_path.with_suffix(".kicad_pcb")
        if not pcb_path.exists():
            print(f"FAIL: kicad-cli missing and PCB {pcb_path} not found")
            return 1
        errors = check_with_pcb_text(pcb_path, spec)
        source = pcb_path.name + " (kicad-cli not installed)"
    if errors:
        for e in errors:
            print("FAIL:", e)
        return 1
    total_pins = sum(len(c["pins"]) for c in spec["connectors"].values())
    print(f"INTERFACE GATE PASS: {len(spec['connectors'])} connectors, {total_pins} pinned signals verified against {source}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

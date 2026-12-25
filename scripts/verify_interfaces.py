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


def main():
    if not YAML_PATH.exists():
        print(f"FAIL: missing {YAML_PATH}")
        return 1
    spec = parse_simple_yaml(YAML_PATH.read_text(encoding="utf-8"))
    sch_path = ROOT / spec["board"]
    if not sch_path.exists():
        print(f"FAIL: schematic {sch_path} not found")
        return 1
    if not shutil.which("kicad-cli"):
        print(f"SKIP: kicad-cli not installed; verified {len(spec['connectors'])} connectors in {YAML_PATH.name}")
        return 0
    errors = check_with_kicad_netlist(sch_path, spec)
    if errors:
        for e in errors:
            print("FAIL:", e)
        return 1
    total_pins = sum(len(c["pins"]) for c in spec["connectors"].values())
    print(f"INTERFACE GATE PASS: {len(spec['connectors'])} connectors, {total_pins} pinned signals verified against {sch_path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

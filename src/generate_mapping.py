# demo/src/generate_mapping.py
import yaml
from pathlib import Path
from anthropic import Anthropic
from src.extract_schema import extract_schema

def pause(msg="weiter"):
    input(f"\n  [ Enter: {msg} ] ")

SYSTEM = """You are a data integration expert. Your task is to proposea semantic mapping
between two ontologies. You output only valid YAML — no prose outside the YAML.

Mapping format:
  version: "1.0-proposal"
  source: <ClassName>
  target: <ClassName>
  generated_by: llm
  mappings:
    - source: <source property label, or ~ if none>
      target: <target property label>
      transform: <"direct" | human-readable expression | ~>
      confidence: <high | medium | low | none>
      note: <optional explanation>

Rules:
- confidence: high   for obvious 1:1 matches
- confidence: medium for plausible but uncertain matches
- confidence: none   for target fields with no clear source
- Include ALL target fields, even unmapped ones
- Human-readable expressions only (not code)
- Flag VAT, currency, and unit assumptions in notes
"""

def build_prompt(
    source_class: str, source_props: list[dict],
    target_class: str, target_props: list[dict],
) -> tuple[str, str]:
    def fmt(props):
        lines = []
        for p in props:
            line = f"- {p['label']}"
            if p["comment"]:
                line += f": {p['comment']}"
            lines.append(line)
        return "\n".join(lines)

    user = (
        f"Map the following source ontology to the target ontology.\n\n"
        f"SOURCE — {source_class}:\n{fmt(source_props)}\n\n"
        f"TARGET — {target_class}:\n{fmt(target_props)}\n\n"
        f"Generate the mapping YAML now."
    )
    return SYSTEM, user


def generate_mapping_proposal(
    source_ttl: Path, source_class: str,
    target_ttl: Path, target_class: str,
    output_path: Path,
):
    print(f"\n[1/4] Lese Quell-Ontologie:  {source_ttl}")
    source = extract_schema(source_ttl, source_class)
    print(f"      {len(source)} Properties gefunden:")
    for p in source:
        comment = f"  # {p['comment']}" if p["comment"] else ""
        print(f"        {p['label']} ({p['local_name']}){comment}")
    pause("Ziel-Ontologie lesen")

    print(f"\n[2/4] Lese Ziel-Ontologie:   {target_ttl}")
    target = extract_schema(target_ttl, target_class)
    print(f"      {len(target)} Properties gefunden:")
    for p in target:
        comment = f"  # {p['comment']}" if p["comment"] else ""
        print(f"        {p['label']} ({p['local_name']}){comment}")
    pause("Prompt bauen")

    print(f"\n[3/4] Baue Prompt ...")
    system, user = build_prompt(
        source_class.split("#")[-1], source,
        target_class.split("#")[-1], target,
    )
    print(f"\n--- System-Prompt ---\n{system}\n---------------------")
    pause("User-Prompt anzeigen")

    print(f"\n--- User-Prompt ---\n{user}\n-------------------")
    pause("Claude API aufrufen")

    print(f"\n      Rufe Claude API auf ...")
    client = Anthropic()
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    yaml_text = response.content[0].text.strip()
    if yaml_text.startswith("```"):
        lines = yaml_text.splitlines()
        yaml_text = "\n".join(lines[1:])
        if yaml_text.endswith("```"):
            yaml_text = yaml_text[:-3].rstrip()
    parsed = yaml.safe_load(yaml_text)

    # Post-processing: enrich with source_property / target_property, fix key order
    source_lookup = {p["label"]: p["local_name"] for p in source}
    target_lookup = {p["label"]: p["local_name"] for p in target}
    ordered_mappings = []
    for m in parsed["mappings"]:
        src = m.get("source")
        if isinstance(src, list):
            src_prop = [source_lookup.get(s) for s in src]
        elif src and src != "~":
            src_prop = source_lookup.get(src)
        else:
            src_prop = None
        entry = {"source": src, "source_property": src_prop,
                 "target": m["target"], "target_property": target_lookup.get(m["target"])}
        for k, v in m.items():
            if k not in entry:
                entry[k] = v
        ordered_mappings.append(entry)
    parsed["mappings"] = ordered_mappings

    # Prevent yaml.dump from using block-scalar style for strings (avoids trailing blank lines)
    def _str_representer(dumper, data):
        return dumper.represent_scalar("tag:yaml.org,2002:str", data.strip())

    yaml.add_representer(str, _str_representer)
    yaml_text = yaml.dump(parsed, allow_unicode=True, sort_keys=False)

    print(f"\n[4/4] Ergebnis:")
    print(f"\n--- Mapping-Vorschlag ---")
    print(yaml_text)
    print(f"-------------------------")

    pause(f"Speichern → {output_path.name}")

    output_path.write_text(yaml_text)
    print(f"\n      Gespeichert → {output_path}")

    prompts_dir = output_path.parent.parent / "prompts"
    prompts_dir.mkdir(exist_ok=True)
    (prompts_dir / "mapping_system_prompt.txt").write_text(system)
    (prompts_dir / "mapping_user_prompt.txt").write_text(user)
    print(f"      Prompts gespeichert → {prompts_dir}/mapping_*_prompt.txt")
    return parsed


if __name__ == "__main__":
    base = Path(__file__).parent.parent
    print("=== Step 1: LLM generiert Mapping-Vorschlag ===")
    generate_mapping_proposal(
        source_ttl=base / "ontologies/shop_product.ttl",
        source_class="http://devland.example/shop#ShopProduct",
        target_ttl=base / "ontologies/catalog_item.ttl",
        target_class="http://devland.example/catalog#CatalogItem",
        output_path=base / "mappings/mapping_proposal.yaml",
    )
    print("=== Fertig. ===")

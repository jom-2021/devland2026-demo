# demo/src/generate_code.py
import yaml
from pathlib import Path
from anthropic import Anthropic

def pause(msg="weiter"):
    input(f"\n  [ Enter: {msg} ] ")

PYTHON_SYSTEM = """You are a senior Python developer. Given a semantic mapping specification,
generate a clean Python function that maps a source dict to a target dict.
Output only the Python function — no explanation, no markdown fences.
The function signature must be: def map_product(source: dict) -> dict
Use descriptive inline comments for non-trivial transforms.
All source values arrive as strings (read from CSV). Cast to the correct type
inside the function (e.g. float(), int()) before any arithmetic or comparison."""

SQL_SYSTEM = """You are a senior SQL developer. Given a semantic mapping specification,
generate a SQL CREATE VIEW statement that maps source table columns to target columns.
Assume source table is named shop_products.
Target view is named catalog_items.
Output only the SQL — no explanation, no markdown fences."""

def _fmt_mappings(mapping: dict) -> str:
    lines = []
    for m in mapping["mappings"]:
        sp = m.get("source_property")
        src = str(sp) if sp else "~"
        tp = m.get("target_property") or m["target"]
        line = f"- {src} → {tp}: {m['transform']}"
        if m.get("note"):
            line += f"  # {m['note']}"
        lines.append(line)
    return "\n".join(lines)

def _source_keys(mapping: dict) -> list[str]:
    keys = []
    for m in mapping["mappings"]:
        sp = m.get("source_property")
        if isinstance(sp, list):
            keys.extend(k for k in sp if k)
        elif sp:
            keys.append(sp)
    return list(dict.fromkeys(keys))

def build_python_prompt(mapping: dict) -> tuple[str, str]:
    source_keys = _source_keys(mapping)
    keys_str = ", ".join(source_keys) if source_keys else "see field mappings"
    user = (
        f"Source class: {mapping['source']} (dict keys: {keys_str})\n"
        f"Target class: {mapping['target']}\n\n"
        f"Field mappings:\n{_fmt_mappings(mapping)}\n\n"
        f"Generate the map_product() Python function now."
    )
    return PYTHON_SYSTEM, user

def build_sql_prompt(mapping: dict) -> tuple[str, str]:
    source_keys = _source_keys(mapping)
    keys_str = ", ".join(source_keys) if source_keys else "see field mappings"
    user = (
        f"Source class: {mapping['source']} (table: shop_products, columns: {keys_str})\n"
        f"Target class: {mapping['target']} (view: catalog_items)\n\n"
        f"Field mappings:\n{_fmt_mappings(mapping)}\n\n"
        f"Generate the CREATE VIEW statement now."
    )
    return SQL_SYSTEM, user

def generate_code(mapping_path: Path, output_dir: Path):
    print(f"\n[1/5] Lese validiertes Mapping: {mapping_path}")
    mapping = yaml.safe_load(mapping_path.read_text())
    print(f"      {mapping['source']} → {mapping['target']}, {len(mapping['mappings'])} Felder:")
    for m in mapping["mappings"]:
        src = m.get("source_property") or "~"
        tgt = m.get("target_property") or m["target"]
        conf = m.get("confidence", "?")
        print(f"        {src} → {tgt}  [{conf}]")
    pause("Python-Code generieren")

    client = Anthropic()

    for i, (label, build_fn, filename) in enumerate(
        [("Python", build_python_prompt, "map_python.py"),
         ("SQL",    build_sql_prompt,    "map_sql.sql")],
        start=2
    ):
        print(f"\n[{i}/5] Generiere {label}-Code ...")
        system, user = build_fn(mapping)
        print(f"\n--- System-Prompt ({label}) ---\n{system}\n------------------------------")
        pause(f"User-Prompt ({label}) anzeigen")

        print(f"\n--- User-Prompt ({label}) ---\n{user}\n----------------------------")
        pause(f"Claude API aufrufen für {label}")

        print(f"\n      Rufe Claude API auf ...")
        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=1024,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        code = response.content[0].text.strip()
        if code.startswith("```"):
            lines = code.splitlines()
            code = "\n".join(lines[1:])
            if code.endswith("```"):
                code = code[:-3].rstrip()

        print(f"\n--- Generierter {label}-Code ---")
        print(code)
        print(f"-------------------------------")

        out = output_dir / filename
        pause(f"Speichern → {filename}")
        out.write_text(code)
        print(f"\n      Gespeichert → {out}")

        prompts_dir = output_dir.parent / "prompts"
        prompts_dir.mkdir(exist_ok=True)
        slug = label.lower()
        (prompts_dir / f"code_{slug}_system_prompt.txt").write_text(system)
        (prompts_dir / f"code_{slug}_user_prompt.txt").write_text(user)
        print(f"      Prompts gespeichert → {prompts_dir}/code_{slug}_*_prompt.txt")

if __name__ == "__main__":
    base = Path(__file__).parent.parent
    print("=== Step 3: LLM generiert Python-Code und SQL ===")
    generate_code(
        mapping_path=base / "mappings/mapping_v1.yaml",
        output_dir=base / "output",
    )
    print("\n=== Fertig. ===")

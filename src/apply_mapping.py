# demo/src/apply_mapping.py
import csv
import importlib.util
from pathlib import Path


def pause(msg="weiter"):
    input(f"\n  [ Enter: {msg} ] ")


def load_map_function(py_path: Path):
    spec = importlib.util.spec_from_file_location("map_python", py_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.map_product


def apply_mapping(csv_path: Path, map_py_path: Path, output_path: Path):
    print(f"\n[1/4] Lade generierten Mapping-Code: {map_py_path}")
    map_product = load_map_function(map_py_path)
    print(f"      Funktion 'map_product' geladen.")

    pause("CSV einlesen")

    print(f"\n[2/4] Lese Quelldaten: {csv_path}")
    rows = []
    with csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    print(f"      {len(rows)} Zeilen gelesen:")
    for r in rows:
        print(f"        { {k: v for k, v in r.items()} }")

    pause("Mapping anwenden")

    print(f"\n[3/4] Wende map_product() auf jede Zeile an ...")
    results = []
    for r in rows:
        mapped = map_product(r)
        results.append(mapped)
        print(f"        { {k: v for k, v in mapped.items()} }")

    pause(f"Speichern → {output_path.name}")

    print(f"\n[4/4] Schreibe Ergebnis → {output_path}")
    fieldnames = list(results[0].keys())
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    print(f"      {len(results)} Zeilen geschrieben.")


if __name__ == "__main__":
    base = Path(__file__).parent.parent
    print("=== Step 4: Mapping auf Daten anwenden ===")
    apply_mapping(
        csv_path=base / "data/sample_products.csv",
        map_py_path=base / "output/map_python.py",
        output_path=base / "output/catalog_items.csv",
    )
    print("\n=== Fertig. ===")

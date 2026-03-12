# demo/src/extract_schema.py
import rdflib
from pathlib import Path

SPARQL = """
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?prop ?label ?comment WHERE {
    ?prop rdfs:domain ?class ;
          rdfs:label   ?label .
    OPTIONAL { ?prop rdfs:comment ?comment }
}
"""

def extract_schema(ttl_path: Path, class_uri: str) -> list[dict]:
    g = rdflib.Graph()
    g.parse(str(ttl_path))
    class_node = rdflib.URIRef(class_uri)
    rows = g.query(SPARQL, initBindings={"class": class_node})
    return [
        {
            "label":      str(r.label),
            "comment":    str(r.comment) if r.comment else None,
            "local_name": str(r.prop).split("#")[-1],
        }
        for r in rows
    ]

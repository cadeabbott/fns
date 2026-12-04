"""Read and validate the explicit-format six-material PARTISN template."""
from pathlib import Path
import re,shlex
import numpy as np

def input_cards(path):
    # Slash begins a comment only outside quoted strings (GENDIR is a path).
    def uncomment(line):
        quote = None
        for i, char in enumerate(line):
            if char in "\"'":
                if quote == char:
                    quote = None
                elif quote is None:
                    quote = char
            elif char == "/" and quote is None:
                return line[:i]
        return line
    text = "\n".join(uncomment(line) for line in path.read_text().splitlines()[2:])
    matches = list(re.finditer(r"\b([a-zA-Z][a-zA-Z0-9_]*)\s*=", text))
    cards = {}
    for i, match in enumerate(matches):
        end = matches[i+1].start() if i+1 < len(matches) else len(text)
        value = re.split(r"(?i)(?<!\S)t(?!\S)", text[match.end():end])[0].strip()
        key = match[1].lower()
        if key in cards:
            raise ValueError("Duplicate PARTISN card: " + key)
        cards[key] = value
    return cards


def read_partisn(path):
    cards = input_cards(path)
    mesh, counts = [], []
    assert cards["igeom"].lower() == "x-y-z"
    for axis, coarse_key, fine_key in zip("xyz", ["im","jm","km"], ["it","jt","kt"]):
        # The generator writes explicit numbers, with no shorthand repeats.
        edges = np.array(cards[axis+"mesh"].split(), float)
        subdivisions = np.array(cards[axis+"ints"].split(), int)
        assert len(edges)-1 == len(subdivisions) == int(cards[coarse_key])
        assert subdivisions.sum() == int(cards[fine_key])
        assert np.all(np.diff(edges)>0) and np.all(subdivisions>0)
        mesh.append(edges)
        counts.append(subdivisions)
    im,jm,km = [len(axis)-1 for axis in mesh]
    rows = cards["zones"].split(";")
    assert not rows[-1].strip()
    rows = [np.array(row.split(), int) for row in rows[:-1]]
    assert len(rows) == jm*km and all(len(row)==im for row in rows)
    zones = np.array(rows).reshape(km,jm,im)
    assert int(cards["mt"]) == int(cards["nzone"]) == 6
    assert cards["matspec"].lower() == "wtfrac"
    names = ["fuel", "poly", "alum", "air", "steel", "concrete"]
    materials = cards["matls"].split(";")
    assignments = cards["assign"].split(";")
    assert len(materials) == len(assignments) == 6
    for number, (mat, assignment) in enumerate(zip(materials, assignments), 1):
        fields = shlex.split(mat)
        assert fields[0] == names[number-1] and len(fields)%2 == 1
        weights = np.array(fields[2::2], float)
        assert np.all(weights>0) and np.isclose(weights.sum(),1.0)
        assigned = assignment.split()
        assert assigned[:2] == [f"zone{number}", names[number-1]]
        assert float(assigned[2]) > 0
    assert set(np.unique(zones)) == {1,2,3,4,5,6}
    for boundary in ["ibl", "ibr", "ibb", "ibt", "ibfrnt", "ibback"]:
        assert int(cards[boundary]) == 0
    return mesh, counts, zones



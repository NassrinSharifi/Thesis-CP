"""Create separate synthetic verification fixtures on a whole-mm³ grid."""

from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile

from openpyxl import load_workbook

from .instance import load_instance


def digest(path: Path) -> str:
    """Return the workbook byte digest."""
    return sha256(path.read_bytes()).hexdigest()


def generate(destination: Path) -> None:
    """Create fresh fixtures and audit every edited cell against its raw source."""
    params = Path("data/parameters/verification")
    production = params / "production_assembly.xlsx"
    logistics = params / "transport_storage.xlsx"
    project = load_workbook(production, read_only=True)["Project"]
    names, values = project.values
    thickness = Decimal(str(dict(zip(names, values))["plate_thickness_mm"]))
    inputs = sorted(Path("data/raw").glob("dummy_scale_M[2-7]_*_L2.xlsx"))
    if not inputs:
        raise FileNotFoundError("No synthetic structures found")
    destination.mkdir(parents=True, exist_ok=False)
    records = []
    for source in inputs:
        original = digest(source)
        target = destination / source.name
        book = load_workbook(source)
        edits = []
        expected = {}
        for sheet, field, multiplier in (
            ("Steel Plates", "total area (mm2)", thickness),
            ("Modules (for a half)", "module volume (mm3)", Decimal(1)),
        ):
            ws = book[sheet]
            index = [c.value for c in ws[1]].index(field)
            for row in ws.iter_rows(min_row=2):
                cell = row[index]
                volume = Decimal(str(cell.value)) * multiplier
                rounded = volume.to_integral_value(rounding=ROUND_HALF_UP)
                expected[sheet, cell.coordinate] = (rounded, multiplier)
                if volume != rounded:
                    edits.append(dict(sheet=sheet, cell=cell.coordinate,
                                      original=str(cell.value), original_mm3=str(volume),
                                      new_mm3=int(rounded), delta_mm3=str(rounded-volume)))
                    cell.value = float(rounded / multiplier)
        if edits:
            book.save(target)
        else:
            copyfile(source, target)
        saved = load_workbook(target)
        raw = load_workbook(source)
        for sheet in raw:
            for row in sheet:
                for cell in row:
                    value = saved[sheet.title][cell.coordinate].value
                    key = sheet.title, cell.coordinate
                    if key in expected:
                        volume, factor = expected[key]
                        assert abs(Decimal(str(value))*factor-volume) <= Decimal("1e-6")
                    else:
                        assert value == cell.value
        inst = load_instance(target, production, logistics, "sequential")
        assert original == digest(source)
        records.append(dict(source=source.as_posix(), original_sha256=original,
                            copy_sha256=digest(target), installations=len(inst.modules),
                            edits=edits))
        print(target, len(inst.modules), len(edits))
    audit = dict(thickness_mm=str(thickness), rounding="nearest mm3, half up",
                 production_sha256=digest(production), logistics_sha256=digest(logistics),
                 structures=records)
    (destination / "manifest.json").write_text(json.dumps(audit, indent=2))


if __name__ == "__main__":
    import sys
    generate(Path(sys.argv[1]))

"""Compact sequencing of the required plate cuts (C5–C6 and C12)."""

from __future__ import annotations

from ortools.sat.python import cp_model as cp

from .instance import DAY, Instance
from .permutation import add_permutation


INDEXED_CUT_LIMIT = 128


def add_cutting(model: cp.CpModel, inst: Instance, parts: dict) -> list:
    """Order exactly the required cuts, preserving selectable lines and days.

    Slots are ordered by line and then chronologically. Concatenating the used
    positions from C5 gives this sequence, and splitting the sequence by line
    and day recovers those positions. Copies of each plate type are assigned
    to welding kits through the timing indices returned here.
    """
    plate_types = tuple(inst.plate_demand)
    lines = tuple(inst.lines)
    setting_by_copy, copies_by_type = [], {}
    for code, plate in enumerate(plate_types):
        begin = len(setting_by_copy)
        setting_by_copy.extend([code] * inst.plate_demand[plate])
        copies_by_type[plate] = iter(range(begin, len(setting_by_copy)))
    size = len(setting_by_copy)
    indexed = size <= INDEXED_CUT_LIMIT
    if indexed:
        copy_at = [model.new_int_var(0, size - 1, f"cut_{j}_plate_copy")
                   for j in range(size)]
        cut_of = [model.new_int_var(0, size - 1, f"plate_{p}_cut_index")
                  for p in range(size)]
        if size:
            model.add_inverse(copy_at, cut_of)
    # Copies of the same type are interchangeable. The indices are used only
    # to recover their finish times and the timing of the corresponding kits.
    shift = inst.cutting
    overtime_limit = shift["end_min"] - shift["regular_end_min"]
    max_duration = shift["cut_min"] + max(shift["initial_setup_min"],
                                         shift["changeover_min"])
    cuts, prices = [], []

    def tariff(line: cp.IntVar, amount, key: str, name: str):
        rates = [inst.lines[label][key] for label in lines]
        if len(set(rates)) == 1:
            return rates[0] * amount
        rate = model.new_int_var(min(rates), max(rates), f"{name}_rate")
        model.add_element(line, rates, rate)
        if isinstance(amount, int):
            return rate * amount
        limit = {"daily": 1, "operating": max_duration, "overtime": overtime_limit}[key]
        total = model.new_int_var(0, max(rates) * limit, f"{name}_charge")
        model.add_multiplication_equality(total, [rate, amount])
        return total

    for index in range(size):
        name = f"cut_{index}"
        line = model.new_int_var(0, len(lines) - 1, f"{name}_line")
        day = model.new_int_var(0, inst.days - 1, f"{name}_day")
        plate = model.new_int_var(0, len(plate_types) - 1, f"{name}_type")
        if indexed:
            model.add_element(copy_at[index], setting_by_copy, plate)
        start = model.new_int_var(0, inst.horizon, f"{name}_start")
        end = model.new_int_var(0, inst.horizon, f"{name}_end")
        duration = model.new_int_var(shift["cut_min"], max_duration, f"{name}_duration")
        model.add(start >= DAY * day + shift["open_min"])
        model.add(end <= DAY * day + shift["end_min"])
        model.add(end == start + duration)
        if cuts:
            prior = cuts[-1]
            model.add(line >= prior["line"])
            same_line = model.new_bool_var(f"{name}_same_line")
            model.add(line == prior["line"]).only_enforce_if(same_line)
            model.add(line > prior["line"]).only_enforce_if(~same_line)
            model.add(start >= prior["end"]).only_enforce_if(same_line)
            same_type = model.new_bool_var(f"{name}_same_type")
            model.add(plate == prior["plate"]).only_enforce_if(same_type)
            model.add(plate != prior["plate"]).only_enforce_if(~same_type)
            model.add(duration == shift["cut_min"]).only_enforce_if([same_line, same_type])
            model.add(duration == shift["cut_min"] + shift["changeover_min"]
                      ).only_enforce_if([same_line, ~same_type])
            model.add(duration == shift["cut_min"] + shift["initial_setup_min"]
                      ).only_enforce_if(~same_line)
            first = model.new_bool_var(f"{name}_first_in_shift")
            key = line * inst.days + day
            prior_key = prior["line"] * inst.days + prior["day"]
            model.add(key > prior_key).only_enforce_if(first)
            model.add(key == prior_key).only_enforce_if(~first)
        else:
            model.add(duration == shift["cut_min"] + shift["initial_setup_min"])
            first = 1
        close = DAY * day + shift["regular_end_min"]
        end_late = model.new_int_var(0, overtime_limit, f"{name}_end_late")
        start_late = model.new_int_var(0, overtime_limit, f"{name}_start_late")
        overtime = model.new_int_var(0, overtime_limit, f"{name}_overtime")
        model.add_max_equality(end_late, [0, end - close])
        model.add_max_equality(start_late, [0, start - close])
        model.add(overtime == end_late - start_late)
        prices.extend((tariff(line, first, "daily", f"{name}_daily"),
                       tariff(line, duration, "operating", f"{name}_operating"),
                       tariff(line, overtime, "overtime", f"{name}_premium")))
        cuts.append(dict(line=line, day=day, plate=plate, start=start, end=end))

    cut_ends = [slot["end"] for slot in cuts]
    ready, payloads = {}, []
    width = inst.horizon + 1
    for module in inst.modules:
        kit = []
        for plate, quantity in inst.bom[module.type].items():
            earlier_copy = None
            for _ in range(quantity):
                copy = next(copies_by_type[plate])
                if indexed and earlier_copy is not None:
                    model.add(cut_of[earlier_copy] < cut_of[copy])
                earlier_copy = copy
                finish = model.new_int_var(0, inst.horizon, f"plate_{copy}_ready")
                if indexed:
                    model.add_element(cut_of[copy], cut_ends, finish)
                else:
                    payloads.append((setting_by_copy[copy] * width + finish,))
                kit.append((plate, finish))
        ready[module.id] = kit
    if not indexed:
        paired = [(slot["plate"] * width + slot["end"],) for slot in cuts]
        dummy = len(plate_types) * width
        parts["plate_switches"] = add_permutation(
            model, paired, payloads, (dummy,), (dummy,), "plate_matching",
        )
    parts.update(cutting_sequence=cuts, cutting_lines=lines,
                 cutting_types=plate_types, plate_kits=ready)
    return prices

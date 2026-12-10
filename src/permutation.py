"""Rearrangeable permutation constraints with a logarithmic switch depth."""

from __future__ import annotations

from collections.abc import Sequence

from ortools.sat.python import cp_model as cp


def add_permutation(
    model: cp.CpModel, inputs: Sequence, outputs: Sequence,
    maximum: tuple[int, ...], padding: tuple[int, ...], name: str,
) -> dict[str, cp.IntVar]:
    """Constrain equal-length lists to a permutation using a Beneš network.

    Padding adds the same payload multiset to both sides. For any desired
    permutation, the connections between input and output
    pairs form disjoint even cycles. Alternating the edges of each cycle
    assigns one member of each pair to each recursive half of the network.
    """
    count = len(inputs)
    if count != len(outputs):
        raise ValueError("Permutation endpoints must have equal lengths")
    if count <= 1:
        if count:
            for left, right in zip(inputs[0], outputs[0], strict=True):
                model.add(left == right)
        return {}
    size = 1 << (count - 1).bit_length()
    filler = [padding] * (size - count)
    switches = {}

    def switch(left: Sequence, right: Sequence, tag: str) -> None:
        straight = model.new_bool_var(tag)
        switches[tag] = straight
        for column in range(len(maximum)):
            model.add(left[0][column] == right[0][column]).only_enforce_if(straight)
            model.add(left[1][column] == right[1][column]).only_enforce_if(straight)
            model.add(left[0][column] == right[1][column]).only_enforce_if(~straight)
            model.add(left[1][column] == right[0][column]).only_enforce_if(~straight)

    def route(left: Sequence, right: Sequence, tag: str) -> None:
        if len(left) == 2:
            switch(left, right, tag)
            return
        entering = [[], []]
        leaving = [[], []]
        for pair in range(len(left) // 2):
            low, high = 2 * pair, 2 * pair + 2
            prefix = f"{tag}_{pair}"
            ports_in = [
                tuple(model.new_int_var(0, limit, f"{prefix}_entry{half}_{i}")
                      for i, limit in enumerate(maximum))
                for half in range(2)
            ]
            ports_out = [
                tuple(model.new_int_var(0, limit, f"{prefix}_exit{half}_{i}")
                      for i, limit in enumerate(maximum))
                for half in range(2)
            ]
            switch(left[low:high], ports_in, f"{prefix}_enter")
            switch(ports_out, right[low:high], f"{prefix}_leave")
            for half in range(2):
                entering[half].append(ports_in[half])
                leaving[half].append(ports_out[half])
        for half in range(2):
            route(entering[half], leaving[half], f"{tag}_{half}")

    route([*inputs, *filler], [*outputs, *filler], name)
    return switches

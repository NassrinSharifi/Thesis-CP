# Input data

`raw/` contains byte-identical copies of the old structure and synthetic
workbooks. They are historical inputs, not a finalized schema for the new
generalized model. Keep them unchanged. The new data adapter must support
arbitrary plate multiplicities, module instances, slices, and precedences.

`parameters/` is reserved for reviewed new-model inputs. The previous
cp_parameters.json is archived only; its case-study values are placeholders.
Source hashes are recorded in docs/migration_manifest.json.

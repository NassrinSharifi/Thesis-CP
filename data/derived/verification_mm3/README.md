# Synthetic verification copies

Use the verification operating parameters only. Run
`python -m src.synthetic_grid <fresh-output-directory>` from the repository
root. The generator refuses existing destinations. [Manifest](manifest.json)
records source and output hashes, operating workbook hashes, each edited
cell and its signed volume deviation. Rebuilt Excel archives may have
different timestamps. Compare normalized data for reproducibility.

Round module and individual plate volumes to nearest whole mm³, ties
upward. Store plate area as rounded volume divided by verification
thickness. Read the saved workbook back and check within the existing
loader tolerance. Other cell values and raw files must match.
The largest absolute adjustment was 0.4285714284 mm³. Four, six and
ten installations normalize identically to their original workbooks.
Use the derived copies as distinct benchmarks wherever the originals
failed exact loading. No inference about the original boundary cases
or the reviewed 432-installation inputs follows from these copies.

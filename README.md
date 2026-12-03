# River Attribute Consistency Checker

A QGIS plugin by **GeosciCorner-Project** for checking attribute consistency between river line features and water-body polygon features.

- **Repository:** https://github.com/geoscicorner-project/RiverAttributeConsistencyChecker
- **Author:** GeosciCorner-Project
- **Contact:** geoscicorner@gmail.com
- **License:** GNU General Public License v2.0 or later
- **Minimum QGIS version:** 3.22

## Features

- Custom plugin icon shown in the QGIS Plugin Manager, Plugins menu, toolbar, and dialog window.

- Compare between 1 and 4 user-selected attribute pairs between a line layer and a polygon layer.
- Every active attribute pair must match for a relationship to be marked `OK`.
- Check every polygon that has a meaningful line overlap.
- Ignore portions of river lines that fall outside polygons.
- Support lines overlapping multiple polygons, including at complex intersections.
- Configure a minimum overlap length.
- Optionally ignore uppercase/lowercase differences and leading/trailing spaces.
- Create two output layers:
  - `River_Line_Polygon_Check`: all retained line-polygon relationships checked.
  - `River_Attribute_Errors`: only retained relationships with one or more mismatched attribute pairs.
- Output to temporary memory layers or a GeoPackage.

## Final-output segment filter

The plugin automatically removes an individual clipped segment from both output layers when both conditions are met:

1. One endpoint is on or within the internal 0.2 metre (20 cm) tolerance of the current polygon boundary.
2. The opposite endpoint is inside that polygon and meets a different source line feature (a different feature ID).

The filter is applied after the attribute comparison. It does not change the original clipping or attribute-comparison workflow. If a result contains multiple clipped parts, only qualifying parts are removed; other parts remain.

## Installation

### From a ZIP file

1. Open QGIS.
2. Select **Plugins → Manage and Install Plugins…**.
3. Choose **Install from ZIP**.
4. Select the plugin ZIP archive.
5. Enable **River Attribute Consistency Checker**.

### Manual installation

Extract the `RiverAttributeConsistencyChecker` folder into the QGIS profile plugin directory.

On Windows, the default location is:

```text
%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\
```

Restart QGIS and enable the plugin from **Plugins → Manage and Install Plugins…**.

## Usage

1. Load the river line layer and corresponding polygon layer into QGIS.
2. Open **Plugins → River Attribute Consistency Checker**.
3. Select the river line and polygon layers.
4. Choose between 1 and 4 attribute pairs, then map each line field to its corresponding polygon field.
5. Set the minimum overlap length (default: 1 metre).
6. Choose memory output or select a GeoPackage destination.
7. Run the check.

Results can be written to a GeoPackage or to two separate ESRI Shapefiles.

## Output attributes

Both output layers include:

| Field | Description |
|---|---|
| `line_fid` | Feature ID of the source line feature |
| `poly_fid` | Feature ID of the source polygon feature |
| `overlap_m` | Retained overlap length in metres |
| `line_a1`, `poly_a1` | Values for the first selected attribute pair |
| `a1_ok` | `YES` or `NO` comparison result for the first pair |
| `line_a2`, `poly_a2`, `a2_ok` | Values and comparison result for the second pair, when selected |
| `line_a3`, `poly_a3`, `a3_ok` | Values and comparison result for the third pair, when selected |
| `line_a4`, `poly_a4`, `a4_ok` | Values and comparison result for the fourth pair, when selected |
| `status` | `OK` only when all active pairs match; otherwise `ERROR` |
| `error` | Identifies the mismatched attribute pair or pairs |

`line_fid` and `poly_fid` are provider feature IDs and should not be treated as permanent business identifiers. Only the selected attribute-pair fields are included in the output.

## Processing notes

- Processing is performed in the line layer CRS. Polygon geometries are transformed when the layer CRSs differ.
- Overlap length is measured geodesically and reported in metres.
- Point-only touches do not produce meaningful line segments and are ignored.
- A line crossing multiple polygons is checked against each polygon with a qualifying overlap.
- The final-output filter uses a fixed internal endpoint tolerance of 0.2 metres (20 cm).
- The plugin requires valid CRS definitions for both input layers.

## Flexible attribute mapping (v1.1.0)

The Attribute Mapping panel supports 1–4 attribute pairs. Select the corresponding line and polygon fields for each active pair. Unused rows are hidden. A relationship is marked `OK` only when every active pair matches. Output comparison fields use generic names (`line_a1`, `poly_a1`, `a1_ok`, and so on) so the same workflow can compare any selected attributes.

## Compatibility

Designed for QGIS 3.22 and later. The plugin uses the PyQGIS API available in supported QGIS 3.x environments. Runtime behavior should be validated with the target QGIS installation and data.

## Contributing and issue reports

Please report bugs and feature requests through the repository issue tracker:

https://github.com/geoscicorner-project/RiverAttributeConsistencyChecker/issues

## License

This project is distributed under the GNU General Public License, version 2 or (at your option) any later version. See [LICENSE](LICENSE).


## Interface and endpoint filtering

- The plugin interface and user messages are provided in English.
- The boundary-to-junction segment exclusion uses a 0.2 m (20 cm) endpoint tolerance.
- This tolerance is separate from the minimum line-polygon overlap length setting.


### Output formats

Results can be saved as either a single GeoPackage (`.gpkg`) containing both output layers, or as ESRI Shapefiles (`.shp`) written as two separate datasets: `*_River_Line_Polygon_Check.shp` and `*_River_Attribute_Errors.shp`.


### Processing diagnostics

If a check fails, the dialog provides the processing stage, relevant line and polygon feature IDs where available, and a Python traceback in the detailed error section. Intersection-result line components are traversed iteratively to avoid Python recursion-depth failures from nested geometry collections.


### Live processing diagnostics

The dialog reports separate progress for polygon indexing, line indexing, line-polygon intersection checks, and output writing. It displays elapsed time, the current feature ID, candidate polygon counts, checked relationship counts, and a bounded activity log. The dialog periodically processes Qt events to remain responsive during long checks. Processing remains on the QGIS main thread to avoid unsafe background access to project layers and data providers.

### GeometryCollection handling (v1.0.4 maintenance fix)

Intersection results are traversed only when their flattened WKB type is an actual `GeometryCollection`. Simple point and polygon components are ignored directly, avoiding repeated one-child expansion of PointZ geometries. Line and multiline components continue to be extracted for overlap-length evaluation.

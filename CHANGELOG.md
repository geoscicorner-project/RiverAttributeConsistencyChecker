Version 1.1.0 - Flexible attribute mapping and interface improvements

- Added support for selecting between 1 and 4 attribute pairs for each line-polygon comparison.
- Generalized attribute comparison and mismatch reporting across all active attribute pairs.
- Added a compact three-column attribute-mapping layout with expanded line and polygon field selectors.
- Preserved the existing river line-polygon workflow, meaningful-overlap handling, touch-only filtering, and final endpoint filter.
- Retained the 20 cm (0.2 m) boundary-to-junction endpoint tolerance.
- Retained temporary memory output and GeoPackage/Shapefile output options.
- Kept the existing plugin package identity so this release updates the installed River Attribute Consistency Checker.


## Flexible Attribute Mapping (based on v1.0.4)
- Added a 1–4 attribute-pair selector and compact three-column mapping grid.
- Generalized comparison and mismatch reporting across all active pairs.
- Preserved the existing geometry processing, filtering, progress display, and output layer workflow.
## v1.0.4 – Compact progress status

- Replaced the multi-line live status above the progress bar with a fixed single-line feature counter.
- Displays the current polygon or line feature position during indexing, and the processed line position during intersection checks.
- Keeps the last line counter visible while an individual line-polygon pair is being processed, preventing layout movement.
- Detailed diagnostic history below the progress bar remains available.

## 1.0.4 - Throttled GeometryCollection diagnostics

- Throttle component-level status refreshes to the normal UI update interval instead of forcing a UI refresh for every geometry API call.
- Stop writing every low-level component operation to the diagnostic text log; retain the latest component and operation in the live status line.
- Preserve the iterative GeometryCollection traversal, intersection logic, minimum overlap threshold, attribute comparison, and 20 cm endpoint filter.
- Keep the plugin version at 1.0.4.

# Changelog

## 1.0.4 - Pair-stage diagnostics

- Added separate start/completion diagnostics for intersection, line-component extraction, overlap-length measurement, endpoint filtering, and output writing.
- Display the intersection result geometry type, empty status, extracted line-part count, measured lengths, operation durations, and line/polygon FIDs.
- Display native vertex counts when supported by the installed QGIS build.
- Keep the touch-only pre-check, attribute comparison, minimum overlap threshold, and 20 cm endpoint filter unchanged.
- Diagnostic status is updated before each potentially expensive operation so the last visible operation helps identify where processing is hanging.


## 1.0.4 – English UI, 20 cm endpoint tolerance, output formats, and security cleanup

- Translated the plugin interface, prompts, and completion messages into English.
- Translated result indicators to `YES`/`NO` and error codes to English labels.
- Reduced the boundary-to-junction endpoint filter tolerance from 0.5 m to 0.2 m (20 cm).
- Retained output format selection for GeoPackage and ESRI Shapefile.
- Shapefile output is written as two separate files for the full check and error subset.
- Removed a broad exception handler that silently skipped failed line-polygon intersection operations; failures now reach the existing check-level error handler.
- Replaced recursive intersection-result line extraction with iterative stack traversal.
- Added live progress for polygon indexing, line indexing, intersection checking, and output writing.
- Added current line/polygon candidate counts, feature IDs, elapsed time, and an activity log.
- Added periodic UI event processing so the dialog can repaint and remain responsive during checks.
- Retained detailed Python traceback diagnostics for failures.
- Preserved the attribute comparison workflow and 20 cm endpoint filter tolerance.
- Kept the plugin version at 1.0.4.


## 1.0.4 - 2026-12-01

- Added a custom River Attribute Consistency Checker icon (`icon.png`).
- Registered the icon in QGIS plugin metadata so it appears in the Plugin Manager.
- Applied the icon to the QGIS Plugins menu action, toolbar action, and dialog window.
- Added tooltip and What’s This help text to the plugin action.

All notable changes to **River Attribute Consistency Checker** are documented here.

## 1.0.3 - 2026-12-01

- Fixed compatibility of the automatic final-output segment filter with PyQGIS builds that do not expose `QgsGeometry.closestPoint()`.
- Replaced nearest-point calls with `QgsGeometry.distance()`.
- Retained the original dialog, clipping, overlap segmentation, and attribute-comparison workflow.
- Retained the automatic 0.5 metre endpoint filter.

## 1.0.2 - 2026-12-01

- Fixed compatibility with PyQGIS builds that do not expose `QgsGeometry.boundary()`.
- Constructed polygon boundary geometry from polygon rings.
- Kept the original dialog and processing workflow unchanged.

## 1.0.1 - 2026-12-01

- Added an automatic final-output filter for clipped segments that start/end at a polygon boundary and meet another source line feature at the opposite endpoint.
- Applied the filter to both `River_Line_Polygon_Check` and `River_Attribute_Errors`.
- Kept the filter out of the user interface; the endpoint tolerance is fixed internally at 0.5 metres.
- Preserved the original clipping and attribute-comparison workflow.

## 1.0.0

- Initial functional release.
- Compared river name and water-type attributes between line and polygon layers.
- Created a complete check output and an error-only output.
- Supported temporary memory output and GeoPackage output.

- Added a touch-only spatial relation pre-check so line/polygon pairs that meet only at boundary points are skipped before the expensive intersection overlay.
- Added live pair counters: pairs started, intersections completed, touch-only pairs skipped, and valid output pairs. The current line and polygon FIDs are shown, along with whether the plugin is testing a touch-only relation or running the intersection overlay.
## 1.0.4 – Geometry Component Trace
- Added per-component tracing around QGIS geometry API calls during GeometryCollection extraction.
- Logs before and after isEmpty, wkbType, geometryType, isMultipart, asPolyline, asMultiPolyline, asGeometryCollection, and fromPolylineXY calls.
- Retained the existing iterative traversal, touch-only filtering, overlap threshold, attribute comparison, endpoint filter, and output workflow.

## v1.0.4 – GeometryCollection extraction fix

- Only expand a geometry when its flattened WKB type is `GeometryCollection`.
- Skip non-line Point/Polygon and multi-point/multi-polygon components without calling `asGeometryCollection()`.
- Prevented the repeated one-child traversal observed for PointZ components.
- Kept line extraction, attribute comparison, 1 m minimum overlap, and 0.2 m endpoint tolerance unchanged.

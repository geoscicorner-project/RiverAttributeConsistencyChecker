# Changelog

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

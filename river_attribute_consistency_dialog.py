# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 GeosciCorner-Project
import os
import math
from qgis.PyQt.QtCore import Qt, QVariant
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QComboBox,
    QDoubleSpinBox, QCheckBox, QPushButton, QMessageBox, QFileDialog,
    QGroupBox, QProgressBar
)
from qgis.core import (
    QgsProject, QgsVectorLayer, QgsWkbTypes, QgsField, QgsFeature,
    QgsGeometry, QgsSpatialIndex, QgsCoordinateReferenceSystem,
    QgsVectorFileWriter, QgsCoordinateTransform, QgsDistanceArea,
    QgsRectangle, QgsUnitTypes
)


class RiverAttributeConsistencyDialog(QDialog):
    def __init__(self, iface):
        super().__init__(iface.mainWindow())
        self.setWindowIcon(QIcon(os.path.join(os.path.dirname(__file__), "icon.png")))
        self.iface = iface
        self.setWindowTitle("River Attribute Consistency Checker")
        self.resize(560, 520)
        self._build_ui()
        self.refresh_layers()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        intro = QLabel(
            "Compares river-line attributes with every polygon that has a meaningful line overlap. "
            "Line portions outside polygons are not treated as errors."
            ""
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        data_group = QGroupBox("Input Data")
        form = QFormLayout(data_group)
        self.line_layer = QComboBox()
        self.poly_layer = QComboBox()
        form.addRow("River line layer:", self.line_layer)
        form.addRow("River polygon layer:", self.poly_layer)
        self.refresh_button = QPushButton("Refresh layer")
        self.refresh_button.clicked.connect(self.refresh_layers)
        form.addRow("", self.refresh_button)
        layout.addWidget(data_group)

        attr_group = QGroupBox("Attribute Mapping")
        attr_form = QFormLayout(attr_group)
        self.line_name = QComboBox()
        self.poly_name = QComboBox()
        self.line_type = QComboBox()
        self.poly_type = QComboBox()
        attr_form.addRow("Object name – line:", self.line_name)
        attr_form.addRow("Object name – polygon:", self.poly_name)
        attr_form.addRow("Water type – line:", self.line_type)
        attr_form.addRow("Water type – polygon:", self.poly_type)
        layout.addWidget(attr_group)

        opt_group = QGroupBox("Check Settings")
        opt_form = QFormLayout(opt_group)
        self.min_overlap = QDoubleSpinBox()
        self.min_overlap.setRange(0.0, 1000000.0)
        self.min_overlap.setDecimals(3)
        self.min_overlap.setValue(1.0)
        self.min_overlap.setSuffix(" m")
        self.min_overlap.setToolTip("Line-polygon overlaps shorter than this value are ignored.")
        opt_form.addRow("Minimum overlap length:", self.min_overlap)
        self.ignore_case = QCheckBox("Ignore case differences")
        self.ignore_case.setChecked(True)
        self.trim_spaces = QCheckBox("Ignore leading/trailing spaces")
        self.trim_spaces.setChecked(True)
        opt_form.addRow("", self.ignore_case)
        opt_form.addRow("", self.trim_spaces)
        layout.addWidget(opt_group)

        out_group = QGroupBox("Output")
        out_layout = QVBoxLayout(out_group)
        self.memory_output = QCheckBox("Add results as temporary / memory layers")
        self.memory_output.setChecked(True)
        out_layout.addWidget(self.memory_output)
        format_row = QHBoxLayout()
        format_row.addWidget(QLabel("Output format:"))
        self.output_format = QComboBox()
        self.output_format.addItem("GeoPackage (*.gpkg)", "GPKG")
        self.output_format.addItem("ESRI Shapefile (*.shp)", "ESRI Shapefile")
        format_row.addWidget(self.output_format)
        out_layout.addLayout(format_row)
        self.save_output = QPushButton("Choose output file…")
        self.save_output.clicked.connect(self._choose_output)
        out_layout.addWidget(self.save_output)
        self.output_path_label = QLabel("Not selected")
        self.output_path_label.setWordWrap(True)
        out_layout.addWidget(self.output_path_label)
        layout.addWidget(out_group)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        buttons = QHBoxLayout()
        buttons.addStretch()
        self.run_button = QPushButton("Run Check")
        self.run_button.clicked.connect(self.run_check)
        self.close_button = QPushButton("Close")
        self.close_button.clicked.connect(self.close)
        buttons.addWidget(self.run_button)
        buttons.addWidget(self.close_button)
        layout.addLayout(buttons)

        self._output_path = None
        self.output_format.currentIndexChanged.connect(self._output_format_changed)
        self.line_layer.currentIndexChanged.connect(self._line_layer_changed)
        self.poly_layer.currentIndexChanged.connect(self._poly_layer_changed)

    def refresh_layers(self):
        current_line = self.line_layer.currentData() if self.line_layer.count() else None
        current_poly = self.poly_layer.currentData() if self.poly_layer.count() else None
        self.line_layer.blockSignals(True)
        self.poly_layer.blockSignals(True)
        self.line_layer.clear()
        self.poly_layer.clear()
        for layer in QgsProject.instance().mapLayers().values():
            if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
                continue
            if QgsWkbTypes.geometryType(layer.wkbType()) == QgsWkbTypes.LineGeometry:
                self.line_layer.addItem(layer.name(), layer.id())
            elif QgsWkbTypes.geometryType(layer.wkbType()) == QgsWkbTypes.PolygonGeometry:
                self.poly_layer.addItem(layer.name(), layer.id())
        if current_line:
            idx = self.line_layer.findData(current_line)
            if idx >= 0:
                self.line_layer.setCurrentIndex(idx)
        if current_poly:
            idx = self.poly_layer.findData(current_poly)
            if idx >= 0:
                self.poly_layer.setCurrentIndex(idx)
        self.line_layer.blockSignals(False)
        self.poly_layer.blockSignals(False)
        self._line_layer_changed()
        self._poly_layer_changed()

    def _get_layer(self, combo):
        layer_id = combo.currentData()
        return QgsProject.instance().mapLayer(layer_id) if layer_id else None

    def _populate_fields(self, combo, layer):
        combo.clear()
        if layer:
            for field in layer.fields():
                combo.addItem(field.name(), field.name())

    def _line_layer_changed(self):
        self._populate_fields(self.line_name, self._get_layer(self.line_layer))
        self._populate_fields(self.line_type, self._get_layer(self.line_layer))

    def _poly_layer_changed(self):
        self._populate_fields(self.poly_name, self._get_layer(self.poly_layer))
        self._populate_fields(self.poly_type, self._get_layer(self.poly_layer))

    def _output_format_changed(self):
        self._output_path = None
        self.output_path_label.setText("Not selected")
        self.save_output.setText(
            "Choose GeoPackage file…" if self.output_format.currentData() == "GPKG"
            else "Choose Shapefile output name…"
        )

    def _choose_output(self):
        if self.output_format.currentData() == "GPKG":
            path, _ = QFileDialog.getSaveFileName(
                self, "Save GeoPackage Results", "", "GeoPackage (*.gpkg)"
            )
            extension = ".gpkg"
        else:
            path, _ = QFileDialog.getSaveFileName(
                self, "Save Shapefile Results", "", "ESRI Shapefile (*.shp)"
            )
            extension = ".shp"
        if path:
            if not path.lower().endswith(extension):
                path += extension
            self._output_path = path
            self.output_path_label.setText(path)
            self.memory_output.setChecked(False)

    @staticmethod
    def _normalise(value, ignore_case, trim_spaces):
        if value is None:
            result = ""
        else:
            result = str(value)
        if trim_spaces:
            result = result.strip()
        if ignore_case:
            result = result.casefold()
        return result

    @staticmethod
    def _line_parts(geometry):
        parts = []
        if geometry is None or geometry.isEmpty():
            return parts
        if QgsWkbTypes.geometryType(geometry.wkbType()) == QgsWkbTypes.LineGeometry:
            if geometry.isMultipart():
                for part in geometry.asMultiPolyline():
                    if len(part) >= 2:
                        parts.append(QgsGeometry.fromPolylineXY(part))
            else:
                line = geometry.asPolyline()
                if len(line) >= 2:
                    parts.append(QgsGeometry.fromPolylineXY(line))
            return parts
        for child in geometry.asGeometryCollection():
            parts.extend(RiverAttributeConsistencyDialog._line_parts(child))
        return parts

    def _write_layer(self, layer, path, layer_name, driver_name):
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = driver_name
        options.fileEncoding = "UTF-8"
        if driver_name == "GPKG":
            options.layerName = layer_name
            if os.path.exists(path):
                options.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer
        elif os.path.exists(path):
            options.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteFile
        result = QgsVectorFileWriter.writeAsVectorFormatV3(
            layer, path, QgsProject.instance().transformContext(), options
        )
        if result[0] != QgsVectorFileWriter.NoError:
            raise RuntimeError("Failed to save {}: {}".format(layer_name, result[1]))

    def run_check(self):
        line = self._get_layer(self.line_layer)
        poly = self._get_layer(self.poly_layer)
        if not line or not poly:
            QMessageBox.warning(self, "Incomplete Input", "Select both a river line layer and a river polygon layer.")
            return
        if line.id() == poly.id():
            QMessageBox.warning(self, "Invalid Input", "The river line and polygon layers must be different.")
            return
        if not all([self.line_name.currentData(), self.poly_name.currentData(),
                    self.line_type.currentData(), self.poly_type.currentData()]):
            QMessageBox.warning(self, "Attributes Not Selected", "Select all four attribute fields.")
            return
        if not self.memory_output.isChecked() and not self._output_path:
            QMessageBox.warning(self, "Output Not Selected", "Choose temporary memory layers or specify an output file.")
            return
        if not line.crs().isValid() or not poly.crs().isValid():
            QMessageBox.warning(self, "Invalid CRS", "Make sure both layers have a defined CRS.")
            return

        self.run_button.setEnabled(False)
        self.progress.setValue(0)
        try:
            self._execute(line, poly)
        except Exception as exc:
            QMessageBox.critical(self, "Check Failed", str(exc))
        finally:
            self.run_button.setEnabled(True)
            self.progress.setValue(0)

    @staticmethod
    def _search_rect_for_tolerance(point, tolerance_m, crs):
        """Return a source-CRS search rectangle around a point."""
        if crs.isGeographic():
            latitude = max(-89.9, min(89.9, point.y()))
            lat_radius = tolerance_m / 111320.0
            cos_lat = max(0.01, abs(math.cos(math.radians(latitude))))
            lon_radius = tolerance_m / (111320.0 * cos_lat)
            return QgsRectangle(
                point.x() - lon_radius, point.y() - lat_radius,
                point.x() + lon_radius, point.y() + lat_radius
            )

        factor = QgsUnitTypes.fromUnitToUnitFactor(
            crs.mapUnits(), QgsUnitTypes.DistanceMeters
        )
        if not factor or factor <= 0:
            factor = 1.0
        radius = tolerance_m / factor
        return QgsRectangle(
            point.x() - radius, point.y() - radius,
            point.x() + radius, point.y() + radius
        )

    @staticmethod
    def _tolerance_in_layer_units(point, crs, tolerance_m):
        """Convert a metre tolerance to the geometry distance units of the layer CRS."""
        if crs.isGeographic():
            latitude = max(-89.9, min(89.9, point.y()))
            lat_radius = tolerance_m / 111320.0
            cos_lat = max(0.01, abs(math.cos(math.radians(latitude))))
            lon_radius = tolerance_m / (111320.0 * cos_lat)
            # QgsGeometry.distance() in a geographic CRS returns degrees.
            # The larger radius is conservative for local endpoint filtering.
            return max(lat_radius, lon_radius)

        factor = QgsUnitTypes.fromUnitToUnitFactor(
            crs.mapUnits(), QgsUnitTypes.DistanceMeters
        )
        if not factor or factor <= 0:
            factor = 1.0
        return tolerance_m / factor

    @staticmethod
    def _is_boundary_to_junction_segment(
            part, polygon_geom, line_index, line_geometries,
            current_line_id, line_crs, distance_area, tolerance_m):
        """
        Detect one clipped part whose:
        - endpoint A lies on/near the current polygon boundary; and
        - endpoint B lies inside the polygon and touches another source
          line feature (a different FID).
        """
        vertices = part.asPolyline()
        if len(vertices) < 2:
            return False

        # Build the polygon boundary from its rings. QgsGeometry.boundary()
        # is not exposed in some QGIS/PyQGIS builds, so avoid that API.
        boundary_lines = []
        multi_polygon = polygon_geom.asMultiPolygon()
        if multi_polygon:
            for polygon_rings in multi_polygon:
                for ring in polygon_rings:
                    if len(ring) >= 2:
                        boundary_lines.append(ring)
        else:
            polygon_rings = polygon_geom.asPolygon()
            for ring in polygon_rings:
                if len(ring) >= 2:
                    boundary_lines.append(ring)

        if not boundary_lines:
            return False

        polygon_boundary = QgsGeometry.fromMultiPolylineXY(boundary_lines)
        if polygon_boundary.isEmpty():
            return False

        # Test both possible endpoint orientations.
        for boundary_vertex, junction_vertex in (
                (vertices[0], vertices[-1]),
                (vertices[-1], vertices[0])):
            boundary_point = QgsGeometry.fromPointXY(boundary_vertex)
            boundary_distance = boundary_point.distance(polygon_boundary)
            boundary_tolerance = RiverAttributeConsistencyDialog._tolerance_in_layer_units(
                boundary_vertex, line_crs, tolerance_m
            )
            if boundary_distance < 0 or boundary_distance > boundary_tolerance:
                continue

            junction_point = QgsGeometry.fromPointXY(junction_vertex)
            if not polygon_geom.contains(junction_point):
                continue

            search_rect = RiverAttributeConsistencyDialog._search_rect_for_tolerance(
                junction_vertex, tolerance_m, line_crs
            )
            for other_id in line_index.intersects(search_rect):
                if other_id == current_line_id:
                    continue

                other_geometry = line_geometries.get(other_id)
                if other_geometry is None or other_geometry.isEmpty():
                    continue

                junction_distance = junction_point.distance(other_geometry)
                junction_tolerance = RiverAttributeConsistencyDialog._tolerance_in_layer_units(
                    junction_vertex, line_crs, tolerance_m
                )
                if junction_distance >= 0 and junction_distance <= junction_tolerance:
                    return True

        return False

    def _execute(self, line, poly):
        # Work in the line layer CRS; transform polygon geometries if needed.
        transform = None
        if line.crs() != poly.crs():
            transform = QgsCoordinateTransform(poly.crs(), line.crs(), QgsProject.instance())

        poly_index = QgsSpatialIndex()
        poly_geometries = {}
        poly_features = {}
        total_poly = poly.featureCount()
        for i, feature in enumerate(poly.getFeatures()):
            geom = QgsGeometry(feature.geometry())
            if transform:
                geom.transform(transform)
            if geom.isEmpty():
                continue
            index_feature = QgsFeature(feature)
            index_feature.setGeometry(geom)
            poly_index.addFeature(index_feature)
            poly_geometries[feature.id()] = geom
            poly_features[feature.id()] = feature
            if total_poly:
                self.progress.setValue(int(15 * (i + 1) / total_poly))

        # Index original line features for the final-output filter.
        line_index = QgsSpatialIndex()
        line_geometries = {}
        for source_line in line.getFeatures():
            source_geometry = QgsGeometry(source_line.geometry())
            if source_geometry.isEmpty():
                continue
            indexed_feature = QgsFeature(source_line)
            indexed_feature.setGeometry(source_geometry)
            line_index.addFeature(indexed_feature)
            line_geometries[source_line.id()] = source_geometry

        fields = [
            QgsField("line_fid", QVariant.LongLong),
            QgsField("poly_fid", QVariant.LongLong),
            QgsField("line_name", QVariant.String),
            QgsField("poly_name", QVariant.String),
            QgsField("line_type", QVariant.String),
            QgsField("poly_type", QVariant.String),
            QgsField("overlap_m", QVariant.Double, "double", 20, 3),
            QgsField("name_ok", QVariant.String, len=5),
            QgsField("type_ok", QVariant.String, len=5),
            QgsField("status", QVariant.String, len=20),
            QgsField("error", QVariant.String, len=80),
        ]
        crs_authid = line.crs().authid()
        full_layer = QgsVectorLayer("MultiLineString?crs={}".format(crs_authid), "River_Line_Polygon_Check", "memory")
        error_layer = QgsVectorLayer("MultiLineString?crs={}".format(crs_authid), "River_Attribute_Errors", "memory")
        full_provider = full_layer.dataProvider()
        error_provider = error_layer.dataProvider()
        full_provider.addAttributes(fields)
        error_provider.addAttributes(fields)
        full_layer.updateFields()
        error_layer.updateFields()

        distance_area = QgsDistanceArea()
        distance_area.setSourceCrs(line.crs(), QgsProject.instance().transformContext())
        ellipsoid = QgsProject.instance().ellipsoid()
        if not ellipsoid or ellipsoid == "NONE":
            ellipsoid = line.crs().ellipsoidAcronym()
        if ellipsoid and ellipsoid != "NONE":
            distance_area.setEllipsoid(ellipsoid)

        line_total = line.featureCount()
        checked_pairs = 0
        error_pairs = 0
        no_polygon = 0
        filtered_segments = 0
        min_length = self.min_overlap.value()
        final_filter_tolerance_m = 0.2
        ignore_case = self.ignore_case.isChecked()
        trim_spaces = self.trim_spaces.isChecked()

        for line_num, line_feature in enumerate(line.getFeatures()):
            line_geom = line_feature.geometry()
            if line_geom is None or line_geom.isEmpty():
                continue
            candidate_ids = poly_index.intersects(line_geom.boundingBox())
            if not candidate_ids:
                no_polygon += 1
                continue

            ln = line_feature[self.line_name.currentData()]
            lt = line_feature[self.line_type.currentData()]
            line_name_norm = self._normalise(ln, ignore_case, trim_spaces)
            line_type_norm = self._normalise(lt, ignore_case, trim_spaces)
            matched_any = False

            for poly_id in candidate_ids:
                polygon_geom = poly_geometries.get(poly_id)
                polygon_feature = poly_features.get(poly_id)
                if polygon_geom is None or polygon_feature is None:
                    continue
                try:
                    if not line_geom.boundingBox().intersects(polygon_geom.boundingBox()):
                        continue
                    overlap = line_geom.intersection(polygon_geom)
                except Exception:
                    continue
                if overlap.isEmpty():
                    continue
                parts = self._line_parts(overlap)
                if not parts:
                    continue
                meaningful_parts = [
                    part for part in parts
                    if distance_area.measureLength(part) >= min_length
                ]
                if not meaningful_parts:
                    continue
                matched_any = True

                pn = polygon_feature[self.poly_name.currentData()]
                pt = polygon_feature[self.poly_type.currentData()]
                name_ok = line_name_norm == self._normalise(pn, ignore_case, trim_spaces)
                type_ok = line_type_norm == self._normalise(pt, ignore_case, trim_spaces)
                status = "OK" if name_ok and type_ok else "ERROR"
                error_text = []
                if not name_ok:
                    error_text.append("NAME_MISMATCH")
                if not type_ok:
                    error_text.append("WATER_TYPE_MISMATCH")

                # Final-output filter only. The original clipping and attribute
                # comparison above are intentionally unchanged.
                retained_parts = []
                for part in meaningful_parts:
                    if self._is_boundary_to_junction_segment(
                            part, polygon_geom, line_index, line_geometries,
                            line_feature.id(), line.crs(), distance_area,
                            final_filter_tolerance_m):
                        filtered_segments += 1
                    else:
                        retained_parts.append(part)
                meaningful_parts = retained_parts

                # If every clipped part for this line/polygon pair qualifies,
                # omit this pair from both output layers.
                if not meaningful_parts:
                    continue

                multi = QgsGeometry.fromMultiPolylineXY(
                    [part.asPolyline() for part in meaningful_parts if len(part.asPolyline()) >= 2]
                )
                attrs = [
                    int(line_feature.id()), int(poly_id),
                    "" if ln is None else str(ln), "" if pn is None else str(pn),
                    "" if lt is None else str(lt), "" if pt is None else str(pt),
                    float(sum(distance_area.measureLength(part) for part in meaningful_parts)),
                    "YES" if name_ok else "NO",
                    "YES" if type_ok else "NO",
                    status, ";".join(error_text)
                ]
                out_feature = QgsFeature(full_layer.fields())
                out_feature.setGeometry(multi)
                out_feature.setAttributes(attrs)
                full_provider.addFeature(out_feature)
                checked_pairs += 1

                if status == "ERROR":
                    err_feature = QgsFeature(error_layer.fields())
                    err_feature.setGeometry(multi)
                    err_feature.setAttributes(attrs)
                    error_provider.addFeature(err_feature)
                    error_pairs += 1

            if not matched_any:
                no_polygon += 1
            if line_total:
                self.progress.setValue(15 + int(80 * (line_num + 1) / line_total))

        full_layer.updateExtents()
        error_layer.updateExtents()

        if self.memory_output.isChecked():
            QgsProject.instance().addMapLayer(full_layer)
            QgsProject.instance().addMapLayer(error_layer)
        else:
            driver = self.output_format.currentData()
            if driver == "GPKG":
                self._write_layer(full_layer, self._output_path, "River_Line_Polygon_Check", driver)
                self._write_layer(error_layer, self._output_path, "River_Attribute_Errors", driver)
                saved_full = QgsVectorLayer(
                    self._output_path + "|layername=River_Line_Polygon_Check",
                    "River_Line_Polygon_Check", "ogr"
                )
                saved_errors = QgsVectorLayer(
                    self._output_path + "|layername=River_Attribute_Errors",
                    "River_Attribute_Errors", "ogr"
                )
            else:
                base, _ = os.path.splitext(self._output_path)
                full_path = base + "_River_Line_Polygon_Check.shp"
                errors_path = base + "_River_Attribute_Errors.shp"
                self._write_layer(full_layer, full_path, "River_Line_Polygon_Check", driver)
                self._write_layer(error_layer, errors_path, "River_Attribute_Errors", driver)
                saved_full = QgsVectorLayer(full_path, "River_Line_Polygon_Check", "ogr")
                saved_errors = QgsVectorLayer(errors_path, "River_Attribute_Errors", "ogr")
            if saved_full.isValid():
                QgsProject.instance().addMapLayer(saved_full)
            if saved_errors.isValid():
                QgsProject.instance().addMapLayer(saved_errors)

        self.progress.setValue(100)
        QMessageBox.information(
            self, "Check Completed",
            "Check completed.\n\n"
            "Line-polygon relationships checked: {}\n"
            "Relationships with mismatched attributes: {}\n"
            "Lines without qualifying overlap: {}\n\n"
            "Complete results layer: River_Line_Polygon_Check\n"
            "Errors layer: River_Attribute_Errors\n\n"
            "Note: one line may produce multiple records, one for each polygon with a meaningful overlap.".format(
                checked_pairs, error_pairs, no_polygon
            )
        )

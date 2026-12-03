# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 GeosciCorner-Project
import os
import re
import math
import traceback
import time
from qgis.PyQt.QtCore import Qt, QVariant
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
    QApplication, QTextEdit,
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QComboBox,
    QDoubleSpinBox, QCheckBox, QPushButton, QMessageBox, QFileDialog,
    QGroupBox, QProgressBar, QGridLayout, QSpinBox, QSizePolicy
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
        self.resize(640, 680)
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
        attr_layout = QVBoxLayout(attr_group)
        count_row = QHBoxLayout()
        count_row.addWidget(QLabel("Number of attribute pairs:"))
        self.attribute_pair_count = QSpinBox()
        self.attribute_pair_count.setRange(1, 4)
        self.attribute_pair_count.setValue(2)
        self.attribute_pair_count.setToolTip("Choose between 1 and 4 attribute pairs to compare.")
        count_row.addWidget(self.attribute_pair_count)
        count_row.addStretch()
        attr_layout.addLayout(count_row)
        self.attribute_grid = QGridLayout()
        self.attribute_grid.setHorizontalSpacing(10)
        self.attribute_grid.setColumnMinimumWidth(0, 125)
        self.attribute_grid.setColumnMinimumWidth(2, 24)
        self.attribute_grid.setColumnStretch(0, 0)
        self.attribute_grid.setColumnStretch(1, 1)
        self.attribute_grid.setColumnStretch(2, 0)
        self.attribute_grid.setColumnStretch(3, 1)
        self.attribute_grid.addWidget(QLabel("Attribute"), 0, 0)
        self.attribute_grid.addWidget(QLabel("Line feature"), 0, 1)
        self.attribute_grid.addWidget(QLabel(""), 0, 2)
        self.attribute_grid.addWidget(QLabel("Polygon feature"), 0, 3)
        self.attribute_rows = []
        for row_index in range(4):
            attribute_label = QLabel("Attribute {}".format(row_index + 1))
            line_combo = QComboBox()
            poly_combo = QComboBox()
            line_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            poly_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            self.attribute_grid.addWidget(attribute_label, row_index + 1, 0)
            self.attribute_grid.addWidget(line_combo, row_index + 1, 1)
            self.attribute_grid.addWidget(QLabel("–"), row_index + 1, 2, alignment=Qt.AlignCenter)
            self.attribute_grid.addWidget(poly_combo, row_index + 1, 3)
            self.attribute_rows.append((line_combo, poly_combo))
        attr_layout.addLayout(self.attribute_grid)
        self.attribute_pair_count.valueChanged.connect(self._update_attribute_rows)
        self._update_attribute_rows()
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

        self.stage_label = QLabel("Ready")
        self.stage_label.setWordWrap(False)
        self.stage_label.setMinimumHeight(22)
        self.stage_label.setMaximumHeight(22)
        layout.addWidget(self.stage_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        self.diagnostic_log = QTextEdit()
        self.diagnostic_log.setReadOnly(True)
        self.diagnostic_log.setPlaceholderText("Processing activity will appear here.")
        self.diagnostic_log.setMaximumHeight(125)
        layout.addWidget(self.diagnostic_log)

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
        self._diagnostic_context = "Preparing check"
        self._run_started = None
        self._last_ui_update = 0.0
        self._last_log_line = None
        self._last_log_time = 0.0
        self._last_logged_stage = None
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

    def _populate_mapping_fields(self, combo, layer):
        previous = combo.currentData()
        self._populate_fields(combo, layer)
        if previous:
            index = combo.findData(previous)
            if index >= 0:
                combo.setCurrentIndex(index)

    def _line_layer_changed(self):
        layer = self._get_layer(self.line_layer)
        for line_combo, _ in self.attribute_rows:
            self._populate_mapping_fields(line_combo, layer)

    def _poly_layer_changed(self):
        layer = self._get_layer(self.poly_layer)
        for _, poly_combo in self.attribute_rows:
            self._populate_mapping_fields(poly_combo, layer)

    def _update_attribute_rows(self, count=None):
        count = self.attribute_pair_count.value() if count is None else int(count)
        for index, (line_combo, poly_combo) in enumerate(self.attribute_rows):
            visible = index < count
            for widget in (self.attribute_grid.itemAtPosition(index + 1, 0).widget(),
                           line_combo, self.attribute_grid.itemAtPosition(index + 1, 2).widget(),
                           poly_combo):
                widget.setVisible(visible)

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
    def _geometry_vertex_count(geometry):
        """Return the native coordinate count when supported by this QGIS build."""
        if geometry is None or geometry.isEmpty():
            return 0
        abstract_geometry = geometry.constGet()
        counter = getattr(abstract_geometry, "nCoordinates", None)
        if callable(counter):
            try:
                return int(counter())
            except (TypeError, ValueError):
                return None
        return None

    @staticmethod
    def _line_parts(geometry, diagnostic_callback=None):
        """Extract line components without expanding non-collection geometries.

        QgsGeometry.asGeometryCollection() must only be called for an actual
        GeometryCollection. On some QGIS/GEOS combinations, calling it on a
        PointZ (or another simple geometry) can return that geometry as its
        sole child. Repeating that operation creates an endless one-child
        traversal. MultiLineString is handled directly through asMultiPolyline.
        """
        parts = []

        def report(component_no, pending_count, operation, result=None):
            if diagnostic_callback is not None:
                diagnostic_callback(component_no, pending_count, operation, result)

        if geometry is None:
            report(0, 0, "input geometry is None", "no components")
            return parts

        report(0, 1, "checking input geometry", "isEmpty")
        if geometry.isEmpty():
            report(0, 0, "input geometry is empty")
            return parts

        # Keep the nesting depth with each item for useful diagnostics and a
        # defensive guard against malformed pathological collections.
        pending = [(QgsGeometry(geometry), 0)]
        component_no = 0
        max_collection_depth = 256
        while pending:
            current, depth = pending.pop()
            component_no += 1
            report(component_no, len(pending), "component dequeued", "depth={}".format(depth))

            if current is None or current.isEmpty():
                report(component_no, len(pending), "empty or null component skipped")
                continue

            wkb_type = current.wkbType()
            flat_type = QgsWkbTypes.flatType(wkb_type)
            geometry_type = QgsWkbTypes.geometryType(wkb_type)
            report(
                component_no, len(pending), "component type inspected",
                "wkbType={}; flatType={}; geometryType={}".format(
                    wkb_type, flat_type, geometry_type
                )
            )

            if geometry_type == QgsWkbTypes.LineGeometry:
                if current.isMultipart():
                    line_parts = current.asMultiPolyline()
                else:
                    line = current.asPolyline()
                    line_parts = [line] if line else []

                for part_no, line_part in enumerate(line_parts, 1):
                    if len(line_part) >= 2:
                        parts.append(QgsGeometry.fromPolylineXY(line_part))
                report(
                    component_no, len(pending), "line component extracted",
                    "parts_added={}; total_line_parts={}".format(
                        len([p for p in line_parts if len(p) >= 2]), len(parts)
                    )
                )
                continue

            # Crucial guard: do not call asGeometryCollection() for Point,
            # Polygon, MultiPoint, MultiPolygon, or other non-collection types.
            if flat_type != QgsWkbTypes.GeometryCollection:
                report(
                    component_no, len(pending), "non-line, non-collection component skipped",
                    "flatType={}".format(flat_type)
                )
                continue

            if depth >= max_collection_depth:
                report(
                    component_no, len(pending), "collection depth limit reached",
                    "maximum_depth={}; nested collection skipped".format(max_collection_depth)
                )
                continue

            children = current.asGeometryCollection()
            report(
                component_no, len(pending), "GeometryCollection expanded",
                "children={}; depth={}".format(len(children), depth)
            )
            if children:
                pending.extend((child, depth + 1) for child in reversed(children))

        report(
            component_no, len(pending), "line component extraction finished",
            "visited_components={}; line_parts={}".format(component_no, len(parts))
        )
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

    def _elapsed_text(self):
        if self._run_started is None:
            return "00:00"
        seconds = max(0, int(time.time() - self._run_started))
        return "{:02d}:{:02d}".format(seconds // 60, seconds % 60)

    def _diagnostic_update(self, stage, progress=None, detail=None, log=False,
                           force=False):
        """Update the live status panel while keeping the QGIS UI responsive."""
        now = time.time()
        if not force and now - self._last_ui_update < 0.35:
            return
        self._last_ui_update = now
        self._diagnostic_context = detail or stage

        # Keep the status area above the progress bar to one stable line.
        # Show only the current feature position; verbose details remain in
        # the diagnostic history below the progress bar.
        status = None
        if detail:
            match = re.search(
                r"Indexed\s+(\d+)\s*/\s*(\d+)\s+polygons",
                str(detail), re.IGNORECASE
            )
            if match:
                status = "Polygon features: {:,} / {:,}".format(
                    int(match.group(1)), int(match.group(2))
                )
            else:
                match = re.search(
                    r"Indexed\s+(\d+)\s*/\s*(\d+)\s+lines",
                    str(detail), re.IGNORECASE
                )
                if match:
                    status = "Line features: {:,} / {:,}".format(
                        int(match.group(1)), int(match.group(2))
                    )
                else:
                    match = re.search(
                        r"Processed lines:\s*(\d+)\s*/\s*(\d+)",
                        str(detail), re.IGNORECASE
                    )
                    if match:
                        status = "Line features: {:,} / {:,}".format(
                            int(match.group(1)), int(match.group(2))
                        )

        if status is None:
            if stage == "Completed":
                status = "Completed"
            elif stage == "Failed":
                status = "Failed"
            elif stage == "Cancelled":
                status = "Cancelled"
            elif stage.startswith("Stage 4/4"):
                status = "Preparing results"
            elif stage == "Starting check":
                status = "Preparing check"
            elif not stage.startswith("Stage 3/4"):
                status = stage
            else:
                # Keep the last feature counter while a single pair is being
                # intersected or its geometry components are being extracted.
                status = self.stage_label.text()

        self.stage_label.setText(status)
        if progress is not None:
            self.progress.setValue(max(0, min(100, int(progress))))
        if log:
            # Keep the history concise: record stage transitions and a 30-second
            # heartbeat instead of every candidate/intersection operation.
            stage_changed = stage != self._last_logged_stage
            heartbeat_due = now - self._last_log_time >= 30.0
            terminal_stage = stage in ("Completed", "Failed", "Cancelled")
            if stage_changed or heartbeat_due or terminal_stage:
                line = "[{}] {}".format(self._elapsed_text(), stage)
                if detail:
                    summary = " ".join(str(detail).split())
                    if len(summary) > 180:
                        summary = summary[:177] + "..."
                    line += " — " + summary
                if line != self._last_log_line:
                    self.diagnostic_log.append(line)
                    self._last_log_line = line
                self._last_log_time = now
                self._last_logged_stage = stage
                # Keep the visible history compact on long-running datasets.
                document = self.diagnostic_log.document()
                while document.blockCount() > 30:
                    cursor = self.diagnostic_log.textCursor()
                    cursor.movePosition(cursor.Start)
                    cursor.select(cursor.LineUnderCursor)
                    cursor.removeSelectedText()
                    cursor.deleteChar()
        QApplication.processEvents()

    def run_check(self):
        line = self._get_layer(self.line_layer)
        poly = self._get_layer(self.poly_layer)
        if not line or not poly:
            QMessageBox.warning(self, "Incomplete Input", "Select both a river line layer and a river polygon layer.")
            return
        if line.id() == poly.id():
            QMessageBox.warning(self, "Invalid Input", "The river line and polygon layers must be different.")
            return
        active_mappings = self.attribute_rows[:self.attribute_pair_count.value()]
        if not active_mappings or any(not line_combo.currentData() or not poly_combo.currentData()
                                      for line_combo, poly_combo in active_mappings):
            QMessageBox.warning(
                self, "Attributes Not Selected",
                "Select a line field and a polygon field for every active attribute pair."
            )
            return
        if not self.memory_output.isChecked() and not self._output_path:
            QMessageBox.warning(self, "Output Not Selected", "Choose temporary memory layers or specify an output file.")
            return
        if not line.crs().isValid() or not poly.crs().isValid():
            QMessageBox.warning(self, "Invalid CRS", "Make sure both layers have a defined CRS.")
            return

        self.run_button.setEnabled(False)
        self.close_button.setEnabled(False)
        self.progress.setValue(0)
        self.diagnostic_log.clear()
        self._run_started = time.time()
        self._last_ui_update = 0.0
        self._last_log_line = None
        self._diagnostic_update(
            "Starting check", 0,
            "Lines: {} | Polygons: {}".format(line.featureCount(), poly.featureCount()),
            log=True, force=True
        )
        try:
            self._execute(line, poly, active_mappings)
        except Exception as exc:
            details = (
                "Processing stage / feature context:\n{}\n\n"
                "Exception: {}\n\n"
                "Python traceback:\n{}"
            ).format(
                self._diagnostic_context,
                str(exc),
                traceback.format_exc(limit=12)
            )
            message = QMessageBox(self)
            message.setIcon(QMessageBox.Critical)
            message.setWindowTitle("Check Failed")
            message.setText(
                "The check could not be completed. See diagnostic details "
                "for the processing stage and feature IDs."
            )
            message.setDetailedText(details)
            message.exec_()
        finally:
            self.run_button.setEnabled(True)
            self.close_button.setEnabled(True)
            self._run_started = None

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

    def _execute(self, line, poly, active_mappings):
        # Work in the line layer CRS; transform polygon geometries if needed.
        transform = None
        if line.crs() != poly.crs():
            transform = QgsCoordinateTransform(poly.crs(), line.crs(), QgsProject.instance())

        poly_index = QgsSpatialIndex()
        poly_geometries = {}
        poly_features = {}
        total_poly = poly.featureCount()
        self._diagnostic_update(
            "Stage 1/4: Building polygon spatial index", 0,
            "0 / {} polygon features".format(total_poly), log=True, force=True
        )
        last_update = time.time()
        for i, feature in enumerate(poly.getFeatures()):
            self._diagnostic_context = (
                "Indexing polygon layer '{}'; feature ID {}".format(
                    poly.name(), feature.id()
                )
            )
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
            if total_poly and (i % 100 == 0 or i + 1 == total_poly
                               or time.time() - last_update >= 0.35):
                self._diagnostic_update(
                    "Stage 1/4: Building polygon spatial index",
                    15.0 * (i + 1) / total_poly,
                    "Indexed {} / {} polygons | Current FID: {}".format(
                        i + 1, total_poly, feature.id()
                    )
                )
                last_update = time.time()

        # Index original line features for the final-output filter.
        line_index = QgsSpatialIndex()
        line_geometries = {}
        total_lines_for_index = line.featureCount()
        self._diagnostic_update(
            "Stage 2/4: Building line spatial index", 15,
            "0 / {} line features".format(total_lines_for_index),
            log=True, force=True
        )
        last_update = time.time()
        for line_index_num, source_line in enumerate(line.getFeatures()):
            self._diagnostic_context = (
                "Indexing line layer '{}'; feature ID {}".format(
                    line.name(), source_line.id()
                )
            )
            source_geometry = QgsGeometry(source_line.geometry())
            if source_geometry.isEmpty():
                continue
            indexed_feature = QgsFeature(source_line)
            indexed_feature.setGeometry(source_geometry)
            line_index.addFeature(indexed_feature)
            line_geometries[source_line.id()] = source_geometry
            if total_lines_for_index and (
                    line_index_num % 100 == 0
                    or line_index_num + 1 == total_lines_for_index
                    or time.time() - last_update >= 0.35):
                self._diagnostic_update(
                    "Stage 2/4: Building line spatial index",
                    15.0 + 15.0 * (line_index_num + 1) / total_lines_for_index,
                    "Indexed {} / {} lines | Current FID: {}".format(
                        line_index_num + 1, total_lines_for_index, source_line.id()
                    )
                )
                last_update = time.time()

        fields = [
            QgsField("line_fid", QVariant.LongLong),
            QgsField("poly_fid", QVariant.LongLong),
            QgsField("overlap_m", QVariant.Double, "double", 20, 3),
        ]
        for mapping_index in range(len(active_mappings)):
            fields.extend([
                QgsField("line_a{}".format(mapping_index + 1), QVariant.String),
                QgsField("poly_a{}".format(mapping_index + 1), QVariant.String),
                QgsField("a{}_ok".format(mapping_index + 1), QVariant.String, len=5),
            ])
        fields.extend([
            QgsField("status", QVariant.String, len=20),
            QgsField("error", QVariant.String, len=160),
        ])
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
        pairs_started = 0
        intersections_completed = 0
        touch_only_skipped = 0
        min_length = self.min_overlap.value()
        final_filter_tolerance_m = 0.2
        ignore_case = self.ignore_case.isChecked()
        trim_spaces = self.trim_spaces.isChecked()

        self._diagnostic_update(
            "Stage 3/4: Checking line-polygon intersections", 30,
            "Starting line-by-line comparison", log=True, force=True
        )
        last_update = time.time()
        for line_num, line_feature in enumerate(line.getFeatures()):
            self._diagnostic_context = (
                "Processing line layer '{}'; feature ID {}".format(
                    line.name(), line_feature.id()
                )
            )
            line_geom = line_feature.geometry()
            if line_geom is None or line_geom.isEmpty():
                continue
            candidate_ids = poly_index.intersects(line_geom.boundingBox())
            if not candidate_ids:
                no_polygon += 1
                if line_total and (
                        line_num % 20 == 0 or time.time() - last_update >= 0.5):
                    self._diagnostic_update(
                        "Stage 3/4: Checking line-polygon intersections",
                        30.0 + 60.0 * (line_num + 1) / line_total,
                        "Processed lines: {}/{} | Current FID: {} | "
                        "Candidate polygons: 0 | Pairs checked: {}".format(
                            line_num + 1, line_total, line_feature.id(), checked_pairs
                        )
                    )
                    last_update = time.time()
                continue

            line_values = [line_feature[line_combo.currentData()]
                           for line_combo, _ in active_mappings]
            line_values_norm = [self._normalise(value, ignore_case, trim_spaces)
                                for value in line_values]
            matched_any = False

            for candidate_num, poly_id in enumerate(candidate_ids):
                self._diagnostic_context = (
                    "Intersecting line layer '{}' feature ID {} with "
                    "polygon layer '{}' feature ID {}".format(
                        line.name(), line_feature.id(), poly.name(), poly_id
                    )
                )
                polygon_geom = poly_geometries.get(poly_id)
                polygon_feature = poly_features.get(poly_id)
                if polygon_geom is None or polygon_feature is None:
                    continue
                if not line_geom.boundingBox().intersects(polygon_geom.boundingBox()):
                    continue

                # Bounding-box candidates may only touch the polygon boundary.
                # A touch-only relation has no shared line length, so skip it
                # before invoking the more expensive GEOS intersection overlay.
                pairs_started += 1
                line_vertex_count = self._geometry_vertex_count(line_geom)
                polygon_vertex_count = self._geometry_vertex_count(polygon_geom)
                self._diagnostic_update(
                    "Stage 3/4: Checking line-polygon intersections",
                    30.0 + 60.0 * (line_num + 1) / max(1, line_total),
                    "Lines visited: {}/{} | Current line FID: {} | "
                    "Candidate polygon FID: {} | Candidate: {}/{} | "
                    "Vertices line/polygon: {}/{} | "
                    "Operation: testing touch-only relation | "
                    "Pairs started: {} | Intersections completed: {} | "
                    "Touch-only skipped: {} | Valid output pairs: {}".format(
                        line_num + 1, line_total, line_feature.id(), poly_id,
                        candidate_num + 1, len(candidate_ids),
                        line_vertex_count, polygon_vertex_count, pairs_started,
                        intersections_completed, touch_only_skipped, checked_pairs
                    ),
                    log=True, force=True
                )

                # For a line and polygon, touches=True means their interiors
                # do not intersect. The shared result is boundary-only (usually
                # a Point/MultiPoint), not a meaningful line overlap.
                if polygon_geom.touches(line_geom):
                    touch_only_skipped += 1
                    self._diagnostic_update(
                        "Stage 3/4: Checking line-polygon intersections",
                        30.0 + 60.0 * (line_num + 1) / max(1, line_total),
                        "Lines visited: {}/{} | Current line FID: {} | "
                        "Polygon FID: {} | Touch-only pair skipped | "
                        "Pairs started: {} | Intersections completed: {} | "
                        "Touch-only skipped: {} | Valid output pairs: {}".format(
                            line_num + 1, line_total, line_feature.id(), poly_id,
                            pairs_started, intersections_completed,
                            touch_only_skipped, checked_pairs
                        ),
                        log=True, force=True
                    )
                    continue

                self._diagnostic_update(
                    "Stage 3/4: Checking line-polygon intersections",
                    30.0 + 60.0 * (line_num + 1) / max(1, line_total),
                    "Lines visited: {}/{} | Current line FID: {} | "
                    "Polygon FID: {} | Operation: running intersection overlay | "
                    "Pairs started: {} | Intersections completed: {} | "
                    "Touch-only skipped: {} | Valid output pairs: {}".format(
                        line_num + 1, line_total, line_feature.id(), poly_id,
                        pairs_started, intersections_completed,
                        touch_only_skipped, checked_pairs
                    ),
                    log=True, force=True
                )
                operation_started = time.time()
                overlap = line_geom.intersection(polygon_geom)
                intersection_seconds = time.time() - operation_started
                intersections_completed += 1
                overlap_type = QgsWkbTypes.displayString(overlap.wkbType())
                self._diagnostic_update(
                    "Stage 3/4: Checking line-polygon intersections",
                    30.0 + 60.0 * (line_num + 1) / max(1, line_total),
                    "Line FID: {} | Polygon FID: {} | Intersection completed "
                    "in {:.3f}s | Result: {} | Empty: {} | "
                    "Intersections completed: {}".format(
                        line_feature.id(), poly_id, intersection_seconds,
                        overlap_type, overlap.isEmpty(), intersections_completed
                    ),
                    log=True, force=True
                )
                if overlap.isEmpty():
                    continue

                operation_started = time.time()
                self._diagnostic_update(
                    "Stage 3/4: Checking line-polygon intersections", None,
                    "Line FID: {} | Polygon FID: {} | Operation: extracting "
                    "line components | Intersection type: {}".format(
                        line_feature.id(), poly_id, overlap_type
                    ), force=True
                )
                def _component_trace(component_no, pending_count, operation, result=None):
                    # Show only occasional extraction milestones. The detailed
                    # per-component trace remains available internally, but does
                    # not flood the live status area or the diagnostic history.
                    if component_no == 1 or component_no % 5000 == 0 or operation == "line component extraction finished":
                        detail = (
                            "Line FID: {} | Polygon FID: {} | Components visited: {} | "
                            "Pending: {} | {}"
                        ).format(
                            line_feature.id(), poly_id, component_no,
                            pending_count, operation
                        )
                        self._diagnostic_update(
                            "Stage 3/4: Checking line-polygon intersections",
                            None, detail, log=False, force=False
                        )

                parts = self._line_parts(overlap, _component_trace)
                extract_seconds = time.time() - operation_started
                self._diagnostic_update(
                    "Stage 3/4: Checking line-polygon intersections", None,
                    "Line FID: {} | Polygon FID: {} | Extracted line parts: {} "
                    "in {:.3f}s".format(
                        line_feature.id(), poly_id, len(parts), extract_seconds
                    ), log=True, force=True
                )
                if not parts:
                    continue

                operation_started = time.time()
                self._diagnostic_update(
                    "Stage 3/4: Checking line-polygon intersections", None,
                    "Line FID: {} | Polygon FID: {} | Operation: measuring "
                    "overlap lengths | Parts: {}".format(
                        line_feature.id(), poly_id, len(parts)
                    ), force=True
                )
                measured_parts = []
                for part_index, part in enumerate(parts, 1):
                    part_started = time.time()
                    part_length = distance_area.measureLength(part)
                    part_seconds = time.time() - part_started
                    if part_length >= min_length:
                        measured_parts.append((part, part_length))
                    if part_seconds >= 1.0:
                        self._diagnostic_update(
                            "Stage 3/4: Checking line-polygon intersections", None,
                            "Line FID: {} | Polygon FID: {} | Measuring part "
                            "{}/{} took {:.3f}s | Length: {:.3f}m".format(
                                line_feature.id(), poly_id, part_index, len(parts),
                                part_seconds, part_length
                            ), log=True, force=True
                        )
                measure_seconds = time.time() - operation_started
                meaningful_parts = [item[0] for item in measured_parts]
                self._diagnostic_update(
                    "Stage 3/4: Checking line-polygon intersections", None,
                    "Line FID: {} | Polygon FID: {} | Length measurement "
                    "completed in {:.3f}s | Parts: {} | Meaningful: {} | "
                    "Minimum: {:.3f}m".format(
                        line_feature.id(), poly_id, measure_seconds, len(parts),
                        len(meaningful_parts), min_length
                    ), log=True, force=True
                )
                if not meaningful_parts:
                    continue
                matched_any = True

                polygon_values = [polygon_feature[poly_combo.currentData()]
                                  for _, poly_combo in active_mappings]
                pair_results = [
                    line_values_norm[index] == self._normalise(value, ignore_case, trim_spaces)
                    for index, value in enumerate(polygon_values)
                ]
                status = "OK" if all(pair_results) else "ERROR"
                error_text = ["ATTRIBUTE_{}_MISMATCH".format(index + 1)
                              for index, is_match in enumerate(pair_results) if not is_match]

                # Final-output filter only. The original clipping and attribute
                # comparison above are intentionally unchanged.
                retained_parts = []
                endpoint_filter_started = time.time()
                self._diagnostic_update(
                    "Stage 3/4: Checking line-polygon intersections", None,
                    "Line FID: {} | Polygon FID: {} | Operation: endpoint "
                    "filter | Meaningful parts: {}".format(
                        line_feature.id(), poly_id, len(meaningful_parts)
                    ), force=True
                )
                for part_index, part in enumerate(meaningful_parts, 1):
                    self._diagnostic_context = (
                        "Applying final endpoint filter; line feature ID {}, "
                        "polygon feature ID {}, part {}".format(
                            line_feature.id(), poly_id, part_index
                        )
                    )
                    part_started = time.time()
                    should_filter = self._is_boundary_to_junction_segment(
                        part, polygon_geom, line_index, line_geometries,
                        line_feature.id(), line.crs(), distance_area,
                        final_filter_tolerance_m
                    )
                    filter_seconds = time.time() - part_started
                    if should_filter:
                        filtered_segments += 1
                    else:
                        retained_parts.append(part)
                    if filter_seconds >= 1.0:
                        self._diagnostic_update(
                            "Stage 3/4: Checking line-polygon intersections", None,
                            "Line FID: {} | Polygon FID: {} | Endpoint filter "
                            "part {}/{} took {:.3f}s | Filtered: {}".format(
                                line_feature.id(), poly_id, part_index,
                                len(meaningful_parts), filter_seconds, should_filter
                            ), log=True, force=True
                        )
                endpoint_filter_seconds = time.time() - endpoint_filter_started
                self._diagnostic_update(
                    "Stage 3/4: Checking line-polygon intersections", None,
                    "Line FID: {} | Polygon FID: {} | Endpoint filter "
                    "completed in {:.3f}s | Retained: {} | Filtered total: {}".format(
                        line_feature.id(), poly_id, endpoint_filter_seconds,
                        len(retained_parts), filtered_segments
                    ), log=True, force=True
                )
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
                    float(sum(distance_area.measureLength(part) for part in meaningful_parts)),
                ]
                for line_value, polygon_value, is_match in zip(line_values, polygon_values, pair_results):
                    attrs.extend([
                        "" if line_value is None else str(line_value),
                        "" if polygon_value is None else str(polygon_value),
                        "YES" if is_match else "NO",
                    ])
                attrs.extend([status, ";".join(error_text)])
                out_feature = QgsFeature(full_layer.fields())
                out_feature.setGeometry(multi)
                out_feature.setAttributes(attrs)
                write_started = time.time()
                self._diagnostic_update(
                    "Stage 3/4: Checking line-polygon intersections", None,
                    "Line FID: {} | Polygon FID: {} | Operation: writing "
                    "relationship output".format(line_feature.id(), poly_id),
                    force=True
                )
                full_provider.addFeature(out_feature)
                checked_pairs += 1

                if status == "ERROR":
                    err_feature = QgsFeature(error_layer.fields())
                    err_feature.setGeometry(multi)
                    err_feature.setAttributes(attrs)
                    error_provider.addFeature(err_feature)
                    error_pairs += 1
                write_seconds = time.time() - write_started
                self._diagnostic_update(
                    "Stage 3/4: Checking line-polygon intersections", None,
                    "Line FID: {} | Polygon FID: {} | Output write completed "
                    "in {:.3f}s | Status: {} | Valid output pairs: {}".format(
                        line_feature.id(), poly_id, write_seconds, status, checked_pairs
                    ), log=True, force=True
                )

                if candidate_num % 100 == 0 or time.time() - last_update >= 0.5:
                    self._diagnostic_update(
                        "Stage 3/4: Checking line-polygon intersections",
                        30.0 + 60.0 * (line_num + 1) / max(1, line_total),
                        "Line {}/{} | Line FID: {} | Candidate polygons: {} | "
                        "Candidate {}/{} | Pairs started: {} | "
                        "Intersections completed: {} | Touch-only skipped: {} | "
                        "Valid output pairs: {}".format(
                            line_num + 1, line_total, line_feature.id(),
                            len(candidate_ids), candidate_num + 1,
                            len(candidate_ids), pairs_started,
                            intersections_completed, touch_only_skipped, checked_pairs
                        )
                    )
                    last_update = time.time()

            if not matched_any:
                no_polygon += 1
            if line_total and (
                    line_num % 20 == 0 or line_num + 1 == line_total
                    or time.time() - last_update >= 0.5):
                self._diagnostic_update(
                    "Stage 3/4: Checking line-polygon intersections",
                    30.0 + 60.0 * (line_num + 1) / line_total,
                    "Processed lines: {}/{} | Current FID: {} | "
                    "Candidate polygons: {} | Pairs started: {} | "
                    "Intersections completed: {} | Touch-only skipped: {} | "
                    "Valid output pairs: {}".format(
                        line_num + 1, line_total, line_feature.id(),
                        len(candidate_ids) if line_geom and not line_geom.isEmpty() else 0,
                        pairs_started, intersections_completed, touch_only_skipped,
                        checked_pairs
                    )
                )
                last_update = time.time()

        self._diagnostic_update(
            "Stage 4/4: Preparing and saving results", 90,
            "Relationships: {} | Errors: {}".format(checked_pairs, error_pairs),
            log=True, force=True
        )
        full_layer.updateExtents()
        error_layer.updateExtents()

        if self.memory_output.isChecked():
            self._diagnostic_update(
                "Stage 4/4: Adding result layers to QGIS", 96,
                "Adding temporary result layers", log=True, force=True
            )
            QgsProject.instance().addMapLayer(full_layer)
            QgsProject.instance().addMapLayer(error_layer)
        else:
            driver = self.output_format.currentData()
            self._diagnostic_update(
                "Stage 4/4: Writing output files", 92,
                "Format: {}".format(driver), log=True, force=True
            )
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

        self._diagnostic_update(
            "Completed", 100,
            "Lines without qualifying overlap: {} | Filtered segments: {}".format(
                no_polygon, filtered_segments
            ),
            log=True, force=True
        )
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

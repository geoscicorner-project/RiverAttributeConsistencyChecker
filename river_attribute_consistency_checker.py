# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 GeosciCorner-Project
import os
from qgis.PyQt.QtCore import QCoreApplication
from qgis.PyQt.QtWidgets import QAction
from qgis.PyQt.QtGui import QIcon
from qgis.core import QgsProject
from .river_attribute_consistency_dialog import RiverAttributeConsistencyDialog


class RiverAttributeConsistencyChecker:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dialog = None

    def tr(self, message):
        return QCoreApplication.translate("RiverAttributeConsistencyChecker", message)

    def initGui(self):
        icon_path = os.path.join(os.path.dirname(__file__), "icon.png")
        plugin_icon = QIcon(icon_path)
        self.action = QAction(plugin_icon, self.tr("River Attribute Consistency Checker"), self.iface.mainWindow())
        self.action.setToolTip(self.tr("River Attribute Consistency Checker"))
        self.action.setWhatsThis(self.tr("Check consistency between river line and water polygon attributes."))
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu(self.tr("&River Attribute Consistency Checker"), self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        if self.action:
            self.iface.removePluginMenu(self.tr("&River Attribute Consistency Checker"), self.action)
            self.iface.removeToolBarIcon(self.action)

    def run(self):
        if self.dialog is None:
            self.dialog = RiverAttributeConsistencyDialog(self.iface)
        self.dialog.refresh_layers()
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

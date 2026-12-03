# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 GeosciCorner-Project
def classFactory(iface):
    from .river_attribute_consistency_checker import RiverAttributeConsistencyChecker
    return RiverAttributeConsistencyChecker(iface)

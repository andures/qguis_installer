import sys
from unittest.mock import MagicMock

# Stub QGIS modules so tests run without a QGIS installation
for _mod in ["qgis", "qgis.core", "qgis.gui", "qgis.utils"]:
    sys.modules[_mod] = MagicMock()

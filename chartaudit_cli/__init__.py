"""ChartAudit CLI: a thin command-line adapter over the current ``backend/``.

This package exposes the current backend's figure-reading and source-table
verification capabilities as a CLI, an MCP (Model Context Protocol) server and
an agent Skill. It deliberately reuses ``backend/`` (readers, comparison and
aggregation helpers) and does **not** use the legacy ``chartaudit/`` engine.
"""

__version__ = "1.0.0"
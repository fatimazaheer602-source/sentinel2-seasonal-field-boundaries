"""fieldseg: label-free agricultural field delineation from Sentinel-2 monthly composites.

Phase 0 data layer: manifest (which chips may be used), download (fetch and verify),
io (load chips and masks with integrity guards).
"""

__all__ = ["manifest", "download", "io"]

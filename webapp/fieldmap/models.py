"""The database holds the index and the numbers; files hold geometry and pixels (build-spec-full 14.5)."""
from django.db import models


class ExportRun(models.Model):
    run_id = models.SlugField(max_length=80, unique=True)
    split = models.CharField(max_length=16)
    banner = models.TextField()
    frozen_sha256 = models.CharField(max_length=64)
    code_sha256 = models.CharField(max_length=64)
    manifest_sha256 = models.CharField(max_length=64)
    created_utc = models.CharField(max_length=32)  # as written by the export, e.g. 2026-12-01T00:00:00Z
    caption = models.TextField(blank=True, default="")  # fixed run caption (Punjab, design 9.9); empty for other runs

    def __str__(self):
        return self.run_id


class Chip(models.Model):
    run = models.ForeignKey(ExportRun, on_delete=models.CASCADE, related_name="chips")
    file_id = models.CharField(max_length=16)
    country = models.CharField(max_length=3)
    labelled = models.BooleanField()
    scored = models.BooleanField()
    note = models.TextField(blank=True, default="")
    west = models.FloatField()
    south = models.FloatField()
    east = models.FloatField()
    north = models.FloatField()
    footprint = models.TextField()  # GeoJSON Polygon

    class Meta:
        constraints = [models.UniqueConstraint(fields=["run", "file_id"], name="uniq_chip_per_run")]

    def __str__(self):
        return f"{self.run.run_id}/{self.file_id}"


class Layer(models.Model):
    KINDS = [("pred", "pred"), ("ref", "ref"), ("ndvi", "ndvi"), ("truecolour", "truecolour")]
    chip = models.ForeignKey(Chip, on_delete=models.CASCADE, related_name="layers")
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=12, choices=KINDS)
    arm = models.CharField(max_length=32, null=True, blank=True)
    month = models.CharField(max_length=10, null=True, blank=True)  # ISO date of the composite, e.g. 2019-03-01
    relpath = models.CharField(max_length=300)  # relative to settings.DEMO_DATA_DIR
    sha256 = models.CharField(max_length=64)
    n_features = models.IntegerField(null=True, blank=True)
    bounds = models.TextField(blank=True, default="")  # JSON [west, south, east, north], rasters only

    class Meta:
        constraints = [models.UniqueConstraint(fields=["chip", "name"], name="uniq_layer_per_chip")]


class ChipScore(models.Model):
    chip = models.ForeignKey(Chip, on_delete=models.CASCADE, related_name="scores")
    arm = models.CharField(max_length=32)
    F1_masked = models.FloatField(null=True)
    F1_unmasked = models.FloatField(null=True)
    P_masked = models.FloatField(null=True)
    R = models.FloatField(null=True)
    OS = models.FloatField(null=True)
    US = models.FloatField(null=True)
    BF_2 = models.FloatField(null=True)
    TP = models.IntegerField()
    FP_masked = models.IntegerField()
    FP_unmasked = models.IntegerField()
    FN = models.IntegerField()
    n_pred_total = models.IntegerField()
    n_ref_scored = models.IntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["chip", "arm"], name="uniq_score_per_arm")]

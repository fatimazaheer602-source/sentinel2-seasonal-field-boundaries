"""Settings for the local field-delineation demo. Local use only (DEBUG on, loopback hosts)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent  # <root>/webapp
PROJECT_ROOT = BASE_DIR.parent

# Dev-only key; set FIELDMAP_SECRET_KEY to override. Nothing here is deployed.
SECRET_KEY = os.environ.get("FIELDMAP_SECRET_KEY", "dev-only-not-a-secret-field-demo")
DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]  # testserver: Django's test client

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "fieldmap",
]
MIDDLEWARE = ["django.middleware.common.CommonMiddleware"]
ROOT_URLCONF = "fieldsite.urls"
WSGI_APPLICATION = "fieldsite.wsgi.application"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": []},
}]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
LANGUAGE_CODE = "en"
STATIC_URL = "static/"

# Where the export wrote its files. Layer rows hold paths relative to this directory.
DEMO_DATA_DIR = Path(os.environ.get("FIELDMAP_DATA_DIR", PROJECT_ROOT / "data" / "processed" / "demo"))
# Read by the About page only (display).
# configs/frozen*.json: the About page shows the one whose sha256 equals the selected run's frozen_sha256.
FROZEN_DIR = PROJECT_ROOT / "configs"
LABEL_TOUCH_JSON = PROJECT_ROOT / "configs" / "label_touch.json"

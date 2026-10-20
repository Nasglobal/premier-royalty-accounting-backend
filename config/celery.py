
import os

from celery import Celery
from kombu import Queue

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("config")

app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# Isolate Premier Records from other applications.
app.conf.task_default_queue = "premier_royalty"
app.conf.task_queues = (
    Queue("premier_royalty"),
)

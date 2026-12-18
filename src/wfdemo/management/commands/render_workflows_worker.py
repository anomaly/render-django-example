"""
Django wrapper for render workflow

"""

from django.core.management.base import BaseCommand
from render import Workflows

from wfdemo.tasks.aggregate import app as aggregate_app
from wfdemo.tasks.populate import app as populate_app


app = Workflows.from_workflows(
    aggregate_app,
    populate_app,
)


class Command(BaseCommand):
    """
    Runs render workflow worker with the ability to provide the
    Django context to the commands
    """

    def handle(self, *args, **options):
        app.start()

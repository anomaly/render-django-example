import asyncio
import math
import random

import logfire
from faker import Faker

from asgiref.sync import sync_to_async
from render_sdk import TaskContext, Workflows

from wfdemo.models import (
    Box,
    DimensionsMeasurement,
    WeightMeasurement,
)

fake = Faker()
app = Workflows()


async def populate_box() -> Box:
    """Creates dummy data for a box."""
    with logfire.span("populate_box"):
        logfire.info("Populating box data")
        return Box(
            product_name=fake.word(),
            company=fake.company()
        )

@app.task
async def populate_dimensions_measurement(ctx: TaskContext, box_id: int) -> list[DimensionsMeasurement]:
    """Creates dummy data for a dimensions measurement."""
    with logfire.span("populate_dimensions_measurement", box_id=box_id):
        logfire.info("Populating dimensions measurement")

        box = await sync_to_async(Box.objects.get)(pk=box_id)

        scale_factor = math.exp(random.gauss(1, 2))

        await sync_to_async(DimensionsMeasurement.objects.create)(
            box=box,
            width_m = random.uniform(0.75, 1.25) * scale_factor,
            height_m = random.uniform(0.75, 1.25) * scale_factor,
            length_m = random.uniform(0.75, 1.25) * scale_factor
        )

@app.task
async def populate_weight_measurement(ctx: TaskContext, box_id: int) -> list[WeightMeasurement]:
    """Creates dummy data for a weight measurement."""

    box = await sync_to_async(Box.objects.get)(pk=box_id)
    
    with logfire.span("populate_weight_measurement", box_id=box_id):
        logfire.info("Populating weight measurement")
        await sync_to_async(WeightMeasurement.objects.create)(
            box=box,
            mass_kg = random.gauss(5, 2.5)
        )

@app.task
async def populate_box_datas(ctx: TaskContext, num_boxes: int):
    """Creates dummy data for a specified number of boxes in the database."""
    with logfire.span("Populating box data"):
        logfire.info("Populating box datas", num_boxes=num_boxes)
        boxes = [await populate_box() for _ in range(num_boxes)]

        # Create the boxes themselves
        await sync_to_async(Box.objects.bulk_create)(boxes)

        # Create the box measurements
        tasks = []
        for box in boxes:
            tasks.append(ctx.run(populate_dimensions_measurement, box.id))
            tasks.append(ctx.run(populate_weight_measurement, box.id))

        logfire.info("Dispatched measurement tasks", num_boxes=num_boxes, num_measurement_tasks=len(tasks))

        await asyncio.gather(*tasks)

        logfire.info("Finished populating box data")

def _cull_box_datas(num_boxes: int):
    with logfire.span("Delete box records"):
        deleted, details = Box.objects.filter(
            id__in=Box.objects.order_by('-id').values_list('id', flat=True)[:num_boxes]
        ).delete()

        logfire.info(
            "Deleted box records",
            deleted_count=deleted,
            deleted_details=details,
        )

@app.task
async def cull_box_datas(_: TaskContext, num_boxes: int):
    """Deletes a specified number of boxes from the end of database."""

    with logfire.span(
        "Cull box data",
        num_boxes=num_boxes,
    ):
        logfire.info(
            "Starting box data culling",
            num_boxes=num_boxes,
        )

        # The measurements will be automatically removed thanks to their foreign keys.

        await sync_to_async(_cull_box_datas)(num_boxes)

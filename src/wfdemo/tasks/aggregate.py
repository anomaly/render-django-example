from dataclasses import dataclass
import random

import logfire
from render_sdk import TaskContext, Workflows

from wfdemo.models import Box, BoxGroup, DimensionMeasurementGroup, DimensionsMeasurement, WeightMeasurementGroup

app = Workflows()

# -----------------
# Helper Functions 
# -----------------

@app.task
async def calculate_box_volume_m3(dimensions: DimensionsMeasurement) -> float:
    """Task to calculate the volume of a box given its dimensions."""
    with logfire.span("calculate_box_volume_m3"):
        logfire.info("Calculating box volume", width_m=dimensions.width_m, height_m=dimensions.height_m, length_m=dimensions.length_m)
        result = dimensions.width_m * dimensions.height_m * dimensions.length_m
        logfire.info("Volume calculated", result=result)
        return result

@app.task
async def calculate_group_volume_m3(group_dimensions: DimensionMeasurementGroup) -> float:
    """Task to calculate a group's total volume."""
    with logfire.span("calculate_group_volume_m3"):
        logfire.info("Calculating group volume", dimensions=group_dimensions)

        group_volumes = [calculate_box_volume_m3(dimensions) for dimensions in group_dimensions.dimensions]

        total_volume = sum(volume for volume in group_volumes)
        
        logfire.info("Group volume calculated", result=total_volume)
        return total_volume

@app.task
async def calculate_box_surface_area_m2(dimensions: DimensionsMeasurement) -> float:
    """Calculates the surface area of a box given its dimensions."""
    with logfire.span("calculate_box_surface_area_m2"):
        logfire.info("Calculating box surface area", width_m=dimensions.width_m, height_m=dimensions.height_m, length_m=dimensions.length_m)
        result = (dimensions.width_m * dimensions.height_m + dimensions.width_m * dimensions.length_m + dimensions.height_m * dimensions.length_m) * 2
        logfire.info("Volume calculated", result=result)
        return result

@app.task 
async def calculate_group_mass_kg(group_weights: WeightMeasurementGroup) -> float:
    """Task to calculate a group's total weight."""
    with logfire.span("calculate_group_mass_kg"):
        logfire.info("Calculating group mass", weights=group_weights.weights)
        total_mass_kg = sum(measurement.mass_kg for measurement in group_weights.weights)
        logfire.info("Group mass calculated", result=total_mass_kg)
        return total_mass_kg

# -----------------
# Tasks
# -----------------

@dataclass
class GroupingConstraints:
    group_size: int
    target_total_volume: float | None
    target_total_mass: float | None
    target_total_surface_area: float | None
    leeway: float | None

def evaluate_box(box: Box, constraints: GroupingConstraints) -> float:
    """Calculates how well a box fits the constraints.
    
    Averages the difference of all measurements from the ideal.
    """
    fit_error = 0

    if constraints.target_total_volume != None:
        dimension_measurement = box.dimensions_measurement.all()[0]
        volume = calculate_box_volume_m3(dimension_measurement)
        fit_error += abs(volume - constraints.target_total_volume)
    
    if constraints.target_total_mass != None:
        weight_measurement = box.weight_measurement.all()[0]
        mass = weight_measurement.mass
        fit_error += abs(mass - constraints.target_total_mass)

    if constraints.target_total_surface_area != None:
        dimension_measurement = box.dimensions_measurement.all()[0]
        surface_area = calculate_box_surface_area_m2(dimension_measurement)
        fit_error += abs(surface_area - constraints.target_total_surface_area)

    return fit_error


def evaluate_group_candidate(group: list[Box], constraints: GroupingConstraints) -> int | None:
    """Calculates how well a group fits the constraints.

    Averages the difference of all boxes' measurements from the ideal.

    Returns either the index of the worst candidate, if the group didn't pass the threshold, or nothing.
    """
    worst_candidate_idx = None
    worst_error = 0

    total_fit_error = 0

    for idx in range(constraints.group_size):
        box = group[idx]
        fit_error = evaluate_box(box, constraints)
        total_fit_error += fit_error

        if fit_error > worst_error:
            worst_error = fit_error
            worst_candidate_idx = idx

    if total_fit_error < constraints.leeway:
        return None
    return worst_candidate_idx

def remove_group(boxes: list[Box], group_indices: list[int]):
    """Removes a group from the list of boxes"""
    for idx in group_indices.sort(reverse=True):
        # Remove in reverse order so the indices don't muddle the deletion
        del boxes[idx]

def resample_box(boxes: list[Box], group: list[Box], group_indices: list[int], group_idx: int):
    """Removes a bad candidate from the current group.
    
    Swap it with a random other box so the start doesn't get clogged up by bad candidates
    """

    # TODO: Speed?
    # Get a list of boxes without any from the current group.
    sample_boxes = [box for idx, box in enumerate(boxes) if idx not in group_indices]

    new_idx = random.randint(0, len(sample_boxes) - 1)
    new_box = boxes[new_idx]

    box_idx = group_indices[group_idx]

    # Swap the boxes in the main boxes list
    boxes[new_idx] = group[group_idx]
    boxes[box_idx] = new_box

    # Introduce the new box into the group lists
    group[group_idx] = new_box
    # No need to change its group index as it retains its index in the boxes list.

@app.task
async def group_boxes(_: TaskContext, _constraints: GroupingConstraints) -> tuple[list[BoxGroup], list[Box]]:
    """Groups the given boxes at a reasonable level *not perfect*, into a list of groups, and a list of outliers."""
    boxes = Box.objects.all()

    constraints = GroupingConstraints(**_constraints) # Convert from a dictionary back to an object to access
    threshold = constraints.leeway
    group_size = constraints.group_size

    if threshold == None or group_size == 0:
        return (boxes, [])

    MAX_ATTEMPTS = 100

    iteration_count = 0
    groups: list[BoxGroup] = []
    outliers: list[Box] = []

    with logfire.span("Grouping boxes", num_boxes=len(boxes)):
        logfire.info("Grouping with constraints: ", group_size=constraints.group_size, target_total_volume=constraints.target_total_volume, target_total_mass=constraints.target_total_mass, target_total_surface_area=constraints.target_total_surface_area, leeway=constraints.leeway)
        
        while len(boxes) >= group_size:
            # Start the candidates off at the first N
            group_candidate_incides = list(range(group_size))
            group_candidate = [boxes[idx] for idx in group_candidate_incides]

            did_succeed = False
            for _ in range(MAX_ATTEMPTS):
                worst_candidate_idx = evaluate_group_candidate(group_candidate, constraints)

                if worst_candidate_idx == None:
                    # All boxes are within constraints!
                    # Add as new group.
                    groups.append(group_candidate)
                    remove_group(boxes, group_candidate_incides)
                    did_succeed = True

                    logfire.info("Successfully grouped.", iteration_num=iteration_count)
                    break
                else:
                    if len(boxes) == group_size:
                        # There are no alternatives to look for.
                        break
                    # Remove the worst fit in the group, and look for another.
                    resample_box(boxes, group_candidate, group_candidate_incides, worst_candidate_idx)

            # If we couldn't find a single good grouping, put them all in the outliers.
            if did_succeed == False:
                logfire.info("Failed to group!", iteration_num=iteration_count)
                
                remove_group(boxes, group_candidate_incides)
                outliers.extend(group_candidate)
        
        iteration_count += 1
        logfire.info("Completed iteration.", iteration_num=iteration_count)

    logfire.info("Finished grouping boxes")
    
    # Put any leftovers in the outliers
    outliers.extend(boxes)
    
    return (groups, outliers)
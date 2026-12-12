from django import forms


class BoxCountForm(forms.Form):
    """Number of boxes to add or remove. The values match the radio buttons on the page."""

    num_boxes = forms.TypedChoiceField(
        label="Number of boxes",
        choices=[(10, "10"), (100, "100"), (1000, "1000")],
        coerce=int,
    )


class ConstraintsForm(forms.Form):
    """Grouping constraints. The limits match the range inputs on the page."""

    constraints_size = forms.IntegerField(label="Group size", min_value=0, max_value=20)
    constraints_volume = forms.FloatField(label="Average volume", min_value=1, max_value=3)
    constraints_weight = forms.FloatField(label="Average weight", min_value=2, max_value=10)
    constraints_surface_area = forms.FloatField(label="Average surface area", min_value=1, max_value=3)
    constraints_leeway = forms.FloatField(label="Leeway", min_value=0.1, max_value=1)

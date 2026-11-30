"""Serializers du module Tableau de bord."""
from rest_framework import serializers

from . import report


class ReportPeriodSerializer(serializers.Serializer):
    """Période du rapport : par défaut, du 1er janvier à aujourd'hui."""

    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)

    def validate(self, attrs):
        default_start, default_end = report.default_period()
        start = attrs.get("date_from", default_start)
        end = attrs.get("date_to", default_end)
        problem = report.check_period(start, end)
        if problem:
            raise serializers.ValidationError({"date_from": problem})
        return {"start": start, "end": end}

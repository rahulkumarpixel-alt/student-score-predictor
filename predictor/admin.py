from django.contrib import admin
from .models import PredictionRecord


@admin.register(PredictionRecord)
class PredictionRecordAdmin(admin.ModelAdmin):
    list_display = (
        'student_name',
        'user',
        'study_hours',
        'attendance',
        'previous_score',
        'assignments_completed',
        'sleep_hours',
        'predicted_score',
        'created_at',
    )
    list_filter = ('user', 'created_at')
    search_fields = ('student_name', 'user__username')
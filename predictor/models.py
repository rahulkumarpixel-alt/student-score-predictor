from django.contrib.auth.models import User
from django.db import models


class PredictionRecord(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    student_name = models.CharField(max_length=100)
    study_hours = models.FloatField()
    attendance = models.FloatField()
    previous_score = models.FloatField()
    assignments_completed = models.IntegerField()
    sleep_hours = models.FloatField()
    predicted_score = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.student_name} - {self.predicted_score:.1f}"
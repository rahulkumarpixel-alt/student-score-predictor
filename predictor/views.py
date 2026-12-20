import json
import re
from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect, render
from .models import PredictionRecord
from django.shortcuts import get_object_or_404, redirect, render
from django.db.models import Avg, Max
from django.http import JsonResponse


def predict_final_score(study_hours, attendance, previous_score, assignments_completed, sleep_hours):
    model_path = settings.BASE_DIR / 'ml' / 'student_model.json'
    with open(model_path, encoding='utf-8') as f:
        model_data = json.load(f)

    inputs = [study_hours, attendance, previous_score, assignments_completed, sleep_hours]
    raw = model_data['intercept'] + sum(
        w * x for w, x in zip(model_data['weights'], inputs)
    )
    return round(max(0.0, min(100.0, raw)), 1)


def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('home')
    else:
        form = UserCreationForm()
    return render(request, 'predictor/signup.html', {'form': form})


@login_required
def home(request):
    latest_prediction = None

    if request.method == 'POST':
        student_name = request.user.username
        study_hours = float(request.POST['study_hours'])
        attendance = float(request.POST['attendance'])
        previous_score = float(request.POST['previous_score'])
        assignments_completed = int(request.POST['assignments_completed'])
        sleep_hours = float(request.POST['sleep_hours'])

        predicted_score = predict_final_score(
            study_hours,
            attendance,
            previous_score,
            assignments_completed,
            sleep_hours,
        )

        latest_prediction = PredictionRecord.objects.create(
            user=request.user,
            student_name=student_name,
            study_hours=study_hours,
            attendance=attendance,
            previous_score=previous_score,
            assignments_completed=assignments_completed,
            sleep_hours=sleep_hours,
            predicted_score=predicted_score,
        )

    history = PredictionRecord.objects.filter(user=request.user).order_by('-created_at')
    stats = history.aggregate(
    avg_score=Avg('predicted_score'),
    best_score=Max('predicted_score'),
    )
    return render(request, 'predictor/home.html', {
        'latest_prediction': latest_prediction,
        'history': history,
        'stats': stats,
    })
@login_required
def delete_prediction(request, record_id):
    record = get_object_or_404(PredictionRecord, id=record_id, user=request.user)
    if request.method == 'POST':
        record.delete()
    return redirect('home')

@login_required
def chat_assistant(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    data = json.loads(request.body)
    msg = data.get('message', '').strip().lower()

    model_path = settings.BASE_DIR / 'ml' / 'student_model.json'
    with open(model_path, encoding='utf-8') as f:
        model_data = json.load(f)

    intercept = model_data['intercept']
    w_study, w_att, w_prev, w_assign, w_sleep = model_data['weights']

    latest = PredictionRecord.objects.filter(user=request.user).order_by('-created_at').first()
    if latest:
        study = latest.study_hours
        att = latest.attendance
        prev = latest.previous_score
        assign = latest.assignments_completed
        sleep = latest.sleep_hours
        base_score = latest.predicted_score
    else:
        study, att, prev, assign, sleep = 5.0, 85.0, 75.0, 8, 7.0
        base_score = predict_final_score(study, att, prev, assign, sleep)

    numbers = [float(n) for n in re.findall(r'\d+(?:\.\d+)?', msg)]

    if ('add' in msg or 'more' in msg or 'increase' in msg) and 'hour' in msg and numbers:
        extra = numbers[0]
        new_study = min(16.0, study + extra)
        new_score = predict_final_score(new_study, att, prev, assign, sleep)
        reply = (
            f"If you increase study time from {study} to {new_study:.1f} hrs/day, "
            f"your predicted score jumps from {base_score} to {new_score} / 100 "
            f"(+{new_score - base_score:.1f} points)."
        )
    elif ('target' in msg or 'score' in msg or 'get' in msg) and numbers and ('need' in msg or 'how many' in msg):
        target = min(100.0, max(0.0, numbers[0]))
        other = intercept + w_att * att + w_prev * prev + w_assign * assign + w_sleep * sleep
        needed_hrs = (target - other) / w_study
        if needed_hrs <= 0:
            reply = f"With your current stats, you're already on track to beat {target:.0f}/100!"
        elif needed_hrs > 14:
            reply = (
                f"Reaching {target:.0f}/100 with study hours alone would take {needed_hrs:.1f} hrs/day, "
                f"which isn't realistic. Try boosting attendance ({att}%) and assignments ({assign}/10) too!"
            )
        else:
            reply = (
                f"Based on your current attendance ({att}%) and previous score ({prev}), "
                f"you need about {needed_hrs:.1f} study hrs/day to reach {target:.0f}/100."
            )
    elif 'matter' in msg or 'factor' in msg or 'weight' in msg or 'important' in msg:
        reply = (
            f"In your Linear Regression model, each extra study hour/day adds about +{w_study:.2f} points, "
            f"each assignment adds +{w_assign:.2f} points, each sleep hour adds +{w_sleep:.2f} points, "
            f"each 1% previous score adds +{w_prev:.2f}, and each 1% attendance adds +{w_att:.2f}."
        )
    elif 'sleep' in msg:
        reply = (
            f"Sleep adds about +{w_sleep:.2f} points per hour in your model, and 7–8 hours keeps focus high. "
            f"If you sleep around {sleep} hrs, avoid cutting sleep below 6.5 hrs just to cram."
        )
    elif 'timetable' in msg or 'schedule' in msg or 'plan' in msg or 'routine' in msg:
        hrs = numbers[0] if numbers else max(4.0, study)
        reply = (
            f"Here is a {hrs:.1f}-hour daily plan:\n"
            f"• {hrs * 0.4:.1f} hrs: Hardest subject (morning/fresh mind)\n"
            f"• {hrs * 0.35:.1f} hrs: Practice problems & assignments\n"
            f"• {hrs * 0.25:.1f} hrs: Quick revision & past-paper questions\n"
            f"Take a 10-min break every 50 minutes!"
        )
    elif 'improve' in msg or 'tip' in msg or 'better' in msg:
        tips = []
        if study < 5:
            tips.append(f"raise study hours from {study} to 5–6 hrs/day (+{(5.5 - study) * w_study:.1f} pts)")
        if att < 85:
            tips.append(f"push attendance from {att}% toward 90%")
        if assign < 9:
            tips.append(f"complete more assignments (currently {assign}/10)")
        if sleep < 7:
            tips.append(f"aim for 7+ hrs of sleep (currently {sleep} hrs)")
        if not tips:
            tips.append("keep your current routine steady and focus on mock tests")
        reply = f"Based on your latest score ({base_score}/100), your best wins are: " + "; ".join(tips) + "."
    else:
        reply = (
            "I'm your Study Hour AI Coach! Try asking:\n"
            "• 'If I add 2 more study hours, what will my score be?'\n"
            "• 'How many study hours do I need to score 85?'\n"
            "• 'Which factor matters most for my score?'\n"
            "• 'Make me a 5 hour study timetable'"
        )

    return JsonResponse({'reply': reply})
import random
import uuid
from collections import Counter

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.views.decorators.http import require_POST

from .forms import RegisterForm
from .models import Answer, Attempt, Mistake, Question, Ticket, Topic
from .services import Mode, Status, expire, finish, record_answer, start_exam


def home(request):
    return render(request, "trainer/home.html")


def register(request):
    if request.user.is_authenticated:
        return redirect("profile")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("profile")
    return render(request, "trainer/register.html", {"form": form})


def owner(request, create=False):
    if request.user.is_authenticated:
        return {"user": request.user}
    guest = request.session.get("guest")
    if not guest:
        if not create:
            raise Http404
        guest = uuid.uuid4().hex
        request.session["guest"] = guest
    return {"user": None, "guest": guest}


def topics_with_progress(request):
    data = owner(request, create=True)
    return Topic.objects.annotate(
        total=Count("questions", distinct=True),
        learned=Count(
            "questions",
            filter=Q(questions__answer__is_correct=True,
                     questions__answer__attempt__in=Attempt.objects.filter(**data)),
            distinct=True,
        ),
    )


def topics(request):
    return render(request, "trainer/topics.html", {"topics": topics_with_progress(request)})


def tickets(request):
    return render(request, "trainer/tickets.html", {
        "tickets": Ticket.objects.annotate(total=Count("questions")),
    })


def overview(request, mode):
    if mode not in {Mode.MARATHON, Mode.EXAM}:
        raise Http404
    return render(request, "trainer/overview.html", {
        "mode": mode, "total": Question.objects.count(),
        "active": Attempt.objects.filter(**owner(request, create=True), mode=mode,
                                         status=Status.ACTIVE).order_by("-started").first(),
    })


@require_POST
@transaction.atomic
def start(request, mode, pk=None):
    data = owner(request, create=True)
    if mode == Mode.EXAM:
        attempt = start_exam(data)
        if not attempt:
            messages.error(request, "Для экзамена нужны полные блоки вопросов минимум из двух билетов.")
            return redirect("exam")
        return redirect("attempt", attempt.pk)

    topic = None
    label = ""
    if mode == Mode.TOPIC:
        topic = get_object_or_404(Topic, pk=pk)
        label, questions = topic.name, topic.questions.all()
    elif mode == Mode.TICKET:
        ticket = get_object_or_404(Ticket, pk=pk)
        label, questions = str(ticket), ticket.questions.all()
    elif mode == Mode.MARATHON:
        questions = Question.objects.all()
    elif mode == Mode.ERRORS:
        if not request.user.is_authenticated:
            return redirect("login")
        questions = Question.objects.filter(mistake__user=request.user).order_by("-mistake__updated")
    else:
        raise Http404

    question_ids = list(questions.values_list("pk", flat=True))
    if not question_ids:
        messages.info(request, "В этом разделе пока нет вопросов.")
        return redirect({
            Mode.TOPIC: "topics", Mode.TICKET: "tickets", Mode.MARATHON: "marathon", Mode.ERRORS: "mistakes",
        }[mode])
    if mode == Mode.MARATHON:
        random.shuffle(question_ids)
    active = Attempt.objects.filter(**data, mode=mode, label=label,
                                     status=Status.ACTIVE, finished__isnull=True).order_by("-started").first()
    if active and mode != Mode.ERRORS:
        return redirect("attempt", active.pk)
    attempt = Attempt.objects.create(**data, mode=mode, label=label, topic=topic, questions=question_ids)
    return redirect("attempt", attempt.pk)


@transaction.atomic
def attempt_view(request, pk):
    attempt = get_object_or_404(Attempt.objects.select_for_update(), pk=pk, **owner(request))
    expire(attempt)
    is_exam = attempt.mode == Mode.EXAM
    answer = None
    if request.method == "GET" and request.GET.get("review") == "1" and not is_exam:
        answer = attempt.answers.last()
    if not answer and attempt.status != Status.ACTIVE:
        return redirect("result", pk)

    question = answer.snapshot if answer else Question.objects.filter(
        pk=attempt.questions[attempt.cursor]
    ).first()
    if not question:
        finish(attempt, Status.FAILED if is_exam else Status.COMPLETE,
               "Вопрос был удалён. Начните новую попытку.")
        attempt.save(update_fields=["status", "reason", "finished", "deadline"])
        return redirect("result", pk)

    error = ""
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "exit" and not is_exam:
            return redirect({
                Mode.TOPIC: "topics", Mode.TICKET: "tickets",
                Mode.MARATHON: "marathon", Mode.ERRORS: "mistakes",
            }[attempt.mode])
        if action == "answer":
            try:
                chosen = int(request.POST.get("choice", ""))
                position = int(request.POST.get("position", ""))
            except ValueError:
                chosen, position = -1, attempt.cursor
            if position != attempt.cursor:
                return redirect("attempt", pk)
            if 0 <= chosen < len(question.choices):
                record_answer(attempt, question, chosen)
                if not is_exam:
                    return redirect(reverse("attempt", args=[pk]) + "?review=1")
                return redirect("attempt", pk)
            error = "Выберите вариант ответа."

    total = len(attempt.questions)
    extra = is_exam and attempt.cursor >= 20
    number = attempt.cursor - 19 if extra else attempt.cursor + (0 if answer else 1)
    stage_total = total - 20 if extra else total
    remaining = None
    if attempt.deadline:
        remaining = max(0, (attempt.deadline - timezone.now()).total_seconds())
    correct = 0 if is_exam else attempt.answers.filter(is_correct=True).count()
    response = render(request, "trainer/question.html", {
        "attempt": attempt, "question": question, "number": number, "stage_total": stage_total,
        "extra": extra, "remaining": remaining, "error": error, "correct_count": correct,
        "wrong_count": attempt.cursor - correct, "progress": number if answer else number - 1, "is_exam": is_exam,
        "answer": answer,
    })
    add_never_cache_headers(response)
    return response


@transaction.atomic
def result(request, pk):
    attempt = get_object_or_404(Attempt.objects.select_for_update(), pk=pk, **owner(request))
    expire(attempt)
    if attempt.status == Status.ACTIVE:
        return redirect("attempt", pk)
    correct = attempt.answers.filter(is_correct=True).count()
    return render(request, "trainer/result.html", {
        "attempt": attempt, "correct": correct, "wrong": attempt.cursor - correct,
        "total": len(attempt.questions),
    })


def review(request, pk):
    attempt = get_object_or_404(Attempt, pk=pk, **owner(request))
    if attempt.status == Status.ACTIVE:
        return redirect("attempt", pk)
    return render(request, "trainer/review.html", {
        "attempt": attempt, "errors": attempt.answers.filter(is_correct=False),
    })


@login_required
def mistakes(request):
    items = Mistake.objects.filter(user=request.user).select_related("question__ticket")
    return render(request, "trainer/mistakes.html", {"mistakes": items})


@login_required
@require_POST
def clear_mistakes(request):
    Mistake.objects.filter(user=request.user).delete()
    messages.success(request, "История ошибок очищена.")
    return redirect("mistakes")


@login_required
def profile(request):
    now = timezone.now()
    attempts = Attempt.objects.filter(user=request.user, mode=Mode.EXAM)
    attempts.filter(status=Status.ACTIVE, deadline__lte=now).update(
        status=Status.FAILED, reason="Время вышло.", finished=now, deadline=None,
    )
    attempts = attempts.filter(status__in=[Status.PASSED, Status.FAILED]).order_by("-finished")
    count = attempts.count()
    passed = attempts.filter(status=Status.PASSED).count()
    history = list(attempts[:10])
    by_date = (
        attempts.annotate(date=TruncDate("finished"))
        .values("date")
        .annotate(total=Count("id"), passed=Count("id", filter=Q(status=Status.PASSED)))
        .order_by("-date")[:14]
    )
    trend = [(row["date"], round(100 * row["passed"] / row["total"])) for row in reversed(list(by_date))]
    problems = Counter(
        topic
        for snapshot in Answer.objects.filter(attempt__user=request.user, is_correct=False)
        .values_list("snapshot", flat=True)
        for topic in snapshot["topics"]
    )
    return render(request, "trainer/profile.html", {
        "count": count, "passed": passed, "failed": count - passed,
        "rate": round(100 * passed / count) if count else 0,
        "history": history, "trend": trend, "problems": problems.most_common(5),
        "topics": topics_with_progress(request).filter(total__gt=0),
        "mistake_count": Mistake.objects.filter(user=request.user).count(),
    })

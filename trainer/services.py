import random
from collections import defaultdict
from datetime import timedelta

from django.utils import timezone

from .models import Answer, Attempt, Mistake, Question

Mode = Attempt.Mode
Status = Attempt.Status


def exam_blocks():
    groups = [defaultdict(list) for _ in range(4)]
    for question in Question.objects.order_by("position").only("ticket_id", "position"):
        groups[question.block][question.ticket_id].append(question.pk)
    return [
        [block for block in group.values() if len(block) == 5]
        for group in groups
    ]


def start_exam(owner):
    blocks = exam_blocks()
    if any(len(group) < 2 for group in blocks):
        return None
    questions = [pk for group in blocks for pk in random.choice(group)]
    return Attempt.objects.create(
        **owner, mode=Mode.EXAM, questions=questions,
        deadline=timezone.now() + timedelta(minutes=20),
    )


def finish(attempt, status, reason=""):
    attempt.status = status
    attempt.reason = reason
    attempt.finished = timezone.now()
    attempt.deadline = None


def expire(attempt):
    if attempt.status == Status.ACTIVE and attempt.deadline and timezone.now() >= attempt.deadline:
        finish(attempt, Status.FAILED, "Время вышло.")
        attempt.save(update_fields=["status", "reason", "finished", "deadline"])


def apply_exam_rules(attempt):
    if attempt.cursor < len(attempt.questions):
        return
    if attempt.cursor > 20:
        failed = attempt.answers.filter(position__gte=20, is_correct=False).exists()
        finish(attempt, Status.FAILED if failed else Status.PASSED,
               "Ошибка в дополнительных вопросах." if failed else "")
        return

    errors = list(attempt.answers.filter(is_correct=False).values_list("position", flat=True))
    failed_blocks = {position // 5 for position in errors}
    if not errors:
        finish(attempt, Status.PASSED)
        return
    if len(errors) > 2 or len(errors) != len(failed_blocks):
        reason = "Три ошибки или больше." if len(errors) > 2 else "Две ошибки в одном блоке."
        finish(attempt, Status.FAILED, reason)
        return

    groups = exam_blocks()
    used = set(attempt.questions)
    for block in sorted(failed_blocks):
        available = [group for group in groups[block] if used.isdisjoint(group)]
        if not available:
            finish(attempt, Status.FAILED, "Дополнительный блок недоступен. Билеты были изменены.")
            return
        attempt.questions.extend(random.choice(available))
    attempt.deadline = timezone.now() + timedelta(minutes=5 * len(errors))


def record_answer(attempt, question, chosen):
    correct = chosen == question.correct
    Answer.objects.create(
        attempt=attempt, question=question, position=attempt.cursor, chosen=chosen,
        is_correct=correct, snapshot={
            "text": question.text, "choices": question.choices, "correct": question.correct,
            "correct_text": question.correct_text, "explanation": question.explanation,
            "image": question.image, "topics": list(question.topics.values_list("name", flat=True)),
        },
    )
    if attempt.user_id:
        mistakes = Mistake.objects.filter(user_id=attempt.user_id, question=question)
        if not correct:
            Mistake.objects.update_or_create(user_id=attempt.user_id, question=question)
        elif attempt.mode == Mode.ERRORS:
            mistakes.delete()

    attempt.cursor += 1
    if attempt.mode == Mode.EXAM:
        apply_exam_rules(attempt)
    elif attempt.cursor == len(attempt.questions):
        finish(attempt, Status.COMPLETE)
    attempt.save(update_fields=["cursor", "questions", "deadline", "status", "finished", "reason"])

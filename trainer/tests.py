from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Attempt, Question, Ticket, Topic

Mode = Attempt.Mode
Status = Attempt.Status


class TrainerTests(TestCase):
    def start(self, mode=Mode.EXAM, pk=None):
        url = reverse("start", args=[mode]) if pk is None else reverse("start_selected", args=[mode, pk])
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        return Attempt.objects.get(pk=response.url.split("/")[-2])

    def answer(self, attempt, wrong=False):
        attempt.refresh_from_db()
        question = Question.objects.get(pk=attempt.questions[attempt.cursor])
        choice = (question.correct + 1) % len(question.choices) if wrong else question.correct
        return self.client.post(reverse("attempt", args=[attempt.pk]), {
            "action": "answer", "position": attempt.cursor, "choice": choice,
        })

    def play(self, attempt, count, errors=()):
        for index in range(count):
            self.assertEqual(self.answer(attempt, wrong=index in errors).status_code, 302)
        attempt.refresh_from_db()

    def test_exam_pass(self):
        attempt = self.start()
        self.assertEqual(len(attempt.questions), 20)
        for index in range(4):
            questions = Question.objects.filter(pk__in=attempt.questions[index * 5:(index + 1) * 5])
            self.assertEqual({q.block for q in questions}, {index})
            self.assertEqual(len({q.ticket_id for q in questions}), 1)
        self.play(attempt, 20)
        self.assertEqual(attempt.status, Status.PASSED)
        self.assertContains(self.client.get(reverse("result", args=[attempt.pk])), "Сдано")
        self.assertContains(self.client.get(reverse("review", args=[attempt.pk])), "нет неверных ответов")

    def test_exam_one_error(self):
        attempt = self.start()
        self.play(attempt, 20, [0])
        self.assertEqual(len(attempt.questions), 25)
        self.assertEqual(len(set(attempt.questions)), 25)
        self.assertAlmostEqual((attempt.deadline - timezone.now()).total_seconds(), 300, delta=2)
        self.assertContains(self.client.get(reverse("attempt", args=[attempt.pk])), "Дополнительные вопросы")
        self.play(attempt, 5)
        self.assertEqual(attempt.status, Status.PASSED)
        self.assertContains(self.client.get(reverse("review", args=[attempt.pk])), "Правильный ответ")

    def test_two_blocks(self):
        attempt = self.start()
        self.play(attempt, 20, [2, 19])
        self.assertEqual(len(attempt.questions), 30)
        self.assertEqual(len(set(attempt.questions)), 30)
        self.assertAlmostEqual((attempt.deadline - timezone.now()).total_seconds(), 600, delta=2)
        self.play(attempt, 10)
        self.assertEqual(attempt.status, Status.PASSED)
        self.assertEqual(attempt.answers.filter(is_correct=False).count(), 2)


    def test_exam_fail(self):
        attempt = self.start()
        self.play(attempt, 20, [0, 5, 10])
        self.assertEqual(attempt.status, Status.FAILED)
        self.assertEqual(len(attempt.questions), 20)
        self.assertContains(self.client.get(reverse("result", args=[attempt.pk])), "Три ошибки или больше.")

    def test_training(self):
        topic = Topic.objects.filter(questions__isnull=False).first()
        practice = self.start(Mode.TOPIC, topic.pk)
        self.assertEqual(set(practice.questions), set(topic.questions.values_list("pk", flat=True)))
        response = self.answer(practice, wrong=True)
        feedback = self.client.get(response.url)
        self.assertTemplateUsed(feedback, "trainer/question.html")
        self.assertContains(feedback, 'class="inline-feedback"')
        self.assertContains(feedback, 'class="answer wrong-choice"')
        self.assertEqual(feedback.context["number"], 1)
        self.assertContains(feedback, "Правильный ответ")
        practice.refresh_from_db()
        self.play(practice, len(practice.questions) - 1)
        self.assertEqual(practice.status, Status.COMPLETE)
        self.assertEqual(practice.answers.filter(is_correct=False).count(), 1)


    def test_marathon(self):
        marathon = self.start(Mode.MARATHON)
        self.assertEqual(len(marathon.questions), 800)
        self.assertEqual(len(set(marathon.questions)), 800)
        self.assertIsNone(marathon.deadline)
        self.assertContains(self.client.get(reverse("attempt", args=[marathon.pk])), "Правильно:")
        self.play(marathon, 800, [0, 399, 799])
        self.assertEqual(marathon.status, Status.COMPLETE)
        self.assertEqual(marathon.answers.filter(is_correct=True).count(), 797)
        result = self.client.get(reverse("result", args=[marathon.pk]))
        self.assertContains(result, "Тренировка завершена")
        self.assertContains(result, "800 из 800")

import uuid

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        user = self.model(email=email.strip().lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.update(is_staff=True, is_superuser=True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = None
    email = models.EmailField("электронная почта", unique=True)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()


class Topic(models.Model):
    name = models.CharField("название", max_length=190, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "тема"
        verbose_name_plural = "темы"

    def __str__(self):
        return self.name


class Ticket(models.Model):
    number = models.PositiveSmallIntegerField("номер", unique=True)

    class Meta:
        ordering = ["number"]
        verbose_name = "билет"
        verbose_name_plural = "билеты"

    def __str__(self):
        return f"Билет {self.number}"


class Question(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="questions")
    position = models.PositiveSmallIntegerField("позиция")
    text = models.TextField("вопрос")
    choices = models.JSONField("варианты ответа")
    correct = models.PositiveSmallIntegerField("индекс правильного ответа (с нуля)")
    explanation = models.TextField("пояснение", blank=True)
    image = models.CharField("имя иллюстрации в каталоге билетов", max_length=180, blank=True)
    topics = models.ManyToManyField(Topic, related_name="questions", verbose_name="темы")

    class Meta:
        ordering = ["ticket", "position"]
        verbose_name = "вопрос"
        verbose_name_plural = "вопросы"
        constraints = [
            models.UniqueConstraint(fields=["ticket", "position"], name="unique_ticket_position"),
            models.CheckConstraint(condition=models.Q(position__range=(1, 20)), name="position_in_ticket"),
        ]

    @property
    def block(self):
        return (self.position - 1) // 5

    @property
    def correct_text(self):
        return self.choices[self.correct]

    def __str__(self):
        return f"{self.ticket}, вопрос {self.position}"


class Attempt(models.Model):
    class Mode(models.TextChoices):
        EXAM = "exam", "Экзамен"
        TOPIC = "topic", "Тренировка по теме"
        TICKET = "ticket", "Тренировка по билету"
        MARATHON = "marathon", "Марафон"
        ERRORS = "errors", "Работа над ошибками"

    class Status(models.TextChoices):
        ACTIVE = "active", "В процессе"
        PASSED = "passed", "Сдано"
        FAILED = "failed", "Не сдано"
        COMPLETE = "complete", "Тренировка завершена"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.CASCADE)
    guest = models.CharField(max_length=32, blank=True, db_index=True)
    mode = models.CharField(max_length=10, choices=Mode)
    label = models.CharField(max_length=190, blank=True)
    topic = models.ForeignKey(Topic, null=True, on_delete=models.SET_NULL)
    questions = models.JSONField()
    cursor = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=10, choices=Status, default=Status.ACTIVE)
    deadline = models.DateTimeField(null=True)
    reason = models.CharField(max_length=150, blank=True)
    started = models.DateTimeField(auto_now_add=True)
    finished = models.DateTimeField(null=True)


class Answer(models.Model):
    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(Question, null=True, on_delete=models.SET_NULL)
    position = models.PositiveIntegerField()
    chosen = models.PositiveSmallIntegerField()
    is_correct = models.BooleanField()
    snapshot = models.JSONField()

    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["attempt", "position"], name="one_answer_per_position")]

    @property
    def chosen_text(self):
        return self.snapshot["choices"][self.chosen]


class Mistake(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated"]
        constraints = [models.UniqueConstraint(fields=["user", "question"], name="unique_user_mistake")]

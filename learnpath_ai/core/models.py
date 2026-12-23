from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    """Custom user with a role field driving dashboard + permission routing."""

    class Role(models.TextChoices):
        STUDENT = 'STUDENT', 'Student'
        TEACHER = 'TEACHER', 'Teacher'
        ADMIN = 'ADMIN', 'Administrator'

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)
    bio = models.CharField(max_length=255, blank=True)
    avatar_color = models.CharField(max_length=7, default='#2DD4BF')

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def is_teacher(self):
        return self.role == self.Role.TEACHER

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    def initials(self):
        parts = (self.get_full_name() or self.username).split()
        letters = ''.join(p[0] for p in parts[:2]).upper()
        return letters or self.username[:2].upper()

    def __str__(self):
        return self.get_full_name() or self.username


class Course(models.Model):
    course_name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    teacher = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='courses_taught', limit_choices_to={'role': User.Role.TEACHER}
    )
    icon = models.CharField(max_length=10, default='📘')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.course_name

    def student_count(self):
        return self.enrollments.count()

    def quiz_count(self):
        return self.quizzes.count()

    def published_quizzes(self):
        return self.quizzes.filter(is_published=True)


class Enrollment(models.Model):
    student = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='enrollments',
        limit_choices_to={'role': User.Role.STUDENT}
    )
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='enrollments')
    enrollment_date = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ('student', 'course')
        ordering = ['-enrollment_date']

    def __str__(self):
        return f'{self.student} → {self.course}'


class Quiz(models.Model):
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='quizzes')
    teacher = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name='quizzes_created',
        limit_choices_to={'role': User.Role.TEACHER}
    )
    is_published = models.BooleanField(default=False)
    time_limit_minutes = models.PositiveIntegerField(default=10)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Quizzes'

    def __str__(self):
        return self.title

    def question_count(self):
        return self.questions.count()

    def attempt_count(self):
        return self.attempts.count()

    def average_score_pct(self):
        attempts = self.attempts.all()
        if not attempts:
            return 0
        total = sum(a.percentage() for a in attempts)
        return round(total / attempts.count(), 1)


class Question(models.Model):
    class Answer(models.TextChoices):
        A = 'A', 'Option A'
        B = 'B', 'Option B'
        C = 'C', 'Option C'
        D = 'D', 'Option D'

    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='questions')
    question_text = models.CharField(max_length=500)
    option_a = models.CharField(max_length=255)
    option_b = models.CharField(max_length=255)
    option_c = models.CharField(max_length=255)
    option_d = models.CharField(max_length=255)
    correct_answer = models.CharField(max_length=1, choices=Answer.choices)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.question_text[:60]

    def options(self):
        return [
            ('A', self.option_a),
            ('B', self.option_b),
            ('C', self.option_c),
            ('D', self.option_d),
        ]

    def correct_answer_text(self):
        return dict(self.options()).get(self.correct_answer, '')


class QuizAttempt(models.Model):
    student = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='quiz_attempts',
        limit_choices_to={'role': User.Role.STUDENT}
    )
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='attempts')
    score = models.PositiveIntegerField(default=0)
    total_questions = models.PositiveIntegerField(default=0)
    submitted_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-submitted_at']

    def __str__(self):
        return f'{self.student} - {self.quiz} ({self.score}/{self.total_questions})'

    def percentage(self):
        if not self.total_questions:
            return 0
        return round((self.score / self.total_questions) * 100, 1)

    def grade_label(self):
        pct = self.percentage()
        if pct >= 85:
            return 'Excellent'
        if pct >= 70:
            return 'Good'
        if pct >= 50:
            return 'Fair'
        return 'Needs Review'


class StudentAnswer(models.Model):
    attempt = models.ForeignKey(QuizAttempt, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_answer = models.CharField(max_length=1, blank=True)
    is_correct = models.BooleanField(default=False)

    def __str__(self):
        return f'{self.attempt} - Q{self.question_id}'


class Assignment(models.Model):
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='assignments')
    due_date = models.DateField()
    instructions = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='assignments_created')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['due_date']

    def __str__(self):
        return self.title

    def is_overdue(self):
        return self.due_date < timezone.now().date()

class ExamViolation(models.Model):
    class ViolationType(models.TextChoices):
        TAB_SWITCH = 'TAB_SWITCH', 'Tab/window switch'
        FULLSCREEN_EXIT = 'FULLSCREEN_EXIT', 'Fullscreen exit'
        COPY = 'COPY', 'Copy attempt'
        PASTE = 'PASTE', 'Paste attempt'
        RIGHT_CLICK = 'RIGHT_CLICK', 'Right-click attempt'
        IDLE_TIMEOUT = 'IDLE_TIMEOUT', 'Idle for over 3 minutes'
        ESC_KEY = 'ESC_KEY', 'Escape key / fullscreen exit attempt'

    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='exam_violations')
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='exam_violations')
    attempt = models.ForeignKey(QuizAttempt, on_delete=models.SET_NULL, null=True, blank=True, related_name='violations')
    violation_type = models.CharField(max_length=30, choices=ViolationType.choices)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'{self.student} - {self.quiz} - {self.get_violation_type_display()}'

class LearningConfidence(models.Model):
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='learning_confidences')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='confidence_records')
    confidence = models.PositiveSmallIntegerField(default=50)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        unique_together = ('student', 'course')
    def __str__(self): return f'{self.student} {self.course}: {self.confidence}%'


class CourseDependency(models.Model):
    prerequisite = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='unlocks')
    dependent = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='depends_on')
    relationship_note = models.CharField(max_length=255, blank=True)
    class Meta:
        unique_together = ('prerequisite', 'dependent')
    def __str__(self): return f'{self.prerequisite} → {self.dependent}'


class LearningTruth(models.Model):
    class Status(models.TextChoices):
        VERIFIED = 'VERIFIED', 'Verified Skill'
        THEORY_ONLY = 'THEORY_ONLY', 'Theory–Application Gap'
        HIDDEN_STRENGTH = 'HIDDEN_STRENGTH', 'Hidden Strength'
        REVIEW = 'REVIEW', 'Needs Validation'
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='learning_truths')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='learning_truths')
    quiz_score = models.FloatField(default=0)
    confidence = models.PositiveSmallIntegerField(default=50)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REVIEW)
    explanation = models.TextField(blank=True)
    reality_check = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        unique_together = ('student', 'course')


class TeacherIntervention(models.Model):
    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name='interventions_assigned')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='intervention_priorities')
    priority_score = models.PositiveIntegerField(default=0)
    reason = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        unique_together = ('teacher', 'student')
        ordering = ['-priority_score', '-updated_at']


class ContactMessage(models.Model):
    """A message sent through the public Contact page. Read by admins on their dashboard."""
    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=160)
    message = models.TextField(max_length=3000)
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.subject} — {self.name}'

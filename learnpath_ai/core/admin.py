from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    User, Course, Enrollment, Quiz, Question, QuizAttempt, StudentAnswer, Assignment, ExamViolation,
)


@admin.register(User)
class LearnPathUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'is_active', 'is_staff')
    list_filter = ('role', 'is_active', 'is_staff')
    fieldsets = UserAdmin.fieldsets + (
        ('LearnPath Role', {'fields': ('role', 'bio', 'avatar_color')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('LearnPath Role', {'fields': ('role', 'email')}),
    )


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 1


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('course_name', 'teacher', 'student_count', 'quiz_count', 'created_at')
    search_fields = ('course_name',)
    list_filter = ('teacher',)


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ('student', 'course', 'enrollment_date')
    list_filter = ('course',)
    search_fields = ('student__username', 'course__course_name')


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ('title', 'course', 'teacher', 'is_published', 'question_count', 'attempt_count', 'created_at')
    list_filter = ('is_published', 'course')
    inlines = [QuestionInline]


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('question_text', 'quiz', 'correct_answer')
    list_filter = ('quiz',)


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ('student', 'quiz', 'score', 'total_questions', 'percentage', 'submitted_at')
    list_filter = ('quiz__course',)
    search_fields = ('student__username', 'quiz__title')


@admin.register(StudentAnswer)
class StudentAnswerAdmin(admin.ModelAdmin):
    list_display = ('attempt', 'question', 'selected_answer', 'is_correct')


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ('title', 'course', 'due_date', 'created_by')
    list_filter = ('course',)


@admin.register(ExamViolation)
class ExamViolationAdmin(admin.ModelAdmin):
    list_display = ('student', 'quiz', 'violation_type', 'created_at')
    list_filter = ('violation_type', 'quiz')
    search_fields = ('student__username', 'quiz__title')

from .models import LearningConfidence, CourseDependency, LearningTruth, TeacherIntervention
admin.site.register(LearningConfidence)
admin.site.register(CourseDependency)
admin.site.register(LearningTruth)
admin.site.register(TeacherIntervention)


from .models import ContactMessage


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('subject', 'name', 'email', 'created_at', 'is_read')
    list_filter = ('is_read',)
    search_fields = ('name', 'email', 'subject')

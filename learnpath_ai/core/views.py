from django.contrib import messages
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from .decorators import student_required, teacher_required, admin_required
from .forms import ContactForm, RegistrationForm, LoginForm, QuizForm, QuestionForm, AssignmentForm, CourseForm
from .models import (
    User, Course, Enrollment, Quiz, Question, QuizAttempt, StudentAnswer, Assignment, ExamViolation,
    LearningConfidence, CourseDependency, LearningTruth, TeacherIntervention, ContactMessage,
)


def _course_evidence(student, course):
    attempts = QuizAttempt.objects.filter(student=student, quiz__course=course)
    percentages = [a.percentage() for a in attempts.only('score', 'total_questions')]
    average_pct = round(sum(percentages) / len(percentages), 1) if percentages else None
    return {
        'quiz_score': average_pct,
        'quiz_count': len(percentages),
        'assignment_count': course.assignments.count(),
        'overdue_assignments': course.assignments.filter(due_date__lt=timezone.localdate()).count(),
    }


def build_learning_truth(student, course):
    """DETECT → ANALYZE → VERIFY → CLASSIFY using actual available evidence.

    Compares the student's self-reported confidence against what their quiz
    results actually demonstrate, and classifies the gap between the two.
    """
    evidence = _course_evidence(student, course)
    confidence_obj, _ = LearningConfidence.objects.get_or_create(
        student=student, course=course, defaults={'confidence': 50}
    )
    confidence = confidence_obj.confidence
    quiz_score = evidence['quiz_score']

    if quiz_score is None:
        # No quiz attempts yet: nothing to verify against.
        stored_score = 0
        status = LearningTruth.Status.REVIEW
        explanation = 'No completed quiz evidence is available yet, so this skill cannot be verified.'
        reality_check = 'Complete a course quiz first, then update your confidence for a meaningful comparison.'
    else:
        stored_score = quiz_score
        gap = confidence - quiz_score

        if quiz_score >= 70 and abs(gap) <= 20:
            # Strong performance and confidence roughly match.
            status = LearningTruth.Status.VERIFIED
            explanation = 'Your confidence and demonstrated performance are broadly consistent.'
            reality_check = 'Maintain this level by completing the next applied activity or assignment.'

        elif quiz_score >= 70 and confidence < 50:
            # Strong performance but the student doesn't realize it.
            status = LearningTruth.Status.HIDDEN_STRENGTH
            explanation = 'Your demonstrated performance is substantially stronger than your self-confidence.'
            reality_check = 'Try one progressively harder activity to validate this strength and build confidence.'

        elif confidence >= 70 and quiz_score < 50:
            # High confidence, but the quiz results don't back it up.
            status = LearningTruth.Status.THEORY_ONLY
            explanation = 'You report high confidence, but current demonstrated performance is low.'
            reality_check = 'Review the topic, then complete a targeted validation task before relying on this skill.'

        elif quiz_score < 50:
            # Weak performance regardless of confidence.
            status = LearningTruth.Status.REVIEW
            explanation = 'Current quiz evidence indicates that the skill needs reinforcement before it can be verified.'
            reality_check = 'Revisit weak areas and complete another targeted quiz or practical activity.'

        else:
            # Everything else: mixed evidence, not enough to classify confidently.
            status = LearningTruth.Status.REVIEW
            explanation = 'The available evidence is mixed and does not yet justify a verified classification.'
            reality_check = 'Complete another assessment or applied activity to add stronger evidence.'

    truth, _ = LearningTruth.objects.update_or_create(
        student=student,
        course=course,
        defaults={
            'quiz_score': stored_score,
            'confidence': confidence,
            'status': status,
            'explanation': explanation,
            'reality_check': reality_check,
        },
    )
    # Not a model field — attached for the template to show supporting evidence.
    truth.evidence = evidence
    return truth


@student_required
def learning_truth_dashboard(request):
    courses = Course.objects.filter(enrollments__student=request.user).distinct()
    if request.method == 'POST':
        course = get_object_or_404(courses, id=request.POST.get('course_id'))
        try: confidence = int(request.POST.get('confidence', 50))
        except (TypeError, ValueError):
            messages.error(request, 'Confidence must be a number between 0 and 100.'); return redirect('learning_truth')
        confidence = max(0, min(100, confidence))
        LearningConfidence.objects.update_or_create(student=request.user, course=course, defaults={'confidence': confidence})
        messages.success(request, 'Confidence updated and learning evidence re-analysed.')
        return redirect('learning_truth')
    truths = [build_learning_truth(request.user, course) for course in courses]
    return render(request, 'core/student/learning_truth.html', {'truths': truths, 'active_nav': 'learning_truth'})


def _downstream_dependencies(course):
    """Walk the CourseDependency graph outward from `course` (breadth-first).

    Returns every CourseDependency link that would be affected if this
    course's material turns out to be shaky — i.e. every course that
    (directly or indirectly) depends on it.
    """
    seen = {course.id}
    frontier = [course.id]
    result = []

    while frontier:
        links = CourseDependency.objects.filter(prerequisite_id__in=frontier).select_related('dependent')
        frontier = []
        for link in links:
            if link.dependent_id in seen:
                continue
            seen.add(link.dependent_id)
            frontier.append(link.dependent_id)
            result.append(link)

    return result


@student_required
def academic_domino_map(request):
    """For each enrolled course, show its Learning Truth status plus which
    downstream courses would be affected ('knocked over') if it's shaky.
    """
    courses = Course.objects.filter(enrollments__student=request.user).distinct()
    rows = []

    for course in courses:
        truth = build_learning_truth(request.user, course)
        affected = _downstream_dependencies(course)
        at_risk_statuses = {LearningTruth.Status.THEORY_ONLY, LearningTruth.Status.REVIEW}
        rows.append({
            'course': course,
            'truth': truth,
            'affected': affected,
            'impact_active': truth.status in at_risk_statuses,
        })

    return render(request, 'core/student/domino_map.html', {'rows': rows, 'active_nav': 'domino'})


@teacher_required
def teacher_intervention_priority(request):
    """Rank a teacher's students by how urgently they need attention, based on
    Learning Truth status, quiz evidence, overdue work, and downstream impact.
    """
    students = User.objects.filter(
        role=User.Role.STUDENT, enrollments__course__teacher=request.user
    ).distinct()
    priorities = []

    for student in students:
        courses = Course.objects.filter(teacher=request.user, enrollments__student=student).distinct()
        score = 0
        reasons = []

        for course in courses:
            truth = build_learning_truth(student, course)
            evidence = truth.evidence

            if truth.status == LearningTruth.Status.THEORY_ONLY:
                score += 35
                reasons.append(f'{course.course_name}: confidence/performance conflict')
            elif truth.status == LearningTruth.Status.REVIEW:
                score += 15
                reasons.append(f'{course.course_name}: learning needs validation')

            if evidence['quiz_score'] is None:
                score += 10
                reasons.append(f'{course.course_name}: no completed quiz evidence')
            elif evidence['quiz_score'] < 50:
                score += 25
                reasons.append(f'{course.course_name}: low demonstrated performance')

            if evidence['overdue_assignments']:
                score += min(10 * evidence['overdue_assignments'], 20)
                reasons.append(f'{course.course_name}: overdue course work')

            if truth.status in {LearningTruth.Status.THEORY_ONLY, LearningTruth.Status.REVIEW}:
                score += min(len(_downstream_dependencies(course)) * 5, 15)

        # De-duplicate reasons while preserving order, cap at 4 for the UI.
        unique_reasons = list(dict.fromkeys(reasons))[:4]
        obj, _ = TeacherIntervention.objects.update_or_create(
            teacher=request.user,
            student=student,
            defaults={
                'priority_score': min(round(score), 100),
                'reason': '; '.join(unique_reasons) or 'Stable learning evidence',
            },
        )
        priorities.append(obj)

    priorities.sort(key=lambda item: (-item.priority_score, item.student.username.lower()))
    return render(
        request, 'core/teacher/intervention_priority.html',
        {'priorities': priorities, 'active_nav': 'intervention'}
    )


# ---------------------------------------------------------------------------
# Public / auth
# ---------------------------------------------------------------------------

def home(request):
    stats = {
        'courses': Course.objects.count(),
        'students': User.objects.filter(role=User.Role.STUDENT).count(),
        'teachers': User.objects.filter(role=User.Role.TEACHER).count(),
        'quizzes': Quiz.objects.filter(is_published=True).count(),
    }
    return render(request, 'core/home.html', {'stats': stats})


def features_page(request):
    return render(request, 'core/features.html')


def contact_view(request):
    """Public contact page: the message is saved and shown to admins on their dashboard."""
    initial = {}
    if request.user.is_authenticated:
        initial = {'name': request.user.get_full_name() or request.user.username, 'email': request.user.email}
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            if form.cleaned_data.get('website'):          # honeypot filled in: pretend success, store nothing
                return redirect('contact_sent')
            data = form.cleaned_data
            ContactMessage.objects.create(name=data['name'], email=data['email'],
                                          subject=data['subject'], message=data['message'])
            return redirect('contact_sent')
    else:
        form = ContactForm(initial=initial)
    return render(request, 'core/contact.html', {'form': form})


def contact_sent(request):
    return render(request, 'core/contact_sent.html')


def register_view(request):
    if request.user.is_authenticated:
        return redirect('post_login_redirect')
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome to LearnPath AI, {user.first_name}! Your account is ready.')
            return redirect('post_login_redirect')
    else:
        form = RegistrationForm()
    return render(request, 'core/register.html', {'form': form})


def login_view(request, role_hint=None):
    if request.user.is_authenticated:
        return redirect('post_login_redirect')
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            user = authenticate(
                request,
                username=form.cleaned_data['username'],
                password=form.cleaned_data['password'],
            )
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {user.first_name or user.username}!')
                return redirect('post_login_redirect')
            messages.error(request, 'Incorrect username or password. Please try again.')
    else:
        form = LoginForm()
    return render(request, 'core/login.html', {'form': form, 'role_hint': role_hint})


def logout_view(request):
    logout(request)
    messages.info(request, "You've been logged out. See you soon!")
    return redirect('home')


@login_required
def post_login_redirect(request):
    user = request.user
    if user.is_superuser or user.is_admin_role:
        return redirect('admin_dashboard')
    if user.is_teacher:
        return redirect('teacher_dashboard')
    return redirect('student_dashboard')


# ---------------------------------------------------------------------------
# Student area
# ---------------------------------------------------------------------------

@student_required
def student_dashboard(request):
    student = request.user
    enrollments = Course.objects.filter(enrollments__student=student).distinct()
    quizzes = Quiz.objects.filter(course__in=enrollments, is_published=True)
    attempted_ids = QuizAttempt.objects.filter(student=student).values_list('quiz_id', flat=True)
    pending_quizzes = quizzes.exclude(id__in=attempted_ids)
    assignments = Assignment.objects.filter(course__in=enrollments).order_by('due_date')[:5]
    attempts = QuizAttempt.objects.filter(student=student).select_related('quiz')

    avg_score = attempts.aggregate(avg=Avg('score'))['avg']
    context = {
        'courses': enrollments,
        'pending_quizzes': pending_quizzes[:5],
        'assignments': assignments,
        'recent_attempts': attempts[:5],
        'stats': {
            'courses': enrollments.count(),
            'pending_quizzes': pending_quizzes.count(),
            'completed_quizzes': attempts.count(),
            'avg_percentage': round((sum(a.percentage() for a in attempts) / attempts.count()), 1) if attempts else 0,
        },
    }
    context['active_nav'] = 'dashboard'
    return render(request, 'core/student/dashboard.html', context)


@student_required
def student_courses(request):
    enrollments = Enrollment.objects.filter(student=request.user).select_related('course', 'course__teacher')
    return render(request, 'core/student/courses.html', {'enrollments': enrollments, 'active_nav': 'courses'})


@student_required
def student_assignments(request):
    course_ids = Enrollment.objects.filter(student=request.user).values_list('course_id', flat=True)
    assignments = Assignment.objects.filter(course_id__in=course_ids).select_related('course')
    return render(request, 'core/student/assignments.html', {'assignments': assignments, 'active_nav': 'assignments'})


@student_required
def student_quizzes(request):
    course_ids = Enrollment.objects.filter(student=request.user).values_list('course_id', flat=True)
    quizzes = Quiz.objects.filter(course_id__in=course_ids, is_published=True).select_related('course')
    attempted = {a.quiz_id: a for a in QuizAttempt.objects.filter(student=request.user)}
    for quiz in quizzes:
        quiz.attempt = attempted.get(quiz.id)
    return render(request, 'core/student/quizzes.html', {'quizzes': quizzes, 'active_nav': 'quizzes'})


@student_required
def quiz_attempt_view(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id, is_published=True)
    is_enrolled = Enrollment.objects.filter(student=request.user, course=quiz.course).exists()
    if not is_enrolled:
        messages.error(request, "You're not enrolled in this quiz's course.")
        return redirect('student_quizzes')

    already_done = QuizAttempt.objects.filter(student=request.user, quiz=quiz).first()
    if already_done:
        return redirect('student_result_detail', attempt_id=already_done.id)

    questions = quiz.questions.all()

    if request.method == 'POST':
        score = 0
        attempt = QuizAttempt.objects.create(
            student=request.user, quiz=quiz, total_questions=questions.count(), submitted_at=timezone.now(),
        )
        for question in questions:
            selected = request.POST.get(f'question_{question.id}', '')
            is_correct = selected == question.correct_answer
            if is_correct:
                score += 1
            StudentAnswer.objects.create(
                attempt=attempt, question=question, selected_answer=selected, is_correct=is_correct,
            )
        attempt.score = score
        attempt.save()
        messages.success(request, f'Quiz submitted! You scored {score}/{questions.count()}.')
        return redirect('student_result_detail', attempt_id=attempt.id)

    return render(request, 'core/student/quiz_attempt.html', {'quiz': quiz, 'questions': questions})


@student_required
def record_exam_violation(request, quiz_id):
    if request.method != 'POST':
        return JsonResponse({'detail': 'POST required.'}, status=405)

    quiz = get_object_or_404(Quiz, id=quiz_id, is_published=True)
    if not Enrollment.objects.filter(student=request.user, course=quiz.course).exists():
        return JsonResponse({'detail': 'Not enrolled.'}, status=403)
    if QuizAttempt.objects.filter(student=request.user, quiz=quiz).exists():
        return JsonResponse({'detail': 'Quiz already submitted.'}, status=400)

    violation_type = request.POST.get('violation_type', '')
    allowed = {choice[0] for choice in ExamViolation.ViolationType.choices}
    if violation_type not in allowed:
        return JsonResponse({'detail': 'Invalid violation type.'}, status=400)

    ExamViolation.objects.create(
        student=request.user, quiz=quiz, violation_type=violation_type,
    )
    count = ExamViolation.objects.filter(student=request.user, quiz=quiz).count()
    warning_limit = 3
    return JsonResponse({
        'warning_count': count,
        'warning_limit': warning_limit,
        'auto_submit': count >= warning_limit,
    })


@student_required
def student_results(request):
    attempts = QuizAttempt.objects.filter(student=request.user).select_related('quiz', 'quiz__course')
    return render(request, 'core/student/results.html', {'attempts': attempts, 'active_nav': 'results'})


@student_required
def student_result_detail(request, attempt_id):
    attempt = get_object_or_404(QuizAttempt, id=attempt_id, student=request.user)
    answers = attempt.answers.select_related('question')
    return render(request, 'core/student/result_detail.html', {'attempt': attempt, 'answers': answers, 'active_nav': 'results'})


# ---------------------------------------------------------------------------
# Teacher area
# ---------------------------------------------------------------------------

@teacher_required
def teacher_dashboard(request):
    teacher = request.user
    courses = Course.objects.filter(teacher=teacher)
    quizzes = Quiz.objects.filter(teacher=teacher)
    recent_attempts = QuizAttempt.objects.filter(quiz__teacher=teacher).select_related('student', 'quiz')[:6]
    student_total = Enrollment.objects.filter(course__in=courses).values('student').distinct().count()

    context = {
        'courses': courses,
        'quizzes': quizzes[:5],
        'recent_attempts': recent_attempts,
        'stats': {
            'courses': courses.count(),
            'quizzes': quizzes.count(),
            'published_quizzes': quizzes.filter(is_published=True).count(),
            'students': student_total,
        },
    }
    context['active_nav'] = 'dashboard'
    return render(request, 'core/teacher/dashboard.html', context)


@teacher_required
def teacher_courses(request):
    courses = Course.objects.filter(teacher=request.user).annotate(
        n_students=Count('enrollments', distinct=True),
        n_quizzes=Count('quizzes', distinct=True)
    )
    available_students = User.objects.filter(
        role=User.Role.STUDENT
    ).order_by('first_name', 'last_name', 'username')
    return render(request, 'core/teacher/courses.html', {
        'courses': courses,
        'available_students': available_students,
        'active_nav': 'courses',
    })


@teacher_required
def teacher_course_create(request):
    if request.method == 'POST':
        form = CourseForm(request.POST, teacher=request.user)
        if form.is_valid():
            course = form.save(commit=False)
            course.teacher = request.user
            course.save()
            messages.success(request, f'Course "{course.course_name}" created successfully.')
            return redirect('teacher_courses')
    else:
        form = CourseForm(teacher=request.user, initial={'teacher': request.user})
    return render(request, 'core/teacher/course_form.html', {
        'form': form, 'mode': 'Create', 'active_nav': 'courses'
    })


@teacher_required
def teacher_course_enroll(request, course_id):
    course = get_object_or_404(Course, id=course_id, teacher=request.user)
    if request.method != 'POST':
        return redirect('teacher_courses')
    student_id = request.POST.get('student_id')
    student = get_object_or_404(User, id=student_id, role=User.Role.STUDENT)
    Enrollment.objects.get_or_create(student=student, course=course)
    messages.success(request, f'{student.get_full_name() or student.username} enrolled in "{course.course_name}".')
    return redirect('teacher_courses')


@teacher_required
def teacher_quizzes(request):
    quizzes = Quiz.objects.filter(teacher=request.user).select_related('course')
    return render(request, 'core/teacher/quizzes.html', {'quizzes': quizzes, 'active_nav': 'quizzes'})


@teacher_required
def quiz_create(request):
    if request.method == 'POST':
        form = QuizForm(request.POST, teacher=request.user)
        if form.is_valid():
            quiz = form.save(commit=False)
            quiz.teacher = request.user
            quiz.save()
            messages.success(request, f'Quiz "{quiz.title}" created. Now add some questions.')
            return redirect('quiz_questions', quiz_id=quiz.id)
    else:
        form = QuizForm(teacher=request.user)
    return render(request, 'core/teacher/quiz_form.html', {'form': form, 'mode': 'Create', 'active_nav': 'quizzes'})


@teacher_required
def quiz_edit(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id, teacher=request.user)
    if request.method == 'POST':
        form = QuizForm(request.POST, instance=quiz, teacher=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Quiz updated successfully.')
            return redirect('teacher_quizzes')
    else:
        form = QuizForm(instance=quiz, teacher=request.user)
    return render(request, 'core/teacher/quiz_form.html', {'form': form, 'mode': 'Edit', 'quiz': quiz, 'active_nav': 'quizzes'})


@teacher_required
def quiz_delete(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id, teacher=request.user)
    if request.method == 'POST':
        title = quiz.title
        quiz.delete()
        messages.success(request, f'Quiz "{title}" was deleted.')
    return redirect('teacher_quizzes')


@teacher_required
def quiz_questions(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id, teacher=request.user)
    if request.method == 'POST':
        form = QuestionForm(request.POST)
        if form.is_valid():
            question = form.save(commit=False)
            question.quiz = quiz
            question.order = quiz.questions.count() + 1
            question.save()
            messages.success(request, 'Question added.')
            return redirect('quiz_questions', quiz_id=quiz.id)
    else:
        form = QuestionForm()
    return render(request, 'core/teacher/quiz_questions.html', {
        'quiz': quiz, 'form': form, 'questions': quiz.questions.all(), 'active_nav': 'quizzes',
    })


@teacher_required
def question_delete(request, question_id):
    question = get_object_or_404(Question, id=question_id, quiz__teacher=request.user)
    quiz_id = question.quiz_id
    if request.method == 'POST':
        question.delete()
        messages.success(request, 'Question removed.')
    return redirect('quiz_questions', quiz_id=quiz_id)


@teacher_required
def quiz_publish_toggle(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id, teacher=request.user)
    if request.method == 'POST':
        if not quiz.is_published and quiz.question_count() == 0:
            messages.error(request, 'Add at least one question before publishing.')
        else:
            quiz.is_published = not quiz.is_published
            quiz.save()
            messages.success(request, f'Quiz {"published" if quiz.is_published else "unpublished"}.')
    return redirect('teacher_quizzes')


@teacher_required
def teacher_results(request, quiz_id=None):
    quizzes = Quiz.objects.filter(teacher=request.user)
    selected_quiz = None
    attempts = QuizAttempt.objects.filter(quiz__teacher=request.user).select_related('student', 'quiz')
    if quiz_id:
        selected_quiz = get_object_or_404(Quiz, id=quiz_id, teacher=request.user)
        attempts = attempts.filter(quiz=selected_quiz)
    return render(request, 'core/teacher/results.html', {
        'quizzes': quizzes, 'attempts': attempts, 'selected_quiz': selected_quiz, 'active_nav': 'results',
    })


@teacher_required
def teacher_assignments(request):
    assignments = Assignment.objects.filter(course__teacher=request.user).select_related('course')
    if request.method == 'POST':
        form = AssignmentForm(request.POST, teacher=request.user)
        if form.is_valid():
            assignment = form.save(commit=False)
            assignment.created_by = request.user
            assignment.save()
            messages.success(request, f'Assignment "{assignment.title}" published to the course.')
            return redirect('teacher_assignments')
    else:
        form = AssignmentForm(teacher=request.user)
    return render(request, 'core/teacher/assignments.html', {'assignments': assignments, 'form': form, 'active_nav': 'assignments'})


@teacher_required
def assignment_delete(request, assignment_id):
    assignment = get_object_or_404(Assignment, id=assignment_id, course__teacher=request.user)
    if request.method == 'POST':
        assignment.delete()
        messages.success(request, 'Assignment deleted.')
    return redirect('teacher_assignments')


# ---------------------------------------------------------------------------
# Admin area (Django Admin handles full CRUD; this is the role-landing dashboard)
# ---------------------------------------------------------------------------

@admin_required
def admin_dashboard(request):
    stats = {
        'students': User.objects.filter(role=User.Role.STUDENT).count(),
        'teachers': User.objects.filter(role=User.Role.TEACHER).count(),
        'courses': Course.objects.count(),
        'quizzes': Quiz.objects.count(),
        'assignments': Assignment.objects.count(),
        'attempts': QuizAttempt.objects.count(),
    }
    recent_users = User.objects.order_by('-date_joined')[:6]
    contact_messages = ContactMessage.objects.all()[:8]
    unread_messages = ContactMessage.objects.filter(is_read=False).count()
    recent_attempts = QuizAttempt.objects.select_related('student', 'quiz')[:6]
    courses = Course.objects.annotate(
        n_students=Count('enrollments', distinct=True), n_quizzes=Count('quizzes', distinct=True)
    )[:6]
    return render(request, 'core/admin/dashboard.html', {
        'stats': stats, 'recent_users': recent_users, 'recent_attempts': recent_attempts, 'courses': courses,
        'contact_messages': contact_messages, 'unread_messages': unread_messages,
        'active_nav': 'dashboard',
    })

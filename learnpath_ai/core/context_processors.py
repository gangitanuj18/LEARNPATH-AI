def role_flags(request):
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        return {}
    return {
        'is_student_user': getattr(user, 'is_student', False),
        'is_teacher_user': getattr(user, 'is_teacher', False),
        'is_admin_user': getattr(user, 'is_admin_role', False),
    }

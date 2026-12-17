import json

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST


@ensure_csrf_cookie
@require_GET
def csrf_token(request):
    return JsonResponse({"csrfToken": get_token(request)})


@csrf_protect
@require_POST
def session_login(request):
    try:
        data = json.loads(request.body or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"detail": "Invalid JSON."}, status=400)

    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")

    user = authenticate(request, email=email, password=password)
    if user is None:
        return JsonResponse(
            {"detail": "Invalid email or password."}, status=400
        )

    if not user.is_active:
        return JsonResponse(
            {"detail": "This account is inactive."}, status=403
        )

    login(request, user)
    return JsonResponse({
        "authenticated": True,
        "user": {
            "id": str(user.pk),
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
        }
    })


@csrf_protect
@require_POST
def session_logout(request):
    logout(request)
    return JsonResponse({"authenticated": False})

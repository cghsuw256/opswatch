from time import time

from django import forms
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.forms import AuthenticationForm
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from operations.models import Employee, Inspection, Server

from .models import LoginAttempt


@never_cache
@require_http_methods(["GET", "POST"])
def sign_in(request):
    next_url = request.POST.get("next", request.GET.get("next", ""))
    if not next_url.startswith("/") or not url_has_allowed_host_and_scheme(next_url, allowed_hosts=set()):
        next_url = ""
    destination = next_url or reverse("intranet:home")
    if request.user.is_authenticated:
        if request.method == "POST":
            return JsonResponse({"success": True, "redirect_url": destination})
        return redirect("intranet:home")
    if request.method == "POST":
        with transaction.atomic():
            # 1. 해당 IP의 이번 분 로그인 시도 횟수를 가져온다.
            ip_address = request.META.get("REMOTE_ADDR") or "unknown"
            now = int(time())
            current_minute = now // 60
            LoginAttempt.objects.filter(window__lt=current_minute).delete()
            attempt, _ = LoginAttempt.objects.get_or_create(
                source=ip_address, defaults={"window": current_minute},
            )

            # 2. 이미 5번 시도했으면 차단한다.
            if attempt.count >= 5:
                response = JsonResponse(
                    {"success": False, "message": "로그인 시도가 너무 많습니다. 남은 시도 0회. 잠시 후 다시 시도하세요.", "remaining_attempts": 0},
                    status=400,
                )
                response["Retry-After"] = str(60 - now % 60)
                return response

            # 3. 횟수를 올린 뒤 아래에서 계정과 비밀번호를 검사한다.
            attempt.count += 1
            attempt.save(update_fields=["count"])
        remaining = max(0, 5 - attempt.count)
        if len(request.POST.get("password", "")) < 14:
            return JsonResponse({
                "success": False,
                "message": f"비밀번호는 14자 이상이어야 합니다. 남은 시도 {remaining}회.",
                "remaining_attempts": remaining,
            }, status=400)
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            return JsonResponse({"success": True, "redirect_url": destination})
        return JsonResponse({"success": False, "message": f"계정 또는 비밀번호가 올바르지 않습니다. 남은 시도 {remaining}회.", "remaining_attempts": remaining}, status=400)
    return render(request, "inventory/login.html", {"next_url": next_url, "form": AuthenticationForm(request)})


@require_POST
def sign_out(request):
    logout(request)
    return redirect("login")


@require_GET
def staff(request):
    employees = Employee.objects.values("name", "department", "title", "extension")
    return render(request, "inventory/staff.html", {"employees": employees})


class HostChoice(forms.ModelChoiceField):
    def label_from_instance(self, server):
        return f"{server.hostname} · {server.address}"


class HostForm(forms.Form):
    server = HostChoice(label="등록 호스트", queryset=Server.objects.all())


@never_cache
@login_required
@permission_required("inventory.run_diagnostics", raise_exception=True)
@require_http_methods(["GET", "POST"])
def diagnostics(request):
    form = HostForm(request.POST if request.method == "POST" else None)
    if request.method == "GET":
        return render(request, "patched_portal/diagnostics.html", {"form": form})
    if not form.is_valid():
        return render(request, "patched_portal/diagnostics.html", {"form": form}, status=400)
    server = form.cleaned_data["server"]
    inspection = Inspection.objects.filter(server=server).order_by("-inspected_at", "-pk").first()
    return render(request, "patched_portal/diagnostics.html", {
        "form": form,
        "server": server,
        "inspection": inspection,
    })

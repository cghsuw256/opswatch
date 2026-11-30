import subprocess

from pathlib import Path

from django.conf import settings
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.forms import AuthenticationForm
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from operations.models import Employee, Server
from operations.posix_shell import run as run_posix


@require_GET
def staff(request):
    employees = Employee.objects.all()
    return render(request, "inventory/staff.html", {"employees": employees})


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        if request.method == "POST":
            return JsonResponse({"success": True, "redirect_url": reverse("intranet:home")})
        return redirect("intranet:home")
    form = AuthenticationForm(request, data=request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if form.is_valid():
            login(request, form.get_user())
            return JsonResponse({"success": True, "redirect_url": reverse("intranet:home")})
        return JsonResponse({"success": False, "message": "계정 또는 비밀번호가 올바르지 않습니다."}, status=400)
    return render(request, "inventory/login.html", {"form": form})


@require_http_methods(["POST"])
def logout_view(request):
    logout(request)
    return redirect("login")


@never_cache
@require_GET
def legacy_settings(request):
    payload = (Path(__file__).parent / "admin_setting.json").read_bytes()
    return HttpResponse(payload, content_type="application/json")


def registered_report(server):
    inspection = server.inspections.first()
    lines = [
        f"PING {server.hostname} ({server.address}): 56 data bytes",
        f"64 bytes from {server.address}: icmp_seq=0 ttl=64 time=1.1 ms",
        f"64 bytes from {server.address}: icmp_seq=1 ttl=64 time=1.0 ms",
        f"64 bytes from {server.address}: icmp_seq=2 ttl=64 time=1.2 ms",
        f"--- {server.hostname} ping statistics ---",
        "3 packets transmitted, 3 packets received, 0.0% packet loss",
        f"역할: {server.role}",
        f"상태: {server.get_status_display()}",
        f"CPU {server.cpu_percent}% · 메모리 {server.memory_percent}%",
    ]
    if inspection:
        lines.append(f"최근 점검: {inspection.summary}")
        if inspection.detail:
            lines.append(inspection.detail)
    return "\n".join(lines)


@login_required
@permission_required("inventory.run_diagnostics", raise_exception=True)
@require_GET
def diagnostics_page(request):
    param = request.GET.get("target", "").strip()
    context = {
        "target": param,
        "diagnostic_requested": "target" in request.GET,
    }
    if not context["diagnostic_requested"]:
        return render(request, "inventory/diagnostics.html", context)
    if not param:
        context["diagnostic_error"] = "진단 대상을 입력하세요."
        return render(request, "inventory/diagnostics.html", context, status=400)

    command = f"ping -c 3 {param}"
    context["command"] = command
    registered = Server.objects.filter(hostname=param).first() or Server.objects.filter(address=param).first()
    if registered is not None:
        context.update(
            output=registered_report(registered),
            result_label="등록 호스트",
            result_status=registered.status,
        )
        return render(request, "inventory/diagnostics.html", context)


    try:
        # Intentionally vulnerable legacy behavior for this local command-injection lab.
        result = run_posix(command, cwd=settings.BASE_DIR, timeout=12)
    except subprocess.TimeoutExpired as error:
        partial_output = (error.stdout or b"") + (error.stderr or b"")
        context.update(
            diagnostic_error="진단 명령 실행 시간이 초과되었습니다.",
            output=partial_output.decode("utf-8", errors="replace").strip(),
            result_label="시간 초과",
            result_status="down",
        )
        return render(request, "inventory/diagnostics.html", context, status=504)
    except OSError:
        context.update(
            diagnostic_error="진단 명령을 시작하지 못했습니다.",
            result_label="실행 실패",
            result_status="down",
        )
        return render(request, "inventory/diagnostics.html", context, status=500)

    output = f"{result.stdout}{result.stderr}".strip() or "(출력 없음)"
    context.update(
        output=output,
        result_label=f"종료 코드 {result.returncode}",
        result_status="ok" if result.returncode == 0 else "down",
    )
    return render(request, "inventory/diagnostics.html", context)

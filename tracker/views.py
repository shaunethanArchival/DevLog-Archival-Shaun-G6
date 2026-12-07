from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import CategoryForm, ProjectForm, WorkSessionForm
from .models import Category, Project, WorkSession

GET_POST = require_http_methods(["GET", "POST"])


def _is_admin(user):
    """Admin = Django superuser/staff, or a custom `role` of 'admin' on the user or its profile."""
    role = getattr(user, "role", None) or getattr(getattr(user, "profile", None), "role", None)
    return bool(user.is_superuser or user.is_staff or (role and str(role).lower() == "admin"))


def _get_session(request, pk):
    """Owner can edit/delete; admin may manage any session; everyone else gets 404."""
    if _is_admin(request.user):
        return get_object_or_404(WorkSession, pk=pk)
    return get_object_or_404(WorkSession, pk=pk, user=request.user)


# ---------- Work sessions (core feature) ----------
@login_required
def session_list(request):
    sessions = WorkSession.objects.select_related("project", "user")
    if not _is_admin(request.user):
        sessions = sessions.filter(user=request.user)
    project_id = request.GET.get("project")
    if project_id and project_id.isdigit():
        sessions = sessions.filter(project_id=project_id)
    total = sessions.aggregate(t=Sum("duration_minutes"))["t"] or 0
    projects = Project.objects.filter(user=request.user)
    return render(request, "tracker/session_list.html", {
        "sessions": sessions, "projects": projects, "total_minutes": total,
        "total_hours": round(total / 60, 1), "selected": project_id, "is_admin": _is_admin(request.user),
    })


@login_required
@GET_POST
def session_create(request):
    form = WorkSessionForm(request.POST or None, user=request.user)
    if request.method == "POST":
        if form.is_valid():
            session = form.save(commit=False)
            session.user = request.user
            session.save()
            messages.success(request, "Work session logged.")
            return redirect("tracker:session_list")
        messages.error(request, "Please fix the errors below.")
    return render(request, "tracker/session_form.html", {
        "form": form, "title": "Log a work session", "cancel_url": "/tracker/sessions/"})


@login_required
@GET_POST
def session_update(request, pk):
    session = _get_session(request, pk)
    form = WorkSessionForm(request.POST or None, instance=session, user=session.user)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Work session updated.")
            return redirect("tracker:session_list")
        messages.error(request, "Please fix the errors below.")
    return render(request, "tracker/session_form.html", {
        "form": form, "title": "Edit work session", "cancel_url": "/tracker/sessions/"})


@login_required
@GET_POST
def session_delete(request, pk):
    session = _get_session(request, pk)
    if request.method == "POST":
        session.delete()
        messages.success(request, "Work session deleted.")
        return redirect("tracker:session_list")
    return render(request, "tracker/confirm_delete.html", {"object": session, "back": "tracker:session_list"})


# ---------- Projects ----------
@login_required
def project_list(request):
    projects = (Project.objects.filter(user=request.user)
                .prefetch_related("categories")
                .annotate(session_count=Count("sessions"), minutes=Sum("sessions__duration_minutes")))
    return render(request, "tracker/project_list.html", {"projects": projects})


@login_required
@GET_POST
def project_create(request):
    form = ProjectForm(request.POST or None, user=request.user)
    if request.method == "POST":
        if form.is_valid():
            try:
                with transaction.atomic():          # project + its categories are saved together
                    project = form.save(commit=False)
                    project.user = request.user
                    project.save()
                    form.save_m2m()
            except IntegrityError:
                form.add_error("name", "You already have a project with this name.")
                messages.error(request, "Please fix the errors below.")
            else:
                messages.success(request, "Project created.")
                return redirect("tracker:project_list")
        else:
            messages.error(request, "Please fix the errors below.")
    return render(request, "tracker/session_form.html", {
        "form": form, "title": "New project", "cancel_url": "/tracker/projects/"})


@login_required
@GET_POST
def project_update(request, pk):
    project = get_object_or_404(Project, pk=pk, user=request.user)
    form = ProjectForm(request.POST or None, instance=project, user=request.user)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Project updated.")
            return redirect("tracker:project_list")
        messages.error(request, "Please fix the errors below.")
    return render(request, "tracker/session_form.html", {
        "form": form, "title": "Edit project", "cancel_url": "/tracker/projects/"})


@login_required
@GET_POST
def project_delete(request, pk):
    project = get_object_or_404(Project, pk=pk, user=request.user)
    if request.method == "POST":
        project.delete()
        messages.success(request, "Project and its sessions deleted.")
        return redirect("tracker:project_list")
    return render(request, "tracker/confirm_delete.html", {
        "object": project, "back": "tracker:project_list",
        "warning": "All work sessions logged under this project will also be deleted."})


# ---------- Categories ----------
@login_required
@GET_POST
def category_list(request):
    form = CategoryForm(request.POST or None, user=request.user)
    if request.method == "POST":
        if form.is_valid():
            try:
                c = form.save(commit=False)
                c.user = request.user
                c.save()
            except IntegrityError:
                form.add_error("name", "You already have a category with this name.")
                messages.error(request, "Please fix the errors below.")
            else:
                messages.success(request, "Category added.")
                return redirect("tracker:category_list")
        else:
            messages.error(request, "Please fix the errors below.")
    categories = Category.objects.filter(user=request.user)
    return render(request, "tracker/category_list.html", {"form": form, "categories": categories})


@login_required
@GET_POST
def category_update(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)
    form = CategoryForm(request.POST or None, instance=category, user=request.user)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Category renamed.")
            return redirect("tracker:category_list")
        messages.error(request, "Please fix the errors below.")
    return render(request, "tracker/session_form.html", {
        "form": form, "title": "Rename category", "cancel_url": "/tracker/categories/"})


@login_required
@GET_POST
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)
    if request.method == "POST":
        category.delete()
        messages.success(request, "Category deleted.")
        return redirect("tracker:category_list")
    return render(request, "tracker/confirm_delete.html", {"object": category, "back": "tracker:category_list"})

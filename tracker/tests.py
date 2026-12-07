from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Category, Project, WorkSession

User = get_user_model()


def make_user(username, admin=False):
    user = User.objects.create_user(username=username, email=f"{username}@example.com", password="StrongPass123!")
    if admin:
        user.is_staff = True
        if hasattr(user, "role"):
            user.role = "admin"
        user.save()
    return user


class TrackerTestBase(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.alice = make_user("alice")
        self.bob = make_user("bob")
        self.boss = make_user("boss", admin=True)
        self.alice_project = Project.objects.create(user=self.alice, name="Alice Game")
        self.bob_project = Project.objects.create(user=self.bob, name="Bob Novel")
        self.alice_session = WorkSession.objects.create(
            user=self.alice, project=self.alice_project, session_date=self.today, duration_minutes=30, notes="alice")
        self.bob_session = WorkSession.objects.create(
            user=self.bob, project=self.bob_project, session_date=self.today, duration_minutes=20, notes="bob")

    def session_data(self, **overrides):
        data = {"project": self.alice_project.pk, "session_date": self.today.isoformat(),
                "duration_minutes": 45, "notes": "testing"}
        data.update(overrides)
        return data


class LoginRequiredTests(TrackerTestBase):
    def test_anonymous_user_is_redirected_from_session_list(self):
        response = self.client.get(reverse("tracker:session_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_anonymous_user_cannot_create_session(self):
        before = WorkSession.objects.count()
        response = self.client.post(reverse("tracker:session_create"), self.session_data())
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)
        self.assertEqual(WorkSession.objects.count(), before)


class ValidInputTests(TrackerTestBase):
    def test_valid_session_is_saved_and_linked_to_user(self):
        self.client.force_login(self.alice)
        response = self.client.post(reverse("tracker:session_create"), self.session_data())
        self.assertRedirects(response, reverse("tracker:session_list"))
        session = WorkSession.objects.get(duration_minutes=45)
        self.assertEqual(session.user, self.alice)
        self.assertEqual(session.project, self.alice_project)

    def test_owner_can_update_own_session(self):
        self.client.force_login(self.alice)
        url = reverse("tracker:session_update", args=[self.alice_session.pk])
        response = self.client.post(url, self.session_data(duration_minutes=60))
        self.assertRedirects(response, reverse("tracker:session_list"))
        self.alice_session.refresh_from_db()
        self.assertEqual(self.alice_session.duration_minutes, 60)

    def test_owner_can_delete_own_session_with_post(self):
        self.client.force_login(self.alice)
        url = reverse("tracker:session_delete", args=[self.alice_session.pk])
        self.client.post(url)
        self.assertFalse(WorkSession.objects.filter(pk=self.alice_session.pk).exists())


class InvalidInputTests(TrackerTestBase):
    def test_zero_duration_is_rejected(self):
        self.client.force_login(self.alice)
        before = WorkSession.objects.count()
        response = self.client.post(reverse("tracker:session_create"), self.session_data(duration_minutes=0))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(WorkSession.objects.count(), before)

    def test_future_date_is_rejected(self):
        self.client.force_login(self.alice)
        before = WorkSession.objects.count()
        future = (self.today + timedelta(days=1)).isoformat()
        response = self.client.post(reverse("tracker:session_create"), self.session_data(session_date=future))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(WorkSession.objects.count(), before)

    def test_duration_over_24_hours_is_rejected(self):
        self.client.force_login(self.alice)
        before = WorkSession.objects.count()
        response = self.client.post(reverse("tracker:session_create"), self.session_data(duration_minutes=2000))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(WorkSession.objects.count(), before)

    def test_duplicate_project_name_is_rejected(self):
        self.client.force_login(self.alice)
        response = self.client.post(reverse("tracker:project_create"), {"name": "alice game", "status": "Active"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Project.objects.filter(user=self.alice).count(), 1)


class AccessControlTests(TrackerTestBase):
    def test_user_cannot_edit_another_users_session(self):
        self.client.force_login(self.alice)
        url = reverse("tracker:session_update", args=[self.bob_session.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, self.session_data(duration_minutes=99)).status_code, 404)
        self.bob_session.refresh_from_db()
        self.assertEqual(self.bob_session.duration_minutes, 20)

    def test_user_cannot_delete_another_users_session(self):
        self.client.force_login(self.alice)
        url = reverse("tracker:session_delete", args=[self.bob_session.pk])
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(WorkSession.objects.filter(pk=self.bob_session.pk).exists())

    def test_user_cannot_log_session_on_another_users_project(self):
        self.client.force_login(self.alice)
        before = WorkSession.objects.count()
        response = self.client.post(reverse("tracker:session_create"), self.session_data(project=self.bob_project.pk))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(WorkSession.objects.count(), before)

    def test_member_list_shows_only_own_sessions(self):
        self.client.force_login(self.alice)
        response = self.client.get(reverse("tracker:session_list"))
        self.assertEqual([s.pk for s in response.context["sessions"]], [self.alice_session.pk])

    def test_admin_sees_all_sessions(self):
        self.client.force_login(self.boss)
        response = self.client.get(reverse("tracker:session_list"))
        self.assertEqual(len(response.context["sessions"]), 2)


class SafetyTests(TrackerTestBase):
    def test_get_request_does_not_delete(self):
        self.client.force_login(self.alice)
        response = self.client.get(reverse("tracker:session_delete", args=[self.alice_session.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(WorkSession.objects.filter(pk=self.alice_session.pk).exists())

    def test_unknown_id_returns_404_not_a_crash(self):
        self.client.force_login(self.alice)
        response = self.client.get(reverse("tracker:session_update", args=[999999]))
        self.assertEqual(response.status_code, 404)

    def test_category_rename_keeps_name_unique(self):
        self.client.force_login(self.alice)
        Category.objects.create(user=self.alice, name="Art")
        other = Category.objects.create(user=self.alice, name="Writing")
        response = self.client.post(reverse("tracker:category_update", args=[other.pk]), {"name": "art"})
        self.assertEqual(response.status_code, 200)
        other.refresh_from_db()
        self.assertEqual(other.name, "Writing")

from django.contrib.auth import get_user_model
from django.test import TestCase


class MobileAuthTests(TestCase):
    def test_signup_retry_and_login(self):
        data = dict(username="TripGuest", password1="rain-Window37#safe", password2="rain-Window37#safe")
        self.assertRedirects(self.client.post("/signup/", data), "/", fetch_redirect_response=False)
        self.assertIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.client.post("/signup/", data), "/", fetch_redirect_response=False)
        self.client.logout()
        data["username"] = "tripguest"
        self.assertContains(self.client.post("/signup/", data), "Log in with this username")
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertContains(self.client.post("/login/", dict(username="TripGuest",password="wrong")), "correct username")
        self.assertRedirects(self.client.post("/login/", dict(username=" tripguest ",password=data["password1"])), "/", fetch_redirect_response=False)
        self.assertIn("_auth_user_id", self.client.session)

    def test_invalid_password_does_not_reserve_name(self):
        response = self.client.post("/signup/", dict(username="NewGuest",password1="123",password2="123"))
        self.assertNotContains(response, "username is taken")
        self.assertFalse(get_user_model().objects.exists())

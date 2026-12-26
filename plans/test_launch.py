from django.contrib.auth import get_user_model
from django.test import TestCase
from .models import Place, SavedPlace


class LaunchTests(TestCase):
    def test_install_shell(self):
        for url in ("/", "/install/", "/service-worker.js"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_saved_places_are_personal(self):
        place = Place.objects.create(name="Example", city="Test", state="Test", budget=0,
                                     visit_minutes=0, round_trip_minutes=0)
        url = f"/save/{place.pk}/"
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(SavedPlace.objects.exists())
        user = get_user_model().objects.create_user(username="traveler")
        self.client.force_login(user)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertContains(self.client.get("/"), f'new Set("{place.pk},"')
        self.client.logout()
        self.assertNotContains(self.client.get("/"), f'new Set("{place.pk},"')
        self.client.force_login(user)
        self.client.post(url)
        self.assertFalse(SavedPlace.objects.exists())

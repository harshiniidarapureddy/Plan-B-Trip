import json
import re

from django.contrib.auth import get_user_model
from django.test import TestCase
from .models import Place, SavedPlace


class LaunchTests(TestCase):
    def read_data(self, response, element):
        match = re.search(
            f'<script id="{element}" type="application/json">(.*?)</script>',
            response.content.decode(), re.S,
        )
        self.assertIsNotNone(match)
        return json.loads(match.group(1))

    def test_home_data(self):
        name = 'Hill </script> & "Lake"'
        Place.objects.create(name=name, city="Test", state="Test", latitude=12.5,
                             longitude=77.2, is_hidden_gem=True)
        places = self.read_data(self.client.get("/"), "place-data")
        self.assertEqual(places[0]["name"], name)
        self.assertEqual(places[0]["lat"], 12.5)
        self.assertIs(places[0]["hidden"], True)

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
        self.assertEqual(self.read_data(self.client.get("/"), "saved-ids"), [place.pk])
        self.client.logout()
        self.assertEqual(self.read_data(self.client.get("/"), "saved-ids"), [])
        self.client.force_login(user)
        self.client.post(url)
        self.assertFalse(SavedPlace.objects.exists())

    def test_travel_feed(self):
        from .models import TravelPost, TravelStory, TravelerProfile
        author = get_user_model().objects.create_user(username='author')
        viewer = get_user_model().objects.create_user(username='viewer')
        place = Place.objects.create(name='Test Lake', city='Test', state='Test')
        post = TravelPost.objects.create(author=author, place=place, caption='My lakeside trip')
        self.client.force_login(viewer)
        self.assertNotContains(self.client.get('/people/'), post.caption)
        url = f'/people/post/{post.pk}/react/'
        self.assertEqual(self.client.post(url, {'like':'1'}).status_code, 404)
        profile, _ = TravelerProfile.objects.get_or_create(user=author)
        profile.visibility='public'
        profile.save()
        post.visibility='public'
        post.is_approved=True
        post.save()
        self.assertContains(self.client.get('/people/'), post.caption)
        self.assertContains(self.client.get('/people/reels/'), 'Golden Temple')
        self.client.post(url, {'like':'1'})
        self.assertTrue(post.likes.filter(pk=viewer.pk).exists())
        self.client.post(url, {'like':'0'})
        self.assertFalse(post.likes.exists())
        review = TravelStory.objects.create(user=author, place=place, rating=5,
            title='Lake', experience='A lovely walk', best_for='family', is_approved=True, visibility='private')
        self.assertEqual(self.read_data(self.client.get('/'), 'place-data')[0]['votes'], {})
        review.visibility='public'
        review.save()
        self.assertEqual(self.read_data(self.client.get('/'), 'place-data')[0]['votes'], {'family':1})

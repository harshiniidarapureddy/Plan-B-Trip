from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator


class Place(models.Model):

    CATEGORY_CHOICES = [
        ('family', 'Family Trip'),
        ('friends', 'Friends Trip'),
        ('solo', 'Solo Trip'),
        ('business', 'Business Trip'),
        ('hackathon', 'Hackathon'),
        ('internship', 'Internship'),
        ('adventure', 'Adventure'),
        ('relax', 'Relaxation'),
        ('food', 'Food'),
        ('hidden', 'Hidden Gems'),
        ('couples', 'Just Friends, Obviously!'),
        ('cafe', 'Cafes'),
        ('restaurant', 'Restaurants'),
        ('evening', 'Evening Hangouts'),
        ('nature', 'Nature'),
        ('shopping', 'Shopping'),
        ('work', 'Work Friendly'),
        ('beach', 'Beaches'),
        ('heritage', 'Heritage'),
        ('entertainment', 'Entertainment'),
    ]

    name = models.CharField(max_length=200)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)

    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES
    )

    description = models.TextField()

    image_url = models.URLField(
        max_length=1000, blank=True
    )

    video_url = models.URLField(
        max_length=1000, blank=True
    )

    map_url = models.URLField(
        max_length=1000, blank=True
    )

    budget = models.PositiveIntegerField(default=0)
    visit_minutes = models.PositiveIntegerField(default=60)
    round_trip_minutes = models.PositiveIntegerField(default=30)

    is_hidden_gem = models.BooleanField(default=False)

    latitude = models.FloatField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-90),
            MaxValueValidator(90)
        ]
    )

    longitude = models.FloatField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-180),
            MaxValueValidator(180)
        ]
    )

    is_recommended = models.BooleanField(default=False)

    opening_time = models.TimeField(
        null=True, blank=True
    )

    closing_time = models.TimeField(
        null=True, blank=True
    )

    best_time_to_visit = models.CharField(
        max_length=150,
        blank=True
    )

    famous_for = models.CharField(
        max_length=250,
        blank=True
    )

    travel_tips = models.TextField(blank=True)

    def __str__(self):
        return f"{self.name} - {self.city}"


class SavedPlace(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    place = models.ForeignKey(
        Place,
        on_delete=models.CASCADE
    )

    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'place'],
                name='unique_saved_place'
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.place.name}"


class TravelStory(models.Model):

    BEST_FOR = [
        ('family', 'Family'),
        ('friends', 'Friends'),
        ('couples', 'Couples'),
        ('solo', 'Solo Travellers'),
        ('students', 'Students'),
        ('business', 'Business Travellers'),
        ('everyone', 'Everyone'),
    ]

    RATINGS = [
        (1, '1 - Poor'),
        (2, '2 - Average'),
        (3, '3 - Good'),
        (4, '4 - Very Good'),
        (5, '5 - Excellent'),
    ]

    VISIT_AGAIN = [
        ('yes', 'Absolutely!'),
        ('maybe', 'Maybe once more'),
        ('once', 'One time is enough'),
        ('no', 'Not worth it'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    place = models.ForeignKey(
        Place,
        on_delete=models.CASCADE,
        related_name='stories'
    )

    title = models.CharField(max_length=150)

    experience = models.TextField(max_length=3000)

    rating = models.PositiveSmallIntegerField(
        choices=RATINGS
    )

    best_for = models.CharField(
        max_length=30,
        choices=BEST_FOR
    )

    hidden_spot = models.TextField(
        max_length=500,
        blank=True
    )

    travel_tip = models.TextField(
        max_length=500,
        blank=True
    )

    actual_spending = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    best_time = models.CharField(
        max_length=100,
        blank=True
    )

    cleanliness = models.PositiveSmallIntegerField(
        choices=RATINGS,
        null=True,
        blank=True
    )

    would_visit_again = models.CharField(
        max_length=20,
        choices=VISIT_AGAIN
    )

    is_approved = models.BooleanField(default=False)
    visibility = models.CharField(max_length=12, choices=[('private','Private'),('public','Public after review')], default='private')

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

        constraints = [
            models.UniqueConstraint(
                fields=['user', 'place'],
                name='unique_travel_story'
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.place.name}"


class StoryPhoto(models.Model):

    story = models.ForeignKey(
        TravelStory,
        on_delete=models.CASCADE,
        related_name='photos'
    )

    image = models.ImageField(
        upload_to='story_photos/'
    )

    is_public = models.BooleanField(default=False)

    is_approved = models.BooleanField(default=False)

    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Photo - {self.story.title}"

from django.conf import settings
from django.db import models


class TravelerProfile(models.Model):
    VISIBILITY = [('private', 'Private'), ('followers', 'Followers'), ('public', 'Public')]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='traveler_profile')
    avatar = models.ImageField(upload_to='profiles/', blank=True)
    visibility = models.CharField(max_length=12, choices=VISIBILITY, default='private')
    created_at = models.DateTimeField(auto_now_add=True)


class FollowRequest(models.Model):
    PENDING, ACCEPTED = 'pending', 'accepted'
    follower = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='following_edges')
    followed = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='follower_edges')
    status = models.CharField(max_length=10, choices=[(PENDING, 'Pending'), (ACCEPTED, 'Accepted')], default=PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['follower', 'followed'], name='planb_unique_follow')]


class CloseFriend(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='close_friend_edges')
    friend = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='close_friend_of')
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['owner', 'friend'], name='planb_unique_close_friend')]


class TravelPost(models.Model):
    likes = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='liked_trip_posts', blank=True)
    VISIBILITY = [('private', 'Only me'), ('followers', 'Accepted followers'), ('close_friends', 'Close friends'), ('public', 'Public after review')]
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='travel_posts')
    place = models.ForeignKey('Place', on_delete=models.PROTECT, related_name='travel_posts')
    caption = models.CharField(max_length=1000, blank=True)
    photo = models.ImageField(upload_to='travel_posts/photos/', blank=True)
    video = models.FileField(upload_to='travel_posts/videos/', blank=True)
    visibility = models.CharField(max_length=16, choices=VISIBILITY, default='private')
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']


class TravelComment(models.Model):
    post = models.ForeignKey(TravelPost, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='travel_comments')
    body = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['created_at']


class TravelReel(models.Model):
    post = models.OneToOneField(TravelPost, on_delete=models.CASCADE, related_name='reel')
    created_at = models.DateTimeField(auto_now_add=True)


class TravelMoment(models.Model):
    VISIBILITY = [('private', 'Only me'), ('followers', 'Accepted followers'), ('close_friends', 'Close friends'), ('public', 'Public after review')]
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='travel_moments')
    place = models.ForeignKey('Place', on_delete=models.PROTECT, related_name='travel_moments')
    photo = models.ImageField(upload_to='travel_moments/photos/', blank=True)
    video = models.FileField(upload_to='travel_moments/videos/', blank=True)
    caption = models.CharField(max_length=500, blank=True)
    visibility = models.CharField(max_length=16, choices=VISIBILITY, default='private')
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    class Meta:
        ordering = ['-created_at']


# PLANB_SOCIAL_EXPANSION_V1

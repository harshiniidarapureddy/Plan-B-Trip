from django import forms
from .models import TravelStory


class MultipleImageInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):

    def __init__(self, *args, **kwargs):
        kwargs.setdefault(
            'widget',
            MultipleImageInput(attrs={
                'accept': 'image/jpeg,image/png,image/webp'
            })
        )
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        if not data:
            return []

        files = data if isinstance(data, (list, tuple)) else [data]

        if len(files) > 5:
            raise forms.ValidationError(
                "You can upload a maximum of 5 photos."
            )

        images = []

        for file in files:
            if file.size > 5 * 1024 * 1024:
                raise forms.ValidationError(
                    "Each photo must be 5 MB or smaller."
                )

            image = super().clean(file)

            if image.image.format not in ('JPEG', 'PNG', 'WEBP'):
                raise forms.ValidationError(
                    "Only JPG, PNG and WebP are allowed."
                )

            images.append(image)

        return images


class TravelStoryForm(forms.ModelForm):

    photos = MultipleImageField(
        required=False,
        label="Add your travel photos (Max 5)"
    )

    make_public = forms.BooleanField(
        required=False,
        initial=False,
        label="Make my photos public after approval"
    )

    def clean_photos(self):
        photos = self.cleaned_data.get('photos', [])

        existing_count = 0

        if self.instance.pk:
            existing_count = self.instance.photos.count()

        if existing_count + len(photos) > 5:
            raise forms.ValidationError(
                "Each story can have a maximum of 5 photos."
            )

        return photos

    class Meta:
        model = TravelStory

        fields = [
            'title',
            'experience',
            'rating',
            'best_for',
            'hidden_spot',
            'travel_tip',
            'actual_spending',
            'best_time',
            'cleanliness',
            'would_visit_again',
            'photos',
            'make_public',
        ]

        labels = {
            'title': 'Give your story a title',
            'experience': 'Tell us about your experience',
            'rating': 'Overall rating',
            'best_for': 'Who would enjoy this place?',
            'hidden_spot': 'Any hidden gems nearby?',
            'travel_tip': 'Before you go — Travel tips',
            'actual_spending': 'How much did you spend? (₹)',
            'best_time': 'Best time to visit',
            'cleanliness': 'Cleanliness rating',
            'would_visit_again': 'Would you visit again?',
        }

        widgets = {
            'title': forms.TextInput(attrs={
                'placeholder': 'A trip I will never forget...',
            }),

            'experience': forms.Textarea(attrs={
                'rows': 5,
                'placeholder': 'What made this place special?',
            }),

            'hidden_spot': forms.Textarea(attrs={
                'rows': 2,
                'placeholder': 'A beautiful lesser-known spot...',
            }),

            'travel_tip': forms.Textarea(attrs={
                'rows': 2,
                'placeholder': 'Share something useful for others...',
            }),

            'actual_spending': forms.NumberInput(attrs={
                'min': 0,
                'placeholder': 'Example: 500',
            }),

            'best_time': forms.TextInput(attrs={
                'placeholder': 'Early morning or sunset',
            }),
        }